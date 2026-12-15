"""Stage 14 Persistent Irrigation Schedule Service.

Provides:
1. Per-field schedule optimization & PostgreSQL persistence with deduplication.
2. Farmer-scoped schedule retrieval (upcoming vs history) and field recommendations.
3. Authenticated lifecycle transitions: completed, postponed, cancelled (UTC timestamps).
4. Background worker integration for re-evaluation on fresh telemetry & alert deduplication.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import logging
from typing import Any, Dict, List, Optional
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.alert import Alert
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import IrrigationHistory, IrrigationScheduleRecord
from app.models.sensor import SensorReading
from app.models.weather import WeatherData
from app.ml.predict import predict_for_field
from app.ml.schedule_optimizer import optimize_irrigation_schedule, ACTION_DESCRIPTIONS_I18N

logger = logging.getLogger(__name__)

VALID_LIFECYCLE_UPDATES = {"completed", "postponed", "cancelled"}
ACTIVE_PLAN_STATUSES = {"scheduled", "postponed", "not_required", "insufficient_data", "stale_sensor"}


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _iso_or_none(dt: Optional[datetime]) -> Optional[str]:
    u = _ensure_utc(dt)
    return u.isoformat() if u else None


def _parse_iso_dt(val: Optional[str]) -> Optional[datetime]:
    if not val:
        return None
    try:
        dt = datetime.fromisoformat(str(val).replace("Z", "+00:00"))
        return _ensure_utc(dt)
    except ValueError:
        return None


def _verify_farmer_field(db: Session, farmer_id: str, field_id: str) -> Field:
    field = db.query(Field).filter(Field.field_id == field_id).first()
    if not field:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Field not found.")
    if field.farmer_id != farmer_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this field's irrigation schedule.",
        )
    return field


def _map_action_to_status(action: str) -> str:
    if action in ("SCHEDULED_TODAY", "VALVE_RUNNING"):
        return "scheduled"
    if action == "POSTPONED_RAIN_EXPECTED":
        return "postponed"
    if action == "INSUFFICIENT_DATA":
        return "insufficient_data"
    if action == "VERIFY_STALE_SENSOR":
        return "stale_sensor"
    return "not_required"


def _compute_fingerprint(plan: Dict[str, Any], scheduled_date: str) -> str:
    payload = "|".join([
        str(plan.get("field_id", "")),
        scheduled_date,
        str(plan.get("action", "")),
        str(plan.get("current_soil_moisture")),
        str(plan.get("recommended_volume_liters")),
        str(plan.get("weather_deferral", False)),
        str(plan.get("input_freshness", "")),
        str(plan.get("model_used", "")),
    ])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:40]


def serialize_schedule_record(rec: IrrigationScheduleRecord) -> Dict[str, Any]:
    """Serialize a persisted IrrigationScheduleRecord into the unified API schema."""
    exps: Dict[str, str] = {"en": rec.explanation}
    if rec.localized_explanations_json:
        try:
            parsed = json.loads(rec.localized_explanations_json)
            if isinstance(parsed, dict):
                exps = {str(k): str(v) for k, v in parsed.items()}
        except Exception:
            pass

    status_ind = (
        "insufficient_data" if rec.insufficient_data else
        "stale_sensor" if rec.is_stale_sensor else
        "rainfall_expected" if rec.weather_deferral else
        "irrigation_required" if rec.irrigation_required else
        "not_required"
    )

    return {
        "schedule_id": rec.id,
        "field_id": rec.field_id,
        "field_name": rec.field_name,
        "crop_type": rec.crop_type,
        "growth_stage": rec.growth_stage,
        "soil_type": rec.soil_type,
        "area_acres": rec.area_acres,
        "scheduled_date": rec.scheduled_date,
        "time_slot": rec.time_slot,
        "recommended_start_time": rec.recommended_start_time,
        "duration_minutes": rec.duration_minutes,
        "irrigation_method": rec.irrigation_method,
        "flow_rate_liters_per_min": rec.flow_rate_liters_per_min,
        "status": rec.status,
        "action": rec.action,
        "action_labels_i18n": ACTION_DESCRIPTIONS_I18N.get(rec.action, {"en": rec.action}),
        "status_indicator": status_ind,
        "urgency": rec.urgency,
        "irrigation_required": rec.irrigation_required,
        "current_soil_moisture": rec.current_soil_moisture,
        "threshold_min": rec.threshold_min,
        "threshold_max": rec.threshold_max,
        "is_stale_sensor": rec.is_stale_sensor,
        "is_simulated_sensor": rec.is_simulated_sensor,
        "insufficient_data": rec.insufficient_data,
        "weather_deferral": rec.weather_deferral,
        "weather_available": rec.weather_available,
        "weather_summary": rec.weather_summary,
        "expected_precipitation_mm": rec.expected_precipitation_mm,
        "rain_probability_pct": rec.rain_probability_pct,
        "etc_mm": rec.etc_mm,
        "actual_recorded_water_liters": rec.actual_recorded_water_liters,
        "estimated_requirement_liters": rec.estimated_requirement_liters,
        "ml_predicted_volume_liters": rec.ml_predicted_volume_liters,
        "recommended_volume_liters": rec.recommended_volume_liters,
        "water_conserved_liters": rec.water_conserved_liters,
        "decision_source": rec.decision_source,
        "model_name": rec.model_name,
        "model_version": rec.model_version,
        "prediction_timestamp": _iso_or_none(rec.prediction_timestamp),
        "input_freshness": rec.input_freshness,
        "ml_confidence_pct": rec.ml_confidence_pct,
        "fallback_reason": rec.fallback_reason,
        "explanation": rec.explanation,
        "explanations_i18n": exps,
        "duplicate_prevented": rec.duplicate_prevented,
        "overwatering_prevented": rec.overwatering_prevented,
        "valve_active": rec.valve_active,
        "source_reading_timestamp": _iso_or_none(rec.source_reading_timestamp),
        "completed_at": _iso_or_none(rec.completed_at),
        "postponed_until": _iso_or_none(rec.postponed_until),
        "cancelled_at": _iso_or_none(rec.cancelled_at),
        "status_reason": rec.status_reason,
        "created_at": _iso_or_none(rec.created_at),
        "updated_at": _iso_or_none(rec.updated_at),
    }


def _apply_plan_to_record(rec: IrrigationScheduleRecord, plan: Dict[str, Any], sched_date: str, now_utc: datetime) -> None:
    rec.field_name = str(plan.get("field_name") or rec.field_name)
    rec.crop_type = plan.get("crop_type")
    rec.growth_stage = plan.get("growth_stage")
    rec.area_acres = plan.get("area_acres")
    rec.scheduled_date = sched_date
    rec.time_slot = str(plan.get("time_slot") or "Pending")
    rec.recommended_start_time = str(plan.get("recommended_start_time") or "N/A")
    rec.duration_minutes = int(plan.get("duration_minutes") or 0)
    rec.irrigation_method = str(plan.get("irrigation_method") or "Precision Drip Irrigation")
    rec.flow_rate_liters_per_min = plan.get("flow_rate_liters_per_min")

    action = str(plan.get("action") or "MAINTAIN_CURRENT_SCHEDULE")
    rec.action = action
    rec.status = _map_action_to_status(action)
    rec.urgency = str(plan.get("urgency") or "LOW")
    rec.irrigation_required = bool(plan.get("irrigation_required", False))

    rec.current_soil_moisture = plan.get("current_soil_moisture")
    rec.threshold_min = plan.get("min_threshold_pct")
    rec.threshold_max = plan.get("max_threshold_pct")
    rec.is_stale_sensor = bool(plan.get("reading_is_stale", False))
    rec.is_simulated_sensor = plan.get("reading_is_simulated")
    rec.insufficient_data = bool(plan.get("insufficient_data", False))

    rec.weather_deferral = bool(plan.get("weather_deferral", False))
    rec.weather_available = bool(plan.get("has_weather_data", False))
    rec.weather_summary = str(plan.get("weather_consideration") or "")[:395]
    rec.expected_precipitation_mm = plan.get("expected_precipitation_mm")
    rec.rain_probability_pct = plan.get("rainfall_probability_pct")
    rec.etc_mm = plan.get("etc_mm")

    rec.actual_recorded_water_liters = plan.get("actual_recorded_water_7d_liters")
    rec.estimated_requirement_liters = plan.get("estimated_requirement_liters")
    rec.ml_predicted_volume_liters = plan.get("ml_predicted_volume_liters")
    rec.recommended_volume_liters = plan.get("recommended_volume_liters")
    rec.water_conserved_liters = float(plan.get("water_conserved_liters") or 0.0)

    rec.decision_source = str(plan.get("volume_source") or "agronomic_rule_fallback")
    rec.model_name = plan.get("model_used")
    rec.model_version = str(plan["model_version"]) if plan.get("model_version") is not None else None
    rec.prediction_timestamp = _parse_iso_dt(plan.get("prediction_timestamp")) or now_utc
    rec.input_freshness = str(plan.get("input_freshness") or "unavailable")
    rec.ml_confidence_pct = plan.get("confidence_pct")
    rec.fallback_reason = (str(plan["fallback_reason"])[:295] if plan.get("fallback_reason") else None)
    rec.explanation = str(plan.get("reasoning") or "")[:995]
    exps = plan.get("explanations_i18n") or {"en": rec.explanation}
    rec.localized_explanations_json = json.dumps(exps, ensure_ascii=False)[:2995]
    rec.duplicate_prevented = bool(plan.get("duplicate_prevented", False))
    rec.overwatering_prevented = bool(plan.get("overwatering_prevented", False))
    rec.valve_active = bool(plan.get("valve_active", False))
    rec.source_reading_timestamp = _parse_iso_dt(plan.get("reading_timestamp"))
    rec.recommendation_fingerprint = _compute_fingerprint(plan, sched_date)
    rec.updated_at = now_utc


def generate_and_persist_schedules(
    db: Session,
    farmer: Farmer,
    field_id: Optional[str] = None,
    target_date: Optional[datetime] = None,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Evaluate all eligible farmer fields and persist/update schedules without duplicates."""
    now_utc = _ensure_utc(target_date) or datetime.now(timezone.utc)
    today_str = now_utc.strftime("%Y-%m-%d")

    if field_id:
        fields = [_verify_farmer_field(db, farmer.farmer_id, field_id)]
    else:
        fields = (
            db.query(Field)
            .filter(Field.farmer_id == farmer.farmer_id)
            .order_by(Field.created_at.asc())
            .all()
        )

    if not fields:
        return {
            "scheduled_date": today_str,
            "generated_at": now_utc.isoformat(),
            "total_fields_evaluated": 0,
            "fields_requiring_water": 0,
            "total_water_volume_liters": 0.0,
            "water_conserved_via_weather_liters": 0.0,
            "schedules": [],
        }

    six_hours_ago = now_utc - timedelta(hours=6)
    recent_rows = (
        db.query(IrrigationHistory)
        .filter(
            IrrigationHistory.farmer_id == farmer.farmer_id,
            IrrigationHistory.started_at >= six_hours_ago,
            IrrigationHistory.status.in_(["Running", "Completed", "Starting"]),
        )
        .all()
    )
    active_valve_ids = {r.field_id for r in recent_rows if r.status in ("Running", "Starting")}
    recently_irrigated_ids = {r.field_id for r in recent_rows if r.status == "Completed"}

    field_predictions: List[Dict[str, Any]] = []
    field_map: Dict[str, Field] = {}
    for f in fields:
        field_map[f.field_id] = f
        res = predict_for_field(db=db, field_id=f.field_id, current_farmer=farmer, include_schedule=False)
        feats = res.get("input_features") or {}
        field_predictions.append({
            "field": f,
            "requires_irrigation": res.get("irrigation_required", res.get("prediction") == 1),
            "recommended_volume_liters": res.get("predicted_water_quantity_liters"),
            "ml_predicted_volume_liters": res.get("ml_predicted_volume_liters"),
            "actual_recorded_water_7d_liters": res.get("actual_recorded_water_7d_liters"),
            "irrigation_frequency_7d": feats.get("irrigation_frequency_7d", 0),
            "soil_moisture_pct": feats.get("actual_soil_moisture_pct"),
            "min_threshold_pct": feats.get("min_threshold_pct"),
            "max_threshold_pct": feats.get("max_threshold_pct"),
            "rain_prob_pct": feats.get("weather_rainfall_prob_pct") if feats.get("has_weather_data") else None,
            "expected_precipitation_mm": feats.get("expected_precipitation_mm") if feats.get("has_weather_data") else None,
            "temperature_c": feats.get("weather_temperature_c") if feats.get("has_weather_data") else None,
            "et0_mm": feats.get("reference_evapotranspiration_et0_mm"),
            "etc_mm": feats.get("crop_evapotranspiration_etc_mm"),
            "weather_consideration": res.get("weather_consideration"),
            "has_weather_data": feats.get("has_weather_data", False),
            "insufficient_data": res.get("insufficient_data", False),
            "insufficient_reasons": res.get("insufficient_reasons", []),
            "reading_is_stale": res.get("reading_is_stale", False),
            "reading_age_hours": res.get("reading_age_hours"),
            "reading_timestamp": res.get("reading_timestamp"),
            "reading_is_simulated": res.get("reading_is_simulated"),
            "input_freshness": res.get("input_freshness", "unavailable"),
            "crop_growth_stage": f.growth_stage,
            "model_used": res.get("model_used", "AgronomicRuleEngine"),
            "model_version": res.get("model_version"),
            "ml_available": res.get("ml_available", False),
            "confidence_pct": res.get("confidence_pct"),
            "fallback_reason": res.get("fallback_reason"),
            "prediction_timestamp": res.get("prediction_timestamp"),
        })

    opt = optimize_irrigation_schedule(
        field_predictions,
        target_date=now_utc,
        recently_irrigated_field_ids=recently_irrigated_ids,
        active_valve_field_ids=active_valve_ids,
    )

    persisted_records: List[IrrigationScheduleRecord] = []
    for plan in opt["plans"]:
        f_id = plan["field_id"]
        f_obj = field_map.get(f_id)
        plan_date = str(plan.get("recommended_date") or today_str)
        existing_rows = (
            db.query(IrrigationScheduleRecord)
            .filter(
                IrrigationScheduleRecord.farmer_id == farmer.farmer_id,
                IrrigationScheduleRecord.field_id == f_id,
                IrrigationScheduleRecord.scheduled_date.in_([today_str, plan_date]),
            )
            .order_by(IrrigationScheduleRecord.updated_at.desc())
            .all()
        )

        # Keep existing completed/cancelled row intact unless fresh telemetry newer than lifecycle action arrives
        terminal = next((r for r in existing_rows if r.status in ("completed", "cancelled")), None)
        active = next((r for r in existing_rows if r.status in ACTIVE_PLAN_STATUSES), None)
        plan_reading_dt = _parse_iso_dt(plan.get("reading_timestamp"))

        if active is not None:
            new_fp = _compute_fingerprint(plan, plan_date)
            if force_refresh or active.recommendation_fingerprint != new_fp:
                _apply_plan_to_record(active, plan, plan_date, now_utc)
            persisted_records.append(active)
            continue

        if terminal is not None and not force_refresh:
            action_dt = _ensure_utc(terminal.completed_at or terminal.cancelled_at or terminal.updated_at)
            has_newer_telemetry = bool(plan_reading_dt and action_dt and plan_reading_dt > action_dt)
            if not has_newer_telemetry:
                persisted_records.append(terminal)
                continue

        rec = IrrigationScheduleRecord(
            farmer_id=farmer.farmer_id,
            field_id=f_id,
            field_name=plan.get("field_name") or (f_obj.field_name if f_obj else "Field"),
            soil_type=(f_obj.soil_type if f_obj else None),
            scheduled_date=plan_date,
            time_slot=str(plan.get("time_slot") or "Pending"),
            recommended_start_time=str(plan.get("recommended_start_time") or "N/A"),
            explanation=str(plan.get("reasoning") or ""),
            created_at=now_utc,
            updated_at=now_utc,
        )
        _apply_plan_to_record(rec, plan, plan_date, now_utc)
        db.add(rec)
        persisted_records.append(rec)

    db.commit()
    for r in persisted_records:
        db.refresh(r)

    serialized = [serialize_schedule_record(r) for r in persisted_records]
    return {
        "scheduled_date": today_str,
        "generated_at": now_utc.isoformat(),
        "total_fields_evaluated": len(serialized),
        "fields_requiring_water": sum(1 for s in serialized if s["irrigation_required"]),
        "total_water_volume_liters": round(
            sum(float(s["recommended_volume_liters"] or 0.0) for s in serialized if s["irrigation_required"]),
            0,
        ),
        "water_conserved_via_weather_liters": round(
            sum(float(s["water_conserved_liters"] or 0.0) for s in serialized if s["weather_deferral"] or s["duplicate_prevented"]),
            0,
        ),
        "schedules": serialized,
    }


def get_farmer_schedules(
    db: Session,
    farmer: Farmer,
    field_id: Optional[str] = None,
    view: str = "upcoming",
    status_filter: Optional[str] = None,
    limit: int = 50,
) -> Dict[str, Any]:
    """List persisted irrigation schedules strictly scoped to the authenticated farmer."""
    if field_id:
        _verify_farmer_field(db, farmer.farmer_id, field_id)

    base_q = db.query(IrrigationScheduleRecord).filter(
        IrrigationScheduleRecord.farmer_id == farmer.farmer_id
    )
    if field_id:
        base_q = base_q.filter(IrrigationScheduleRecord.field_id == field_id)
    if status_filter and status_filter != "all":
        base_q = base_q.filter(IrrigationScheduleRecord.status == status_filter)

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    if view == "history":
        rows = (
            base_q.filter(
                (IrrigationScheduleRecord.status.in_(["completed", "cancelled", "postponed"]))
                | (IrrigationScheduleRecord.scheduled_date < today_str)
            )
            .order_by(IrrigationScheduleRecord.updated_at.desc(), IrrigationScheduleRecord.created_at.desc())
            .limit(limit)
            .all()
        )
    else:
        rows = (
            base_q.filter(IrrigationScheduleRecord.scheduled_date >= today_str)
            .order_by(IrrigationScheduleRecord.irrigation_required.desc(), IrrigationScheduleRecord.updated_at.desc())
            .limit(limit)
            .all()
        )
        if not rows and not status_filter:
            return generate_and_persist_schedules(db, farmer, field_id=field_id)

    serialized = [serialize_schedule_record(r) for r in rows]
    return {
        "scheduled_date": today_str,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_fields_evaluated": len(serialized),
        "fields_requiring_water": sum(1 for s in serialized if s["irrigation_required"]),
        "total_water_volume_liters": round(
            sum(float(s["recommended_volume_liters"] or 0.0) for s in serialized if s["irrigation_required"]),
            0,
        ),
        "water_conserved_via_weather_liters": round(
            sum(float(s["water_conserved_liters"] or 0.0) for s in serialized if s["weather_deferral"] or s["duplicate_prevented"]),
            0,
        ),
        "schedules": serialized,
    }


def update_schedule_status(
    db: Session,
    farmer_id: str,
    schedule_id: str,
    new_status: str,
    reason: Optional[str] = None,
    postponed_until: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Transition a farmer-owned schedule to completed, postponed, or cancelled."""
    rec = db.query(IrrigationScheduleRecord).filter(IrrigationScheduleRecord.id == schedule_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Irrigation schedule not found.")
    if rec.farmer_id != farmer_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify another farmer's irrigation schedule.",
        )

    norm_status = (new_status or "").strip().lower()
    if norm_status not in VALID_LIFECYCLE_UPDATES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid schedule status '{new_status}'. Allowed: completed, postponed, cancelled.",
        )

    now_utc = datetime.now(timezone.utc)
    rec.status = norm_status
    rec.status_reason = (reason or "").strip()[:295] or None
    rec.updated_at = now_utc

    if norm_status == "completed":
        rec.completed_at = now_utc
        rec.irrigation_required = False
    elif norm_status == "postponed":
        target_dt = _ensure_utc(postponed_until) or (now_utc + timedelta(hours=24))
        rec.postponed_until = target_dt
        rec.scheduled_date = target_dt.strftime("%Y-%m-%d")
        rec.time_slot = f"Postponed until {target_dt.strftime('%Y-%m-%d %H:%M UTC')}"
        rec.irrigation_required = False
    elif norm_status == "cancelled":
        rec.cancelled_at = now_utc
        rec.irrigation_required = False

    db.commit()
    db.refresh(rec)
    return serialize_schedule_record(rec)


def sync_field_schedule_in_monitor(
    db: Session,
    farmer_id: str,
    field_id: str,
    now: Optional[datetime] = None,
) -> List[Alert]:
    """Re-evaluate schedule during background monitoring when fresh telemetry or weather arrives.

    Returns any newly created urgent irrigation schedule alerts (respecting rain deferrals and dedup).
    """
    now_utc = _ensure_utc(now) or datetime.now(timezone.utc)
    farmer = db.query(Farmer).filter(Farmer.farmer_id == farmer_id).first()
    field = db.query(Field).filter(Field.field_id == field_id, Field.farmer_id == farmer_id).first()
    if not farmer or not field:
        return []

    latest_reading = (
        db.query(SensorReading)
        .filter(SensorReading.field_id == field_id)
        .order_by(SensorReading.reading_timestamp.desc())
        .first()
    )
    latest_weather = (
        db.query(WeatherData)
        .filter(WeatherData.field_id == field_id)
        .order_by(WeatherData.forecast_timestamp.desc())
        .first()
    )
    today_str = now_utc.strftime("%Y-%m-%d")
    latest_sched = (
        db.query(IrrigationScheduleRecord)
        .filter(
            IrrigationScheduleRecord.farmer_id == farmer_id,
            IrrigationScheduleRecord.field_id == field_id,
            IrrigationScheduleRecord.scheduled_date == today_str,
        )
        .order_by(IrrigationScheduleRecord.updated_at.desc())
        .first()
    )

    reading_ts = _ensure_utc(latest_reading.reading_timestamp) if latest_reading else None
    weather_ts = _ensure_utc(latest_weather.forecast_timestamp) if latest_weather else None
    sched_updated = _ensure_utc(latest_sched.updated_at) if latest_sched else None
    sched_reading_ts = _ensure_utc(latest_sched.source_reading_timestamp) if latest_sched else None

    needs_refresh = False
    if latest_sched is None:
        needs_refresh = True
    elif reading_ts and (sched_reading_ts is None or reading_ts > sched_reading_ts):
        needs_refresh = True
    elif weather_ts and sched_updated and weather_ts > sched_updated:
        needs_refresh = True

    if not needs_refresh:
        return []

    result = generate_and_persist_schedules(db, farmer, field_id=field_id, target_date=now_utc)
    schedules = result.get("schedules") or []
    if not schedules:
        return []

    sched = schedules[0]
    try:
        from app.services.telegram_service import dispatch_telegram_event
        action_val = sched.get("action")
        if action_val in ("SCHEDULED_TODAY", "POSTPONED_RAIN_EXPECTED"):
            lang = (getattr(farmer, "preferred_language", None) or "en").strip().lower()
            if lang not in ("en", "hi", "kn"):
                lang = "en"
            exps = sched.get("explanations_i18n") or {}
            exp_text = exps.get(lang) or sched.get("explanation") or ""
            cat_key = "rain_postponements" if action_val == "POSTPONED_RAIN_EXPECTED" else "upcoming_schedules"
            sched_title = (
                f"Rain Deferral: {field.field_name}"
                if action_val == "POSTPONED_RAIN_EXPECTED"
                else f"Irrigation Schedule: {field.field_name}"
            )
            dispatch_telegram_event(
                db=db,
                farmer=farmer,
                event_ref=f"schedule:{sched.get('schedule_id')}:{action_val}:{sched.get('scheduled_date')}",
                category_key=cat_key,
                title=sched_title,
                body_text=f"<b>[KrishiJal] {sched_title}</b>\n{exp_text}",
                field_id=field.field_id,
            )
    except Exception as exc:
        logger.warning("Schedule Telegram dispatch skipped for field %s: %s", field_id, exc)

    created_alerts: List[Alert] = []
    if (
        sched.get("action") == "SCHEDULED_TODAY"
        and sched.get("urgency") in ("CRITICAL", "HIGH")
        and not sched.get("weather_deferral")
        and not sched.get("insufficient_data")
        and not sched.get("is_stale_sensor")
    ):
        existing_alert = (
            db.query(Alert)
            .filter(
                Alert.farmer_id == farmer_id,
                Alert.field_id == field_id,
                Alert.alert_type == "urgent_irrigation_schedule",
                Alert.status.in_(["active", "acknowledged"]),
            )
            .first()
        )
        if existing_alert is None:
            sm_val = sched.get("current_soil_moisture")
            vol_val = sched.get("recommended_volume_liters")
            sev = "critical" if sched.get("urgency") == "CRITICAL" else "high"
            alert = Alert(
                id=f"alt-{uuid.uuid4().hex[:10]}",
                dedup_key=f"{farmer_id}:{field_id}:urgent_irrigation_schedule",
                farmer_id=farmer_id,
                field_id=field_id,
                field_name=field.field_name,
                alert_type="urgent_irrigation_schedule",
                category="irrigation_recommendation",
                severity=sev,
                source="ml",
                title=f"Urgent Irrigation Schedule: {field.field_name}"[:195],
                message=(
                    f"{field.field_name} ({field.crop_type}) has soil moisture {sm_val}%. "
                    f"Recommended: {vol_val:,.0f} L during {sched.get('time_slot')}."
                    if vol_val is not None
                    else f"{field.field_name} requires urgent irrigation check (moisture {sm_val}%)."
                ),
                recommended_action=(sched.get("explanation") or "Review and initiate scheduled irrigation.")[:295],
                status="active",
                current_moisture=sm_val,
                threshold_min=sched.get("threshold_min"),
                threshold_max=sched.get("threshold_max"),
                ml_model_name=sched.get("model_name"),
                ml_confidence_pct=sched.get("ml_confidence_pct"),
                created_at=now_utc,
                updated_at=now_utc,
            )
            db.add(alert)
            db.commit()
            db.refresh(alert)
            created_alerts.append(alert)

    return created_alerts
