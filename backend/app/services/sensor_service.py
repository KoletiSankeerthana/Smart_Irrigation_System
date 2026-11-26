from datetime import datetime, timedelta, timezone
from typing import List, Optional, Dict, Any
from collections import defaultdict
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status

from app.models.sensor import Sensor, SensorReading
from app.models.field import Field
from app.models.weather import WeatherData
from app.schemas.sensor import (
    SensorReadingCreate,
    SensorIngestionResult,
    SensorReadingResponse,
    HistoricalAnalyticsResponse,
    HistoricalAnalyticsStats,
    TimeSeriesDataPoint,
    DailySensorActivity,
)


def evaluate_moisture_condition(moisture: float) -> str:
    if moisture < 35.0:
        return "low"
    elif moisture >= 75.0:
        return "sufficient"
    return "moderate"


class SensorService:
    @staticmethod
    def ingest_reading(db: Session, payload: SensorReadingCreate) -> SensorIngestionResult:
        # 1. Identify registered sensor
        sensor = db.query(Sensor).filter(Sensor.sensor_id == payload.sensor_id).first()
        if not sensor:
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

        # 2b. If caller supplied an explicit field_id, verify that sensor belongs to it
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

        # 4. Update sensor status if provided
        if payload.sensor_status:
            normalized_status = payload.sensor_status.strip().capitalize()
            if normalized_status in ("Online", "Offline"):
                sensor.sensor_status = normalized_status

        # 5. Create new historical reading (never overwrite existing history)
        new_reading = SensorReading(
            sensor_id=sensor.sensor_id,
            field_id=field.field_id,
            soil_moisture=round(payload.soil_moisture, 2),
            soil_temperature=round(payload.soil_temperature, 2) if payload.soil_temperature is not None else None,
            air_temperature=round(payload.air_temperature, 2) if payload.air_temperature is not None else None,
            soil_ph=round(payload.soil_ph, 2) if payload.soil_ph is not None else None,
            reading_timestamp=payload.reading_timestamp,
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
            query = query.filter(SensorReading.reading_timestamp >= start_date)
        if end_date:
            query = query.filter(SensorReading.reading_timestamp <= end_date)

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
            query = query.filter(SensorReading.reading_timestamp >= start_date)
        if end_date:
            query = query.filter(SensorReading.reading_timestamp <= end_date)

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
        query = db.query(SensorReading)
        if farmer_id:
            query = query.join(Field, SensorReading.field_id == Field.field_id).filter(Field.farmer_id == farmer_id)
        if field_id and field_id.strip() and field_id.strip().lower() != "all":
            query = query.filter(SensorReading.field_id == field_id.strip())
        if sensor_id and sensor_id.strip() and sensor_id.strip().lower() != "all":
            query = query.filter(SensorReading.sensor_id == sensor_id.strip())
        if start_date:
            query = query.filter(SensorReading.reading_timestamp >= start_date)
        if end_date:
            query = query.filter(SensorReading.reading_timestamp <= end_date)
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
        # 1. Fetch available fields and sensors for filter dropdowns (scoped to farmer if provided)
        field_q = db.query(Field)
        if farmer_id:
            field_q = field_q.filter(Field.farmer_id == farmer_id)
        all_fields = field_q.order_by(Field.field_name.asc()).all()
        allowed_field_ids = [f.field_id for f in all_fields]

        sensor_q = db.query(Sensor)
        if farmer_id:
            sensor_q = sensor_q.filter(Sensor.field_id.in_(allowed_field_ids)) if allowed_field_ids else sensor_q.filter(Sensor.sensor_id == "__none__")
        all_sensors = sensor_q.order_by(Sensor.sensor_id.asc()).all()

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
            }
            for s in all_sensors
        ]

        # 2. Determine time range
        computed_start = start_date
        computed_end = end_date

        # Look up latest record timestamp in DB as reference anchor
        anchor_q = db.query(SensorReading)
        if farmer_id and allowed_field_ids:
            anchor_q = anchor_q.filter(SensorReading.field_id.in_(allowed_field_ids))
        elif farmer_id and not allowed_field_ids:
            anchor_q = anchor_q.filter(SensorReading.field_id == "__none__")

        latest_record = (
            anchor_q.order_by(SensorReading.reading_timestamp.desc()).first()
        )

        if not computed_start and latest_record and date_range and date_range.lower() != "all":
            ref_anchor = latest_record.reading_timestamp
            range_key = date_range.lower().strip()
            if range_key == "24h":
                computed_start = ref_anchor - timedelta(hours=24)
            elif range_key == "7d":
                computed_start = ref_anchor - timedelta(days=7)
            elif range_key == "14d":
                computed_start = ref_anchor - timedelta(days=14)
            elif range_key == "30d":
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
            query = query.filter(SensorReading.sensor_id == sensor_id.strip())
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
            if f_weathers:
                # Find closest by absolute timestamp delta
                best_w = min(
                    f_weathers,
                    key=lambda w: abs((w.forecast_timestamp - reading.reading_timestamp).total_seconds()),
                )
                if abs((best_w.forecast_timestamp - reading.reading_timestamp).total_seconds()) <= 12 * 3600:
                    correlated_humidity = round(best_w.humidity, 1)

            ts_utc = reading.reading_timestamp
            formatted_time = ts_utc.strftime("%b %d, %H:%M")
            formatted_date = ts_utc.strftime("%b %d")
            date_key = ts_utc.strftime("%Y-%m-%d")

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
                humidity=correlated_humidity,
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
            )
        else:
            stats = HistoricalAnalyticsStats(
                total_readings=0,
                avg_moisture=0.0,
                min_moisture=0.0,
                max_moisture=0.0,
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
