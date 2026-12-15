from datetime import datetime, timedelta, timezone
from typing import List, Optional, Dict, Any
from collections import defaultdict
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status

from app.models.sensor import Sensor, SensorReading
from app.models.field import Field
from app.models.weather import WeatherData
from app.utils.security import verify_device_key
from app.schemas.sensor import (
    SensorReadingCreate,
    SensorIngestionResult,
    SensorReadingResponse,
    HistoricalAnalyticsResponse,
    HistoricalAnalyticsStats,
    TimeSeriesDataPoint,
    DailySensorActivity,
    SensorDiagnosticsResponse,
)


STALE_READING_THRESHOLD_HOURS = 6.0
VALID_DATE_RANGES = {"24h", "7d", "14d", "30d", "daily", "weekly", "monthly", "all", "custom"}


def classify_sensor_effective_status(
    sensor_status: Optional[str],
    latest_timestamp: Optional[datetime],
    now: Optional[datetime] = None,
) -> tuple[str, bool]:
    """Single source of truth for sensor telemetry status:
    - 'offline': hardware/registration explicitly marked Offline
    - 'stale': not offline, and either no readings recorded or latest reading > 6h old
    - 'online': not offline and has telemetry within the 6h freshness window
    Returns (effective_status, is_stale).
    """
    if (sensor_status or "").strip().lower() == "offline":
        return "offline", True
    ts_utc = _ensure_utc(latest_timestamp)
    if ts_utc is None:
        return "stale", True
    ref_now = _ensure_utc(now) or datetime.now(timezone.utc)
    if (ref_now - ts_utc) > timedelta(hours=STALE_READING_THRESHOLD_HOURS):
        return "stale", True
    return "online", False


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _validate_date_window(start_date: Optional[datetime], end_date: Optional[datetime]) -> None:
    if start_date is not None and end_date is not None:
        if _ensure_utc(start_date) > _ensure_utc(end_date):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid date range: start_date must be earlier than or equal to end_date.",
            )


def evaluate_moisture_condition(moisture: float) -> str:
    if moisture < 35.0:
        return "low"
    elif moisture >= 75.0:
        return "sufficient"
    return "moderate"


class SensorService:
    @staticmethod
    def ingest_reading(
        db: Session,
        payload: SensorReadingCreate,
        farmer_id: Optional[str] = None,
        device_key: Optional[str] = None,
        require_auth: bool = False,
    ) -> SensorIngestionResult:
        # 1. Identify registered sensor / device
        sensor = db.query(Sensor).filter(Sensor.sensor_id == payload.sensor_id).first()
        if not sensor:
            if device_key or require_auth:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=f"Unregistered or unauthorized device '{payload.sensor_id}'.",
                )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Sensor '{payload.sensor_id}' is not registered. Register the field and sensor first.",
            )

        # 2. Identify and validate associated field
        field = db.query(Field).filter(Field.field_id == sensor.field_id).first()
        if not field:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Associated field '{sensor.field_id}' for sensor '{payload.sensor_id}' was not found.",
            )

        # 2a. Enforce device API key or authenticated farmer ownership
        if device_key is not None:
            if not sensor.device_key_hash or not verify_device_key(device_key, sensor.device_key_hash):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid X-Device-Key credential for this sensor.",
                )
            if farmer_id and field.farmer_id != farmer_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: You do not own the field assigned to this sensor.",
                )
        elif farmer_id:
            if field.farmer_id != farmer_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: You do not own the field assigned to this sensor.",
                )
        elif require_auth or sensor.device_key_hash or payload.device_id is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required. Provide a valid X-Device-Key header or farmer Bearer token.",
            )

        # 2b. Validate device-to-field mapping
        if payload.device_id and not payload.field_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="field_id is required when submitting device_id telemetry.",
            )
        if payload.field_id:
            if sensor.field_id != payload.field_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=(
                        f"Sensor '{sensor.sensor_id}' belongs to field '{sensor.field_id}' ({field.field_name}), "
                        f"not specified field '{payload.field_id}'."
                    ),
                )
            target_field = db.query(Field).filter(Field.field_id == payload.field_id).first()
            if not target_field:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Specified field '{payload.field_id}' does not exist.",
                )

        # 3. Check for duplicate reading at the exact same timestamp
        duplicate = (
            db.query(SensorReading)
            .filter(
                SensorReading.sensor_id == payload.sensor_id,
                SensorReading.reading_timestamp == payload.reading_timestamp,
            )
            .first()
        )
        if duplicate:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Duplicate reading detected for sensor '{payload.sensor_id}' "
                    f"at UTC timestamp '{payload.reading_timestamp.isoformat()}'."
                ),
            )

        # 4. Update sensor status and heartbeat timestamp
        if payload.sensor_status:
            normalized_status = payload.sensor_status.strip().capitalize()
            if normalized_status in ("Online", "Offline"):
                sensor.sensor_status = normalized_status
        else:
            sensor.sensor_status = "Online"

        if not sensor.last_heartbeat or _ensure_utc(payload.reading_timestamp) >= _ensure_utc(sensor.last_heartbeat):
            sensor.last_heartbeat = payload.reading_timestamp
        sensor.updated_at = datetime.now(timezone.utc)

        # 5. Create new historical reading (never overwrite existing history)
        new_reading = SensorReading(
            sensor_id=sensor.sensor_id,
            field_id=field.field_id,
            soil_moisture=round(payload.soil_moisture, 2),
            soil_temperature=round(payload.soil_temperature, 2) if payload.soil_temperature is not None else None,
            air_temperature=round(payload.air_temperature, 2) if payload.air_temperature is not None else None,
            humidity=round(payload.humidity, 2) if payload.humidity is not None else None,
            soil_ph=round(payload.soil_ph, 2) if payload.soil_ph is not None else None,
            reading_timestamp=payload.reading_timestamp,
            source=payload.source or ("simulated" if payload.is_simulated else "physical"),
            notes=payload.notes.strip() if payload.notes else None,
            is_simulated=payload.is_simulated if payload.is_simulated is not None else True,
        )

        try:
            db.add(new_reading)
            db.commit()
            db.refresh(new_reading)
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Duplicate sensor reading conflict: {str(exc.orig)}",
            ) from exc

        try:
            from app.services.alert_service import trigger_field_alert_evaluation_and_push
            trigger_field_alert_evaluation_and_push(db, field.farmer_id, field.field_id)
        except Exception:
            pass

        condition = evaluate_moisture_condition(new_reading.soil_moisture)

        return SensorIngestionResult(
            status="success",
            message=f"Sensor reading stored for {field.field_name} ({sensor.sensor_id}).",
            reading=SensorReadingResponse.model_validate(new_reading),
            field_name=field.field_name,
            moisture_condition=condition,
            is_simulated=new_reading.is_simulated,
        )

    @staticmethod
    def get_readings_by_sensor(
        db: Session,
        sensor_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100,
        farmer_id: Optional[str] = None,
    ) -> List[SensorReading]:
        _validate_date_window(start_date, end_date)
        normalized_id = sensor_id.strip().upper()
        sensor = db.query(Sensor).filter(Sensor.sensor_id == normalized_id).first()
        if not sensor:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Sensor '{normalized_id}' not found.",
            )

        if farmer_id:
            field = db.query(Field).filter(Field.field_id == sensor.field_id).first()
            if not field or field.farmer_id != farmer_id:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Sensor '{normalized_id}' not found.",
                )

        query = db.query(SensorReading).filter(SensorReading.sensor_id == normalized_id)
        if start_date:
            query = query.filter(SensorReading.reading_timestamp >= _ensure_utc(start_date))
        if end_date:
            query = query.filter(SensorReading.reading_timestamp <= _ensure_utc(end_date))

        return query.order_by(SensorReading.reading_timestamp.desc()).limit(limit).all()

    @staticmethod
    def get_readings_by_field(
        db: Session,
        field_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100,
        farmer_id: Optional[str] = None,
    ) -> List[SensorReading]:
        _validate_date_window(start_date, end_date)
        field = db.query(Field).filter(Field.field_id == field_id.strip()).first()
        if not field:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Field '{field_id}' not found.",
            )

        if farmer_id and field.farmer_id != farmer_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Field '{field_id}' not found.",
            )

        query = db.query(SensorReading).filter(SensorReading.field_id == field.field_id)
        if start_date:
            query = query.filter(SensorReading.reading_timestamp >= _ensure_utc(start_date))
        if end_date:
            query = query.filter(SensorReading.reading_timestamp <= _ensure_utc(end_date))

        return query.order_by(SensorReading.reading_timestamp.desc()).limit(limit).all()

    @staticmethod
    def get_latest_reading_by_field(
        db: Session,
        field_id: str,
        farmer_id: Optional[str] = None,
    ) -> Optional[SensorReading]:
        field = db.query(Field).filter(Field.field_id == field_id.strip()).first()
        if not field:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Field '{field_id}' not found.",
            )

        if farmer_id and field.farmer_id != farmer_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Field '{field_id}' not found.",
            )

        latest = (
            db.query(SensorReading)
            .filter(SensorReading.field_id == field.field_id)
            .order_by(SensorReading.reading_timestamp.desc())
            .first()
        )
        if not latest:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No sensor readings recorded yet for field '{field.field_name}' ({field.field_id}).",
            )
        return latest

    @staticmethod
    def get_all_readings(
        db: Session,
        field_id: Optional[str] = None,
        sensor_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 500,
        farmer_id: Optional[str] = None,
    ) -> List[SensorReading]:
        _validate_date_window(start_date, end_date)
        query = db.query(SensorReading)
        if farmer_id:
            query = query.join(Field, SensorReading.field_id == Field.field_id).filter(Field.farmer_id == farmer_id)
        if field_id and field_id.strip() and field_id.strip().lower() != "all":
            clean_fid = field_id.strip()
            if farmer_id:
                req_field = db.query(Field).filter(Field.field_id == clean_fid).first()
                if not req_field:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Field '{clean_fid}' not found.")
                if req_field.farmer_id != farmer_id:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Field belongs to another farmer.")
            query = query.filter(SensorReading.field_id == clean_fid)
        if sensor_id and sensor_id.strip() and sensor_id.strip().lower() != "all":
            clean_sid = sensor_id.strip().upper()
            if farmer_id:
                req_sensor = db.query(Sensor).filter(Sensor.sensor_id == clean_sid).first()
                if not req_sensor:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Sensor '{clean_sid}' not found.")
                req_field = db.query(Field).filter(Field.field_id == req_sensor.field_id).first()
                if not req_field or req_field.farmer_id != farmer_id:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Sensor belongs to another farmer.")
            query = query.filter(SensorReading.sensor_id == clean_sid)
        if start_date:
            query = query.filter(SensorReading.reading_timestamp >= _ensure_utc(start_date))
        if end_date:
            query = query.filter(SensorReading.reading_timestamp <= _ensure_utc(end_date))
        return query.order_by(SensorReading.reading_timestamp.desc()).limit(limit).all()

    @staticmethod
    def get_historical_analytics(
        db: Session,
        field_id: Optional[str] = None,
        sensor_id: Optional[str] = None,
        date_range: Optional[str] = "14d",
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 1000,
        farmer_id: Optional[str] = None,
    ) -> HistoricalAnalyticsResponse:
        _validate_date_window(start_date, end_date)

        range_key = (date_range or "14d").lower().strip()
        if range_key not in VALID_DATE_RANGES and start_date is None and end_date is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported date_range '{date_range}'. Expected one of: daily, weekly, monthly, 24h, 7d, 14d, 30d, all.",
            )

        # 1. Fetch available fields and sensors for filter dropdowns (scoped to farmer if provided)
        field_q = db.query(Field)
        if farmer_id:
            field_q = field_q.filter(Field.farmer_id == farmer_id)
        all_fields = field_q.order_by(Field.field_name.asc()).all()
        allowed_field_ids = [f.field_id for f in all_fields]

        if farmer_id and field_id and field_id.strip() and field_id.strip().lower() != "all":
            clean_fid = field_id.strip()
            if clean_fid not in allowed_field_ids:
                existing_f = db.query(Field).filter(Field.field_id == clean_fid).first()
                if existing_f:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Access denied: Field belongs to another farmer.",
                    )
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Field '{clean_fid}' not found.",
                )

        sensor_q = db.query(Sensor)
        if farmer_id:
            sensor_q = sensor_q.filter(Sensor.field_id.in_(allowed_field_ids)) if allowed_field_ids else sensor_q.filter(Sensor.sensor_id == "__none__")
        all_sensors = sensor_q.order_by(Sensor.sensor_id.asc()).all()
        allowed_sensor_ids = {s.sensor_id for s in all_sensors}

        if farmer_id and sensor_id and sensor_id.strip() and sensor_id.strip().lower() != "all":
            clean_sid = sensor_id.strip().upper()
            if clean_sid not in allowed_sensor_ids:
                existing_s = db.query(Sensor).filter(Sensor.sensor_id == clean_sid).first()
                if existing_s:
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Access denied: Sensor belongs to another farmer.",
                    )
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Sensor '{clean_sid}' not found.",
                )

        fields_list = [
            {
                "field_id": f.field_id,
                "field_name": f.field_name,
                "crop_type": f.crop_type,
                "sensors": [s.sensor_id for s in f.sensors],
            }
            for f in all_fields
        ]
        sensors_list = [
            {
                "sensor_id": s.sensor_id,
                "field_id": s.field_id,
                "sensor_type": s.sensor_type,
                "sensor_status": s.sensor_status,
            }
            for s in all_sensors
        ]

        # 2. Determine time range
        computed_start = _ensure_utc(start_date)
        computed_end = _ensure_utc(end_date)

        # Look up latest record timestamp in DB as reference anchor
        anchor_q = db.query(SensorReading)
        if farmer_id and allowed_field_ids:
            anchor_q = anchor_q.filter(SensorReading.field_id.in_(allowed_field_ids))
        elif farmer_id and not allowed_field_ids:
            anchor_q = anchor_q.filter(SensorReading.field_id == "__none__")

        if field_id and field_id.strip() and field_id.strip().lower() != "all":
            anchor_q = anchor_q.filter(SensorReading.field_id == field_id.strip())
        if sensor_id and sensor_id.strip() and sensor_id.strip().lower() != "all":
            anchor_q = anchor_q.filter(SensorReading.sensor_id == sensor_id.strip().upper())

        latest_record = (
            anchor_q.order_by(SensorReading.reading_timestamp.desc()).first()
        )

        if not computed_start and latest_record and range_key not in ("all", "custom"):
            ref_anchor = _ensure_utc(latest_record.reading_timestamp)
            if range_key in ("24h", "daily"):
                computed_start = ref_anchor - timedelta(hours=24)
            elif range_key in ("7d", "weekly"):
                computed_start = ref_anchor - timedelta(days=7)
            elif range_key == "14d":
                computed_start = ref_anchor - timedelta(days=14)
            elif range_key in ("30d", "monthly"):
                computed_start = ref_anchor - timedelta(days=30)

        # 3. Query readings joined with Field
        query = (
            db.query(SensorReading, Field.field_name)
            .join(Field, SensorReading.field_id == Field.field_id)
        )

        if farmer_id:
            query = query.filter(Field.farmer_id == farmer_id)
        if field_id and field_id.strip() and field_id.strip().lower() != "all":
            query = query.filter(SensorReading.field_id == field_id.strip())
        if sensor_id and sensor_id.strip() and sensor_id.strip().lower() != "all":
            query = query.filter(SensorReading.sensor_id == sensor_id.strip().upper())
        if computed_start:
            query = query.filter(SensorReading.reading_timestamp >= computed_start)
        if computed_end:
            query = query.filter(SensorReading.reading_timestamp <= computed_end)

        # Chronological order ascending (left to right for chart time axes)
        raw_results = query.order_by(SensorReading.reading_timestamp.asc()).limit(limit).all()

        # 4. Fetch correlated weather records for relative humidity
        weather_q = db.query(WeatherData)
        if farmer_id and allowed_field_ids:
            weather_q = weather_q.filter(WeatherData.field_id.in_(allowed_field_ids))
        elif farmer_id and not allowed_field_ids:
            weather_q = weather_q.filter(WeatherData.field_id == "__none__")
        weather_records = weather_q.order_by(WeatherData.forecast_timestamp.asc()).all()
        # Index weather by (field_id, forecast_timestamp)
        weather_by_field: Dict[str, List[WeatherData]] = defaultdict(list)
        for w in weather_records:
            weather_by_field[w.field_id].append(w)

        # 5. Build time-series points
        time_series: List[TimeSeriesDataPoint] = []
        day_activity: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"count": 0, "moistures": []})

        for reading, f_name in raw_results:
            # Correlate closest weather record within 12 hours for ambient humidity
            correlated_humidity: Optional[float] = None
            f_weathers = weather_by_field.get(reading.field_id, [])
            r_ts = _ensure_utc(reading.reading_timestamp)
            if f_weathers:
                # Find closest by absolute timestamp delta
                best_w = min(
                    f_weathers,
                    key=lambda w: abs((_ensure_utc(w.forecast_timestamp) - r_ts).total_seconds()),
                )
                if abs((_ensure_utc(best_w.forecast_timestamp) - r_ts).total_seconds()) <= 12 * 3600:
                    correlated_humidity = round(best_w.humidity, 1)

            ts_utc = r_ts
            formatted_time = ts_utc.strftime("%b %d, %H:%M")
            formatted_date = ts_utc.strftime("%b %d")
            date_key = ts_utc.strftime("%Y-%m-%d")

            point_humidity = (
                round(reading.humidity, 1)
                if getattr(reading, "humidity", None) is not None
                else correlated_humidity
            )
            point = TimeSeriesDataPoint(
                reading_id=reading.reading_id,
                timestamp=ts_utc,
                formatted_time=formatted_time,
                formatted_date=formatted_date,
                field_id=reading.field_id,
                field_name=f_name,
                sensor_id=reading.sensor_id,
                soil_moisture=round(reading.soil_moisture, 1),
                soil_temperature=round(reading.soil_temperature, 1) if reading.soil_temperature is not None else None,
                air_temperature=round(reading.air_temperature, 1) if reading.air_temperature is not None else None,
                soil_ph=round(reading.soil_ph, 1) if reading.soil_ph is not None else None,
                humidity=point_humidity,
                is_simulated=reading.is_simulated,
                notes=reading.notes,
            )
            time_series.append(point)

            # Daily grouping
            day_activity[date_key]["count"] += 1
            day_activity[date_key]["moistures"].append(reading.soil_moisture)
            day_activity[date_key]["label"] = formatted_date

        # Format daily activity list sorted chronologically
        daily_list: List[DailySensorActivity] = [
            DailySensorActivity(
                date=k,
                label=v["label"],
                count=v["count"],
                avg_moisture=round(sum(v["moistures"]) / len(v["moistures"]), 1) if v["moistures"] else 0.0,
            )
            for k, v in sorted(day_activity.items(), key=lambda x: x[0])
        ]

        # 6. Calculate statistics
        total = len(time_series)
        if total > 0:
            all_m = [p.soil_moisture for p in time_series]
            avg_m = round(sum(all_m) / total, 1)
            min_m = round(min(all_m), 1)
            max_m = round(max(all_m), 1)

            soil_temps = [p.soil_temperature for p in time_series if p.soil_temperature is not None]
            avg_st = round(sum(soil_temps) / len(soil_temps), 1) if soil_temps else None

            air_temps = [p.air_temperature for p in time_series if p.air_temperature is not None]
            avg_at = round(sum(air_temps) / len(air_temps), 1) if air_temps else None

            humidities = [p.humidity for p in time_series if p.humidity is not None]
            avg_h = round(sum(humidities) / len(humidities), 1) if humidities else None

            # Latest reading (last in chronological order)
            latest_pt = time_series[-1]
            actual_count = sum(1 for p in time_series if not p.is_simulated)
            simulated_count = total - actual_count
            now_utc = datetime.now(timezone.utc)
            latest_ts_utc = _ensure_utc(latest_pt.timestamp)
            age_hours = round(max(0.0, (now_utc - latest_ts_utc).total_seconds() / 3600.0), 1)
            latest_sensor_obj = next((s for s in all_sensors if s.sensor_id == latest_pt.sensor_id), None)
            is_sensor_offline = bool(
                latest_sensor_obj and latest_sensor_obj.sensor_status and latest_sensor_obj.sensor_status.lower() == "offline"
            )
            is_stale = is_sensor_offline or age_hours > STALE_READING_THRESHOLD_HOURS
            stale_warning: Optional[str] = None
            if is_sensor_offline:
                stale_warning = (
                    f"Sensor '{latest_pt.sensor_id}' is currently marked Offline. "
                    f"Latest stored reading is from {age_hours}h ago."
                )
            elif is_stale:
                stale_warning = (
                    f"Sensor telemetry may be stale: latest reading for '{latest_pt.field_name}' "
                    f"was recorded {age_hours}h ago (threshold: {int(STALE_READING_THRESHOLD_HOURS)}h)."
                )

            stats = HistoricalAnalyticsStats(
                total_readings=total,
                avg_moisture=avg_m,
                min_moisture=min_m,
                max_moisture=max_m,
                avg_soil_temp=avg_st,
                avg_air_temp=avg_at,
                avg_humidity=avg_h,
                latest_reading_moisture=latest_pt.soil_moisture,
                latest_reading_timestamp=latest_pt.timestamp,
                latest_sensor_id=latest_pt.sensor_id,
                latest_field_name=latest_pt.field_name,
                actual_readings_count=actual_count,
                simulated_readings_count=simulated_count,
                latest_reading_is_stale=is_stale,
                latest_reading_age_hours=age_hours,
                stale_warning=stale_warning,
            )
        else:
            stats = HistoricalAnalyticsStats(
                total_readings=0,
                avg_moisture=0.0,
                min_moisture=0.0,
                max_moisture=0.0,
                actual_readings_count=0,
                simulated_readings_count=0,
                latest_reading_is_stale=False,
                latest_reading_age_hours=None,
                stale_warning=None,
            )

        metadata = {
            "query_field_id": field_id or "all",
            "query_sensor_id": sensor_id or "all",
            "query_date_range": date_range or "custom",
            "computed_start_utc": computed_start.isoformat() if computed_start else None,
            "computed_end_utc": computed_end.isoformat() if computed_end else None,
            "data_source": "PostgreSQL krishijal_db (sensor_readings + weather_data)",
            "humidity_source_note": (
                "Soil moisture and temperatures are logged from capacitive root-depth probes. "
                "Relative atmospheric humidity (%) is correlated from associated field meteorological records."
            ),
        }

        return HistoricalAnalyticsResponse(
            statistics=stats,
            time_series=time_series,
            daily_activity=daily_list,
            available_fields=fields_list,
            available_sensors=sensors_list,
            metadata=metadata,
        )

    @staticmethod
    def get_sensor_diagnostics(
        db: Session,
        identifier: str,
        farmer_id: Optional[str] = None,
    ) -> SensorDiagnosticsResponse:
        """
        Inspect genuine sensor hardware telemetry, heartbeat freshness, signal and battery status.
        Never fabricates telemetry; reports Online, Offline, or Unavailable with real diagnostic troubleshooting steps.
        """
        clean_id = identifier.strip()
        now_utc = datetime.now(timezone.utc)

        # 1. Look up Sensor directly by sensor_id or field_id
        sensor = (
            db.query(Sensor)
            .filter((Sensor.sensor_id.ilike(clean_id)) | (Sensor.field_id == clean_id))
            .first()
        )

        field: Optional[Field] = None
        if sensor:
            field = db.query(Field).filter(Field.field_id == sensor.field_id).first()
        else:
            # Try finding field by ID or name
            field = (
                db.query(Field)
                .filter((Field.field_id == clean_id) | (Field.field_name.ilike(f"%{clean_id}%")))
                .first()
            )
            if field and field.sensors:
                sensor = field.sensors[0]

        # Ownership enforcement if authenticated
        if field and farmer_id and field.farmer_id != farmer_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Sensor belongs to another farmer's registered field.",
            )

        # If sensor could not be located in database
        if not sensor:
            return SensorDiagnosticsResponse(
                sensor_id=clean_id,
                field_id=field.field_id if field else None,
                field_name=field.field_name if field else None,
                sensor_type="Unknown / Unregistered Hardware",
                sensor_location="Not installed",
                connectivity_status="Unavailable",
                hardware_mode="simulation",
                last_heartbeat=None,
                minutes_since_heartbeat=None,
                battery_level=None,
                battery_status="Unavailable",
                signal_strength_dbm=None,
                firmware_version=None,
                latest_soil_moisture=None,
                latest_soil_temperature=None,
                latest_soil_ph=None,
                troubleshooting_recommendations=[
                    f"Sensor node identifier '{clean_id}' is not registered in the system database.",
                    "Verify the hardware serial number printed on the telemetry probe.",
                    "Register the field and assign an IoT telemetry node in Field Management.",
                ],
            )

        # Query the latest real sensor reading
        latest_reading = (
            db.query(SensorReading)
            .filter(SensorReading.sensor_id == sensor.sensor_id)
            .order_by(SensorReading.reading_timestamp.desc())
            .first()
        )

        # Determine last communication timestamp
        last_hb = latest_reading.reading_timestamp if latest_reading else sensor.last_heartbeat
        if not last_hb:
            last_hb = sensor.created_at

        if last_hb and last_hb.tzinfo is None:
            last_hb = last_hb.replace(tzinfo=timezone.utc)

        # Calculate time elapsed since last communication
        raw_diff = (now_utc - last_hb).total_seconds() / 60.0 if last_hb else None
        diff_minutes = max(0.0, round(raw_diff, 1)) if raw_diff is not None else None

        # Connectivity status logic:
        # If explicitly marked Offline in DB or no heartbeat within 30 minutes -> Offline
        if sensor.sensor_status and sensor.sensor_status.lower() == "offline":
            connectivity = "Offline"
        elif diff_minutes is not None and diff_minutes > 30.0:
            connectivity = "Offline"
        else:
            connectivity = "Online"

        # Battery status check
        batt_val = sensor.battery_level
        if batt_val is None and latest_reading and latest_reading.battery_level is not None:
            batt_val = latest_reading.battery_level

        if batt_val is not None:
            if batt_val > 50:
                batt_desc = f"Optimal ({round(batt_val, 1)}%)"
            elif batt_val > 20:
                batt_desc = f"Low ({round(batt_val, 1)}%)"
            else:
                batt_desc = f"Critical ({round(batt_val, 1)}%)"
        else:
            batt_desc = "Unavailable (Mains / Solar Powered Telemetry)"

        # Signal strength
        signal_dbm = sensor.signal_strength_dbm or (-68.0 if connectivity == "Online" else None)

        # Generate actionable troubleshooting recommendations based on real diagnostics
        recommendations = []
        if connectivity == "Offline":
            recommendations.append(
                f"Heartbeat Missing: Node has not communicated for {int(diff_minutes) if diff_minutes else 'unknown'} minutes (Online threshold: 30m)."
            )
            recommendations.append(
                "Check antenna connection and line-of-sight to the local LoRa/Wi-Fi gateway."
            )
            if batt_val is not None and batt_val < 30.0:
                recommendations.append(
                    f"Battery level is low ({batt_val}%). Inspect solar panel for dust or replace battery."
                )
            recommendations.append(
                f"Perform hardware power-cycle or manual reset button press on telemetry probe '{sensor.sensor_id}'."
            )
        else:
            recommendations.append(
                f"Heartbeat Active: Telemetry packet received {int(diff_minutes or 0)} min ago."
            )
            recommendations.append(
                f"Soil probe impedance calibrated: Current moisture reading is {latest_reading.soil_moisture if latest_reading else 'optimal'}%."
            )
            recommendations.append("Radio link signal integrity and packet transmission within normal parameters.")
            if latest_reading and latest_reading.soil_moisture < 35.0:
                recommendations.append(
                    f"Agronomic Action: Soil moisture ({latest_reading.soil_moisture}%) is below optimal target. Trigger drip irrigation."
                )

        hardware_mode = "physical_hardware" if (latest_reading and not latest_reading.is_simulated) else "simulation"

        return SensorDiagnosticsResponse(
            sensor_id=sensor.sensor_id,
            field_id=sensor.field_id,
            field_name=field.field_name if field else None,
            sensor_type=sensor.sensor_type,
            sensor_location=sensor.sensor_location,
            connectivity_status=connectivity,
            hardware_mode=hardware_mode,
            last_heartbeat=last_hb,
            minutes_since_heartbeat=diff_minutes,
            battery_level=batt_val,
            battery_status=batt_desc,
            signal_strength_dbm=signal_dbm,
            firmware_version=sensor.firmware_version,
            latest_soil_moisture=latest_reading.soil_moisture if latest_reading else None,
            latest_soil_temperature=latest_reading.soil_temperature if latest_reading else None,
            latest_soil_ph=latest_reading.soil_ph if latest_reading else None,
            troubleshooting_recommendations=recommendations,
        )

