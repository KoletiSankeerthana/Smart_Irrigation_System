"""Stage 17 Advanced Water Conservation & Sustainability Analytics Service.

Strictly distinguishes:
- Actual recorded water consumption (only non-null metered IrrigationHistory / ValveCommandRecord volumes)
- Estimated agronomic requirement (calculated from valid fresh soil moisture, field thresholds, crop ETc, area)
- ML-predicted irrigation volume (from persisted IrrigationScheduleRecord ML outputs when available)
- Recommended irrigation volume & computed difference / potential optimization opportunities

Never invents missing metered water volumes, never labels estimated differences as verified
measured savings, and surfaces stale/missing sensor limitations transparently across EN/HI/KN.
"""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.ml.feature_engineering import calculate_reference_et0, get_crop_kc
from app.ml.schedule_optimizer import _resolve_irrigation_system, calculate_agronomic_requirement
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import (
    IrrigationHistory,
    IrrigationScheduleRecord,
    ValveCommandRecord,
)
from app.models.sensor import Sensor, SensorReading
from app.models.weather import WeatherData
from app.services.sensor_service import classify_sensor_effective_status
from app.services.threshold_utils import resolve_field_thresholds

VALID_SUSTAINABILITY_PERIODS = {"daily", "weekly", "monthly", "seasonal"}
VALID_SUSTAINABILITY_WINDOWS = {"24h", "7d", "14d", "30d", "90d", "all", "custom"}


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _season_bucket(dt_utc: datetime) -> Tuple[str, str]:
    m = dt_utc.month
    y = dt_utc.year
    if 6 <= m <= 10:
        return f"{y}-S1-Kharif", f"Kharif {y}"
    if m >= 11:
        return f"{y}-S2-Rabi", f"Rabi {y}"
    if m <= 3:
        return f"{y - 1}-S2-Rabi", f"Rabi {y - 1}"
    return f"{y}-S3-Zaid", f"Zaid {y}"


def _period_bucket(dt_utc: datetime, period_key: str) -> Tuple[str, str]:
    if period_key == "seasonal":
        return _season_bucket(dt_utc)
    if period_key == "monthly":
        return dt_utc.strftime("%Y-%m"), dt_utc.strftime("%b %Y")
    if period_key == "weekly":
        iso_year, iso_week, _ = dt_utc.isocalendar()
        week_start = dt_utc - timedelta(days=dt_utc.weekday())
        return f"{iso_year}-W{iso_week:02d}", f"Wk {week_start.strftime('%b %d')}"
    return dt_utc.strftime("%Y-%m-%d"), dt_utc.strftime("%b %d")


def compute_sustainability_analytics(
    db: Session,
    farmer: Farmer,
    period: str = "weekly",
    date_range: str = "all",
    field_id: Optional[str] = None,
    crop_type: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Compute strictly farmer-isolated water consumption, conservation, crop, and sustainability metrics."""
    period_key = (period or "weekly").strip().lower()
    if period_key not in VALID_SUSTAINABILITY_PERIODS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid period '{period}'. Expected one of: daily, weekly, monthly, seasonal.",
        )

    window_key = (date_range or "all").strip().lower()
    if window_key not in VALID_SUSTAINABILITY_WINDOWS and start_date is None and end_date is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid date_range '{date_range}'. Expected one of: 24h, 7d, 14d, 30d, 90d, all, custom.",
        )

    s_utc = _ensure_utc(start_date)
    e_utc = _ensure_utc(end_date)
    if s_utc and e_utc and s_utc > e_utc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date range: start_date must be earlier than or equal to end_date.",
        )

    now_utc = datetime.now(timezone.utc)
    if s_utc is None and window_key not in ("all", "custom"):
        days_map = {"24h": 1, "7d": 7, "14d": 14, "30d": 30, "90d": 90}
        s_utc = now_utc - timedelta(days=days_map[window_key])

    all_farmer_fields = (
        db.query(Field)
        .filter(Field.farmer_id == farmer.farmer_id)
        .order_by(Field.field_name.asc())
        .all()
    )
    fields_by_id = {f.field_id: f for f in all_farmer_fields}

    clean_fid = field_id.strip() if (field_id and field_id.strip() and field_id.strip().lower() != "all") else None
    if clean_fid:
        if clean_fid not in fields_by_id:
            other = db.query(Field).filter(Field.field_id == clean_fid).first()
            if other:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: You do not own this field.",
                )
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Field '{clean_fid}' not found.")

    clean_crop = crop_type.strip().lower() if (crop_type and crop_type.strip() and crop_type.strip().lower() != "all") else None

    target_fields = [
        f for f in all_farmer_fields
        if (clean_fid is None or f.field_id == clean_fid)
        and (clean_crop is None or (f.crop_type or "").strip().lower() == clean_crop)
    ]
    target_field_ids = [f.field_id for f in target_fields]

    # Collect available filter lists from all farmer fields
    available_fields = [
        {"field_id": f.field_id, "field_name": f.field_name, "crop_type": f.crop_type}
        for f in all_farmer_fields
    ]
    available_crops = sorted({f.crop_type for f in all_farmer_fields if f.crop_type and f.crop_type.strip()})

    # Query records strictly scoped to farmer_id and selected target fields
    hist_rows: List[IrrigationHistory] = []
    standalone_valve_rows: List[ValveCommandRecord] = []
    sched_rows: List[IrrigationScheduleRecord] = []
    reading_rows: List[SensorReading] = []
    weather_rows: List[WeatherData] = []
    sensors_by_field: Dict[str, Sensor] = {}

    if target_field_ids:
        hq = db.query(IrrigationHistory).filter(
            IrrigationHistory.farmer_id == farmer.farmer_id,
            IrrigationHistory.field_id.in_(target_field_ids),
        )
        if s_utc:
            hq = hq.filter(IrrigationHistory.started_at >= s_utc)
        if e_utc:
            hq = hq.filter(IrrigationHistory.started_at <= e_utc)
        hist_rows = hq.order_by(IrrigationHistory.started_at.asc()).all()

        vq = db.query(ValveCommandRecord).filter(
            ValveCommandRecord.farmer_id == farmer.farmer_id,
            ValveCommandRecord.field_id.in_(target_field_ids),
            ValveCommandRecord.irrigation_history_id.is_(None),
            ValveCommandRecord.status == "COMPLETED",
            ValveCommandRecord.command_type == "OPEN",
        )
        if s_utc:
            vq = vq.filter(ValveCommandRecord.created_at >= s_utc)
        if e_utc:
            vq = vq.filter(ValveCommandRecord.created_at <= e_utc)
        standalone_valve_rows = vq.all()

        sq = db.query(IrrigationScheduleRecord).filter(
            IrrigationScheduleRecord.farmer_id == farmer.farmer_id,
            IrrigationScheduleRecord.field_id.in_(target_field_ids),
        )
        if s_utc:
            sq = sq.filter(IrrigationScheduleRecord.created_at >= s_utc)
        if e_utc:
            sq = sq.filter(IrrigationScheduleRecord.created_at <= e_utc)
        sched_rows = sq.order_by(IrrigationScheduleRecord.created_at.desc()).all()

        rq = db.query(SensorReading).filter(SensorReading.field_id.in_(target_field_ids))
        if s_utc:
            rq = rq.filter(SensorReading.reading_timestamp >= s_utc)
        if e_utc:
            rq = rq.filter(SensorReading.reading_timestamp <= e_utc)
        reading_rows = rq.order_by(SensorReading.reading_timestamp.asc()).all()

        wq = db.query(WeatherData).filter(WeatherData.field_id.in_(target_field_ids))
        if s_utc:
            wq = wq.filter(WeatherData.forecast_timestamp >= s_utc)
        if e_utc:
            wq = wq.filter(WeatherData.forecast_timestamp <= e_utc)
        weather_rows = wq.order_by(WeatherData.forecast_timestamp.asc()).all()

        for s in db.query(Sensor).filter(Sensor.field_id.in_(target_field_ids)).all():
            sensors_by_field.setdefault(s.field_id, s)

    # 1. Bucket time series cleanly (never inventing 0 for unmetered water!)
    buckets: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
        "label": "",
        "metered_liters": 0.0,
        "metered_cycles": 0,
        "unmetered_cycles": 0,
        "total_cycles": 0,
        "physical_iot_liters": 0.0,
        "simulated_liters": 0.0,
        "rain_samples": [],
        "moisture_samples": [],
    })

    field_actual_liters: Dict[str, float] = defaultdict(float)
    field_metered_cycles: Dict[str, int] = defaultdict(int)
    field_unmetered_cycles: Dict[str, int] = defaultdict(int)
    field_total_cycles: Dict[str, int] = defaultdict(int)
    physical_cycles = 0
    simulated_cycles = 0

    for h in hist_rows:
        ts = _ensure_utc(h.started_at) or now_utc
        b_key, b_label = _period_bucket(ts, period_key)
        b = buckets[b_key]
        b["label"] = b_label
        b["total_cycles"] += 1
        field_total_cycles[h.field_id] += 1

        is_iot = h.mode == "physical_iot"
        if is_iot:
            physical_cycles += 1
        else:
            simulated_cycles += 1

        if h.water_volume_liters is not None:
            vol = float(h.water_volume_liters)
            b["metered_cycles"] += 1
            b["metered_liters"] += vol
            if is_iot:
                b["physical_iot_liters"] += vol
            else:
                b["simulated_liters"] += vol
            field_actual_liters[h.field_id] += vol
            field_metered_cycles[h.field_id] += 1
        else:
            b["unmetered_cycles"] += 1
            field_unmetered_cycles[h.field_id] += 1

    for vc in standalone_valve_rows:
        ts = _ensure_utc(vc.started_at or vc.created_at) or now_utc
        b_key, b_label = _period_bucket(ts, period_key)
        b = buckets[b_key]
        b["label"] = b_label
        b["total_cycles"] += 1
        field_total_cycles[vc.field_id] += 1
        is_iot = vc.execution_source == "physical"
        if is_iot:
            physical_cycles += 1
        else:
            simulated_cycles += 1
        if vc.actual_water_liters is not None:
            vol = float(vc.actual_water_liters)
            b["metered_cycles"] += 1
            b["metered_liters"] += vol
            if is_iot:
                b["physical_iot_liters"] += vol
            else:
                b["simulated_liters"] += vol
            field_actual_liters[vc.field_id] += vol
            field_metered_cycles[vc.field_id] += 1
        else:
            b["unmetered_cycles"] += 1
            field_unmetered_cycles[vc.field_id] += 1

    field_moisture_samples: Dict[str, List[float]] = defaultdict(list)
    for r in reading_rows:
        ts = _ensure_utc(r.reading_timestamp) or now_utc
        b_key, b_label = _period_bucket(ts, period_key)
        b = buckets[b_key]
        b["label"] = b_label
        if r.soil_moisture is not None and 0.0 <= float(r.soil_moisture) <= 100.0:
            val = float(r.soil_moisture)
            b["moisture_samples"].append(val)
            field_moisture_samples[r.field_id].append(val)

    for w in weather_rows:
        ts = _ensure_utc(w.forecast_timestamp) or now_utc
        b_key, b_label = _period_bucket(ts, period_key)
        b = buckets[b_key]
        b["label"] = b_label
        if w.expected_precipitation_mm is not None:
            b["rain_samples"].append(float(w.expected_precipitation_mm))

    time_series = [
        {
            "period_key": k,
            "label": v["label"],
            "actual_water_liters": round(v["metered_liters"], 1) if v["metered_cycles"] > 0 else None,
            "metered_cycles": v["metered_cycles"],
            "unmetered_cycles": v["unmetered_cycles"],
            "total_cycles": v["total_cycles"],
            "expected_rainfall_mm": (
                round(sum(v["rain_samples"]) / len(v["rain_samples"]), 2) if v["rain_samples"] else None
            ),
            "avg_soil_moisture_pct": (
                round(sum(v["moisture_samples"]) / len(v["moisture_samples"]), 1)
                if v["moisture_samples"]
                else None
            ),
            "physical_iot_liters": round(v["physical_iot_liters"], 1),
            "simulated_liters": round(v["simulated_liters"], 1),
        }
        for k, v in sorted(buckets.items(), key=lambda x: x[0])
    ]

    # 2. Per-field comparison (Actual vs Estimated vs ML Predicted vs Recommended)
    latest_reading_by_field: Dict[str, Optional[SensorReading]] = {}
    latest_weather_by_field: Dict[str, Optional[WeatherData]] = {}
    scheds_by_field: Dict[str, List[IrrigationScheduleRecord]] = defaultdict(list)
    for sc in sched_rows:
        scheds_by_field[sc.field_id].append(sc)

    for f in target_fields:
        latest_reading_by_field[f.field_id] = (
            db.query(SensorReading)
            .filter(SensorReading.field_id == f.field_id)
            .order_by(SensorReading.reading_timestamp.desc())
            .first()
        )
        latest_weather_by_field[f.field_id] = (
            db.query(WeatherData)
            .filter(WeatherData.field_id == f.field_id)
            .order_by(WeatherData.forecast_timestamp.desc())
            .first()
        )

    field_comparisons: List[Dict[str, Any]] = []
    crop_agg: Dict[str, Dict[str, Any]] = {}
    fresh_fields_cnt = 0
    stale_or_missing_cnt = 0
    total_conserved_opportunity = 0.0
    any_opportunity = False
    rain_deferral_fields: List[Field] = []
    high_consumption_fields: List[Tuple[Field, float, float]] = []
    repeated_schedule_fields: List[Tuple[Field, int]] = []

    for f in target_fields:
        sensor = sensors_by_field.get(f.field_id)
        lr = latest_reading_by_field.get(f.field_id)
        lw = latest_weather_by_field.get(f.field_id)
        eff_st, is_stale = classify_sensor_effective_status(
            sensor.sensor_status if sensor else "Online",
            lr.reading_timestamp if lr else None,
            now=now_utc,
        )
        has_missing = lr is None or not f.crop_type or (f.area_acres or 0) <= 0
        if not is_stale and not has_missing:
            fresh_fields_cnt += 1
        else:
            stale_or_missing_cnt += 1

        f_scheds = scheds_by_field.get(f.field_id, [])
        est_vals = [float(s.estimated_requirement_liters) for s in f_scheds if s.estimated_requirement_liters is not None]
        ml_vals = [float(s.ml_predicted_volume_liters) for s in f_scheds if s.ml_predicted_volume_liters is not None]
        rec_vals = [float(s.recommended_volume_liters) for s in f_scheds if s.recommended_volume_liters is not None]
        conserved_vals = [float(s.water_conserved_liters) for s in f_scheds if (s.water_conserved_liters or 0.0) > 0]

        est_liters: Optional[float] = round(sum(est_vals), 1) if est_vals else None
        ml_liters: Optional[float] = round(sum(ml_vals), 1) if ml_vals else None
        rec_liters: Optional[float] = round(sum(rec_vals), 1) if rec_vals else None

        # Only derive fallback agronomic estimate if telemetry is fresh & crop/area are valid
        if est_liters is None and lr is not None and not is_stale and f.crop_type and (f.area_acres or 0) > 0:
            min_thr, max_thr = resolve_field_thresholds(f.crop_type, f.moisture_threshold_min, f.moisture_threshold_max)
            sys_prof = _resolve_irrigation_system(f.crop_type, f.irrigation_type)
            et0 = float(lw.et0_mm) if (lw and lw.et0_mm is not None) else (
                calculate_reference_et0(float(lw.temperature), float(lw.humidity), float(lw.wind_speed)) if lw else 4.2
            )
            kc = get_crop_kc(f.crop_type, f.growth_stage)
            agro = calculate_agronomic_requirement(
                soil_moisture_pct=float(lr.soil_moisture),
                crop_type=f.crop_type,
                growth_stage=f.growth_stage,
                soil_type=f.soil_type,
                area_acres=float(f.area_acres),
                min_threshold_pct=min_thr,
                max_threshold_pct=max_thr,
                etc_mm=round(et0 * kc, 2),
                expected_precipitation_mm=float(lw.expected_precipitation_mm) if (lw and lw.expected_precipitation_mm is not None) else None,
                irrigation_efficiency=sys_prof["efficiency"],
                has_weather_data=lw is not None,
            )
            if agro["estimated_requirement_liters"] is not None:
                est_liters = round(float(agro["estimated_requirement_liters"]), 1)

        m_cnt = field_metered_cycles[f.field_id]
        u_cnt = field_unmetered_cycles[f.field_id]
        t_cnt = field_total_cycles[f.field_id]
        actual_liters: Optional[float] = round(field_actual_liters[f.field_id], 1) if m_cnt > 0 else None

        diff_liters: Optional[float] = (
            round(actual_liters - est_liters, 1) if (actual_liters is not None and est_liters is not None) else None
        )

        # Potential savings opportunity = recorded rain/duplicate deferral opportunity + excess above estimated need
        field_opp = sum(conserved_vals)
        if diff_liters is not None and diff_liters > 0:
            field_opp += diff_liters
        opp_liters: Optional[float] = round(field_opp, 1) if (conserved_vals or (diff_liters is not None and diff_liters > 0)) else None
        if opp_liters is not None:
            total_conserved_opportunity += opp_liters
            any_opportunity = True

        # Agronomic alignment efficiency ONLY when both actual metered & estimated exist (>0)
        eff_pct: Optional[float] = None
        if actual_liters is not None and actual_liters > 0 and est_liters is not None and est_liters > 0:
            eff_pct = round(max(0.0, 100.0 - (abs(actual_liters - est_liters) / est_liters) * 100.0), 1)

        if lw and (float(lw.rainfall_probability or 0.0) >= 55.0 or float(lw.expected_precipitation_mm or 0.0) >= 5.0):
            rain_deferral_fields.append(f)
        if actual_liters is not None and est_liters is not None and est_liters > 0 and actual_liters > est_liters * 1.25:
            high_consumption_fields.append((f, actual_liters, est_liters))
        req_sched_count = sum(1 for s in f_scheds if s.irrigation_required or s.status == "scheduled")
        if req_sched_count >= 3:
            repeated_schedule_fields.append((f, req_sched_count))

        m_samples = field_moisture_samples.get(f.field_id, [])
        avg_sm = round(sum(m_samples) / len(m_samples), 1) if m_samples else (round(float(lr.soil_moisture), 1) if lr else None)

        src_note = (
            f"{m_cnt} metered / {u_cnt} unmetered cycles"
            if t_cnt > 0
            else "No irrigation logs in selected period"
        )
        field_comparisons.append({
            "field_id": f.field_id,
            "field_name": f.field_name,
            "crop_type": f.crop_type,
            "area_acres": f.area_acres,
            "actual_recorded_water_liters": actual_liters,
            "estimated_requirement_liters": est_liters,
            "ml_predicted_volume_liters": ml_liters,
            "recommended_volume_liters": rec_liters,
            "actual_vs_estimated_diff_liters": diff_liters,
            "potential_savings_opportunity_liters": opp_liters,
            "efficiency_indicator_pct": eff_pct,
            "irrigation_frequency": t_cnt,
            "metered_cycles": m_cnt,
            "unmetered_cycles": u_cnt,
            "avg_soil_moisture_pct": avg_sm,
            "sensor_status": eff_st if sensor else ("online" if lr and not is_stale else "stale"),
            "is_stale_sensor": is_stale,
            "has_missing_data": has_missing,
            "data_source_note": src_note,
        })

        # Crop-wise aggregation
        c_name = (f.crop_type or "Unspecified").strip()
        ca = crop_agg.setdefault(c_name, {
            "crop_type": c_name,
            "fields_count": 0,
            "actual_sum": 0.0,
            "has_actual": False,
            "est_sum": 0.0,
            "has_est": False,
            "seasonal_sum": 0.0,
            "has_seasonal": False,
            "irrigation_frequency": 0,
            "metered_cycles": 0,
            "unmetered_cycles": 0,
            "moisture_samples": [],
        })
        ca["fields_count"] += 1
        ca["irrigation_frequency"] += t_cnt
        ca["metered_cycles"] += m_cnt
        ca["unmetered_cycles"] += u_cnt
        if actual_liters is not None:
            ca["actual_sum"] += actual_liters
            ca["has_actual"] = True
        if est_liters is not None:
            ca["est_sum"] += est_liters
            ca["has_est"] = True
        if f.crop_type and (f.area_acres or 0) > 0:
            et0_crop = float(lw.et0_mm) if (lw and lw.et0_mm is not None) else 4.2
            etc_crop = et0_crop * get_crop_kc(f.crop_type, f.growth_stage)
            # 120-day crop season reference ETc requirement over field area (1 mm * 1 acre = 4046.86 L)
            ca["seasonal_sum"] += round(etc_crop * 120.0 * float(f.area_acres) * 4046.86, 0)
            ca["has_seasonal"] = True
        if avg_sm is not None:
            ca["moisture_samples"].append(avg_sm)

    crop_breakdown = [
        {
            "crop_type": c["crop_type"],
            "fields_count": c["fields_count"],
            "actual_water_liters": round(c["actual_sum"], 1) if c["has_actual"] else None,
            "estimated_requirement_liters": round(c["est_sum"], 1) if c["has_est"] else None,
            "seasonal_requirement_liters": round(c["seasonal_sum"], 0) if c["has_seasonal"] else None,
            "irrigation_frequency": c["irrigation_frequency"],
            "metered_cycles": c["metered_cycles"],
            "unmetered_cycles": c["unmetered_cycles"],
            "avg_soil_moisture_pct": (
                round(sum(c["moisture_samples"]) / len(c["moisture_samples"]), 1)
                if c["moisture_samples"]
                else None
            ),
        }
        for c in sorted(crop_agg.values(), key=lambda x: x["crop_type"])
    ]

    # Farm totals across filtered fields
    total_metered = sum(field_metered_cycles.values())
    total_unmetered = sum(field_unmetered_cycles.values())
    total_cycles = total_metered + total_unmetered

    farm_actual: Optional[float] = (
        round(sum(fc["actual_recorded_water_liters"] for fc in field_comparisons if fc["actual_recorded_water_liters"] is not None), 1)
        if total_metered > 0
        else None
    )
    est_list = [fc["estimated_requirement_liters"] for fc in field_comparisons if fc["estimated_requirement_liters"] is not None]
    farm_estimated: Optional[float] = round(sum(est_list), 1) if est_list else None
    ml_list = [fc["ml_predicted_volume_liters"] for fc in field_comparisons if fc["ml_predicted_volume_liters"] is not None]
    farm_ml: Optional[float] = round(sum(ml_list), 1) if ml_list else None
    rec_list = [fc["recommended_volume_liters"] for fc in field_comparisons if fc["recommended_volume_liters"] is not None]
    farm_rec: Optional[float] = round(sum(rec_list), 1) if rec_list else None

    farm_diff: Optional[float] = (
        round(farm_actual - farm_estimated, 1)
        if (farm_actual is not None and farm_estimated is not None)
        else None
    )
    farm_eff: Optional[float] = (
        round(max(0.0, 100.0 - (abs(farm_actual - farm_estimated) / farm_estimated) * 100.0), 1)
        if (farm_actual is not None and farm_actual > 0 and farm_estimated is not None and farm_estimated > 0)
        else None
    )

    availability_status = (
        "no_records" if total_cycles == 0 else
        "unmetered" if total_metered == 0 else
        "partial_metered" if total_unmetered > 0 else
        "metered"
    )
    completeness_pct: Optional[float] = (
        round((total_metered / total_cycles) * 100.0, 1) if total_cycles > 0 else None
    )

    # 3. Transparent Limitations & Multilingual Intelligent Recommendations
    limitations: List[Dict[str, str]] = []
    recommendations: List[Dict[str, str | Any]] = []

    if total_unmetered > 0:
        limitations.append({
            "en": f"{total_unmetered} of {total_cycles} irrigation cycle(s) have no metered water volume and are excluded from recorded consumption.",
            "hi": f"{total_cycles} में से {total_unmetered} सिंचाई चक्र बिना मीटर के दर्ज हैं और वास्तविक खपत योग से बाहर रखे गए हैं।",
            "kn": f"{total_cycles} ರಲ್ಲಿ {total_unmetered} ನೀರಾವರಿ ಚಕ್ರಗಳಿಗೆ ಮೀಟರ್ ನೀರಿನ ಪ್ರಮಾಣ ದಾಖಲಾಗಿಲ್ಲ ಮತ್ತು ಅವುಗಳನ್ನು ವಾಸ್ತವಿಕ ಬಳಕೆಯಿಂದ ಹೊರಗಿಡಲಾಗಿದೆ.",
        })
        recommendations.append({
            "key": "unmetered_fields",
            "severity": "warning",
            "field_id": None,
            "field_name": None,
            "limitation_note": f"{total_unmetered} unmetered cycles",
            "title_i18n": {
                "en": "Check Unmetered Irrigation Records",
                "hi": "बिना मीटर वाले सिंचाई रिकॉर्ड जांचें",
                "kn": "ಮೀಟರ್ ಇಲ್ಲದ ನೀರಾವರಿ ದಾಖಲೆಗಳನ್ನು ಪರಿಶೀಲಿಸಿ",
            },
            "description_i18n": {
                "en": f"{total_unmetered} irrigation cycle(s) lack metered volume data. Verify flow metering before comparing actual field consumption.",
                "hi": f"{total_unmetered} सिंचाई चक्रों में मीटर की गई पानी की मात्रा नहीं है। तुलना से पहले फ्लो मीटरिंग सत्यापित करें।",
                "kn": f"{total_unmetered} ನೀರಾವರಿ ಚಕ್ರಗಳಲ್ಲಿ ನೀರಿನ ಪ್ರಮಾಣ ಲಭ್ಯವಿಲ್ಲ. ಹೋಲಿಕೆ ಮಾಡುವ ಮೊದಲು ಫ್ಲೋ ಮೀಟರಿಂಗ್ ಪರಿಶೀಲಿಸಿ.",
            },
        })

    if stale_or_missing_cnt > 0:
        limitations.append({
            "en": f"{stale_or_missing_cnt} field(s) have stale (>6h) or missing sensor telemetry; agronomic estimates omit stale fields.",
            "hi": f"{stale_or_missing_cnt} खेतों में सेंसर डेटा पुराना (>6 घंटे) या अनुपलब्ध है; ऐसे खेतों के लिए अनुमान नहीं जोड़ा गया।",
            "kn": f"{stale_or_missing_cnt} ಜಮೀನುಗಳಲ್ಲಿ ಸೆನ್ಸರ್ ಡೇಟಾ ಹಳೆಯದಾಗಿದೆ (>6 ಗಂ) ಅಥವಾ ಲಭ್ಯವಿಲ್ಲ; ಅವುಗಳಿಗೆ ಅಂದಾಜು ಲೆಕ್ಕಿಸಲಾಗಿಲ್ಲ.",
        })
        recommendations.append({
            "key": "stale_or_missing_sensors",
            "severity": "warning",
            "field_id": None,
            "field_name": None,
            "limitation_note": f"{stale_or_missing_cnt} field(s) stale or missing telemetry",
            "title_i18n": {
                "en": "Refresh Stale or Offline Field Telemetry",
                "hi": "पुराने या ऑफ़लाइन सेंसर डेटा को अपडेट करें",
                "kn": "ಹಳೆಯ ಅಥವಾ ಆಫ್‌ಲೈನ್ ಸೆನ್ಸರ್ ಡೇಟಾ ನವೀಕರಿಸಿ",
            },
            "description_i18n": {
                "en": f"{stale_or_missing_cnt} field(s) currently lack fresh sensor readings (>6h threshold). Restore telemetry before acting on conservation metrics.",
                "hi": f"{stale_or_missing_cnt} खेतों में ताज़ा सेंसर रीडिंग नहीं है। जल बचत संकेतों पर कार्रवाई से पहले सेंसर जांचें।",
                "kn": f"{stale_or_missing_cnt} ಜಮೀನುಗಳಲ್ಲಿ ತಾಜಾ ಸೆನ್ಸರ್ ಡೇಟಾ ಇಲ್ಲ. ಕ್ರಮ ಕೈಗೊಳ್ಳುವ ಮೊದಲು ಸೆನ್ಸರ್ ಸಂಪರ್ಕ ಪರಿಶೀಲಿಸಿ.",
            },
        })

    for f_obj, act_v, est_v in high_consumption_fields[:3]:
        recommendations.append({
            "key": "high_consumption",
            "severity": "high",
            "field_id": f_obj.field_id,
            "field_name": f_obj.field_name,
            "limitation_note": None,
            "title_i18n": {
                "en": f"Investigate High Recorded Usage — {f_obj.field_name}",
                "hi": f"अधिक दर्ज पानी उपयोग की जांच करें — {f_obj.field_name}",
                "kn": f"ಹೆಚ್ಚಿನ ದಾಖಲಿತ ನೀರಿನ ಬಳಕೆ ಪರಿಶೀಲಿಸಿ — {f_obj.field_name}",
            },
            "description_i18n": {
                "en": f"Recorded metered usage ({act_v:,.0f} L) exceeded estimated agronomic demand ({est_v:,.0f} L) by >25%. Check valve runtime and drip emitter uniformity.",
                "hi": f"दर्ज पानी उपयोग ({act_v:,.0f} L) अनुमानित फसल मांग ({est_v:,.0f} L) से 25% अधिक है। वाल्व समय और ड्रिप लाइन रिसाव जांचें।",
                "kn": f"ದಾಖಲಾದ ನೀರಿನ ಬಳಕೆ ({act_v:,.0f} L) ಅಂದಾಜು ಅಗತ್ಯಕ್ಕಿಂತ ({est_v:,.0f} L) 25% ಹೆಚ್ಚಾಗಿದೆ. ವಾಲ್ವ್ ಅವಧಿ ಮತ್ತು ಹನಿ ನೀರಾವರಿ ಪರಿಶೀಲಿಸಿ.",
            },
        })

    for f_obj in rain_deferral_fields[:3]:
        recommendations.append({
            "key": "rain_deferral_opportunity",
            "severity": "info",
            "field_id": f_obj.field_id,
            "field_name": f_obj.field_name,
            "limitation_note": None,
            "title_i18n": {
                "en": f"Rainfall Postponement Opportunity — {f_obj.field_name}",
                "hi": f"वर्षा आधारित सिंचाई स्थगन अवसर — {f_obj.field_name}",
                "kn": f"ಮಳೆ ಆಧಾರಿತ ನೀರಾವರಿ ಮುಂದೂಡಿಕೆ ಅವಕಾಶ — {f_obj.field_name}",
            },
            "description_i18n": {
                "en": f"Reliable forecast predicts rain for {f_obj.field_name}. Defer upcoming cycles to avoid waterlogging and conserve supply.",
                "hi": f"{f_obj.field_name} में वर्षा का पूर्वानुमान है। जलभराव रोकने और पानी बचाने के लिए अगली सिंचाई स्थगित करें।",
                "kn": f"{f_obj.field_name} ನಲ್ಲಿ ಮಳೆ ಮುನ್ಸೂಚನೆ ಇದೆ. ನೀರು ನಿಲ್ಲುವುದನ್ನು ತಡೆಯಲು ಮತ್ತು ನೀರು ಉಳಿಸಲು ಸಿಂಚನೆ ಮುಂದೂಡಿ.",
            },
        })

    for f_obj, freq in repeated_schedule_fields[:3]:
        recommendations.append({
            "key": "repeated_irrigation",
            "severity": "info",
            "field_id": f_obj.field_id,
            "field_name": f_obj.field_name,
            "limitation_note": None,
            "title_i18n": {
                "en": f"Review Frequent Irrigation Field — {f_obj.field_name}",
                "hi": f"बार-बार सिंचाई वाले खेत की समीक्षा करें — {f_obj.field_name}",
                "kn": f"ಪದೇ ಪದೇ ನೀರಾವರಿ ಬೇಕಾದ ಜಮೀನು ಪರಿಶೀಲಿಸಿ — {f_obj.field_name}",
            },
            "description_i18n": {
                "en": f"{f_obj.field_name} triggered {freq} irrigation schedules in this period. Consider mulching or threshold tuning after sensor verification.",
                "hi": f"{f_obj.field_name} में इस अवधि में {freq} सिंचाई कार्यक्रम बने। सेंसर जांच के बाद मल्चिंग या सीमा समायोजन पर विचार करें।",
                "kn": f"{f_obj.field_name} ಈ ಅವಧಿಯಲ್ಲಿ {freq} ನೀರಾವರಿ ವೇಳಾಪಟ್ಟಿಗಳನ್ನು ಹೊಂದಿದೆ. ಸೆನ್ಸರ್ ಪರಿಶೀಲನೆಯ ನಂತರ ಮಲ್ಚಿಂಗ್ ಪರಿಗಣಿಸಿ.",
            },
        })

    methodology = {
        "actual_formula": "SUM(IrrigationHistory.water_volume_liters) + unlinked completed ValveCommandRecord.actual_water_liters (metered cycles only; unmetered excluded).",
        "estimated_formula": "Calculated via agronomic water-balance (soil deficit to optimal threshold + net ETc over field area divided by irrigation efficiency) when telemetry is fresh.",
        "difference_note": "Difference = Actual - Estimated (only when both exist). Potential savings opportunity is modeled/estimated, NOT verified physical savings.",
        "efficiency_formula": "Agronomic Alignment % = max(0, 100 - |Actual - Estimated| / Estimated * 100) computed only when both Actual > 0 and Estimated > 0.",
    }

    return {
        "period": period_key,
        "date_range": window_key,
        "generated_at": now_utc.isoformat(),
        "actual_recorded_water_liters": farm_actual,
        "estimated_requirement_liters": farm_estimated,
        "ml_predicted_volume_liters": farm_ml,
        "recommended_volume_liters": farm_rec,
        "actual_vs_estimated_diff_liters": farm_diff,
        "potential_savings_opportunity_liters": round(total_conserved_opportunity, 1) if any_opportunity else None,
        "is_verified_measured_savings": False,
        "efficiency_indicator_pct": farm_eff,
        "total_irrigation_cycles": total_cycles,
        "metered_cycles_count": total_metered,
        "unmetered_cycles_count": total_unmetered,
        "physical_iot_cycles_count": physical_cycles,
        "simulated_cycles_count": simulated_cycles,
        "water_completeness_pct": completeness_pct,
        "fresh_telemetry_fields_count": fresh_fields_cnt,
        "stale_or_missing_fields_count": stale_or_missing_cnt,
        "total_fields_count": len(target_fields),
        "availability_status": availability_status,
        "calculation_methodology": methodology,
        "limitations": limitations,
        "time_series": time_series,
        "field_comparisons": field_comparisons,
        "crop_breakdown": crop_breakdown,
        "recommendations": recommendations,
        "available_fields": available_fields,
        "available_crops": available_crops,
    }
