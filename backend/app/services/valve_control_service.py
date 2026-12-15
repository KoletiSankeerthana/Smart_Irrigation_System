"""Stage 15 Safe IoT Valve Control & Execution Management Service.

Implements:
1. Pre-execution safety validation (farmer ownership, automation opt-in, device online,
   fresh telemetry, rain deferral protection, duplicate/conflict prevention, max duration/volume).
2. Persistent valve command lifecycle:
   PENDING -> SENT -> ACKNOWLEDGED -> RUNNING -> COMPLETED | FAILED | TIMEOUT | CANCELLED | EMERGENCY_STOPPED
3. Constant-time X-Device-Key authentication & replay protection for ESP32 / Wokwi & physical nodes.
4. Multilingual (EN/HI/KN) alerts & deduplicated Web Push / Resend notifications on lifecycle events.
"""
from datetime import datetime, timedelta, timezone
import json
import logging
from typing import Any, Dict, List, Optional, Tuple
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.alert import Alert
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import IrrigationHistory, IrrigationScheduleRecord, ValveCommandRecord
from app.models.sensor import Sensor, SensorReading
from app.models.weather import WeatherData
from app.services.sensor_service import STALE_READING_THRESHOLD_HOURS, classify_sensor_effective_status
from app.services.threshold_utils import resolve_field_thresholds
from app.utils.security import verify_device_key

logger = logging.getLogger(__name__)

ACTIVE_COMMAND_STATUSES = {"PENDING", "SENT", "ACKNOWLEDGED", "RUNNING"}
TERMINAL_COMMAND_STATUSES = {"COMPLETED", "FAILED", "TIMEOUT", "CANCELLED", "EMERGENCY_STOPPED"}
DISPATCHABLE_DEVICE_OFFLINE_SEC = 180  # Warn if device stops reporting >3 mins mid-execution

VALVE_EVENT_I18N: Dict[str, Dict[str, Dict[str, str]]] = {
    "completed": {
        "en": {
            "title": "Irrigation Completed: {field}",
            "msg": "Valve cycle on {field} ({source}) completed after {dur}s.",
            "action": "Monitor post-irrigation soil moisture readings.",
        },
        "hi": {
            "title": "सिंचाई पूर्ण: {field}",
            "msg": "{field} ({source}) पर सिंचाई चक्र {dur} सेकंड में पूरा हुआ।",
            "action": "सिंचाई के बाद मिट्टी की नमी की जांच करें।",
        },
        "kn": {
            "title": "ನೀರಾವರಿ ಪೂರ್ಣ: {field}",
            "msg": "{field} ({source}) ನಲ್ಲಿ ನೀರಾವರಿ ಚಕ್ರವು {dur} ಸೆಕೆಂಡುಗಳಲ್ಲಿ ಪೂರ್ಣಗೊಂಡಿತು.",
            "action": "ನೀರಾವರಿ ನಂತರ ಮಣ್ಣಿನ ತೇವಾಂಶವನ್ನು ಪರಿಶೀಲಿಸಿ.",
        },
    },
    "failed": {
        "en": {
            "title": "Valve Execution Failed: {field}",
            "msg": "Valve command {cmd} on {field} ({source}) failed: {reason}.",
            "action": "Inspect IoT relay, wiring, and device connectivity before retrying.",
        },
        "hi": {
            "title": "वाल्व संचालन विफल: {field}",
            "msg": "{field} ({source}) पर वाल्व कमांड {cmd} विफल रहा: {reason}।",
            "action": "पुनः प्रयास से पहले IoT रिले और कनेक्टिविटी की जांच करें।",
        },
        "kn": {
            "title": "ವಾಲ್ವ್ ಕಾರ್ಯಾಚರಣೆ ವಿಫಲ: {field}",
            "msg": "{field} ({source}) ನಲ್ಲಿ ವಾಲ್ವ್ ಕಮಾಂಡ್ {cmd} ವಿಫಲವಾಗಿದೆ: {reason}.",
            "action": "ಮರುಪ್ರಯತ್ನಿಸುವ ಮೊದಲು IoT ರಿಲೇ ಮತ್ತು ಸಂಪರ್ಕವನ್ನು ಪರಿಶೀಲಿಸಿ.",
        },
    },
    "timeout": {
        "en": {
            "title": "Valve Fail-Safe Timeout: {field}",
            "msg": "Command {cmd} on {field} timed out and reverted valve to fail-safe OFF.",
            "action": "Verify device online status and check physical/simulated valve state.",
        },
        "hi": {
            "title": "वाल्व टाइमआउट (सुरक्षा बंद): {field}",
            "msg": "{field} पर कमांड {cmd} का समय समाप्त हुआ और वाल्व सुरक्षित रूप से OFF कर दिया गया।",
            "action": "डिवाइस ऑनलाइन स्थिति और वाल्व कनेक्शन जांचें।",
        },
        "kn": {
            "title": "ವಾಲ್ವ್ ಟೈಮ್‌ಔಟ್ (ಸುರಕ್ಷಿತ OFF): {field}",
            "msg": "{field} ನಲ್ಲಿ ಕಮಾಂಡ್ {cmd} ಸಮಯ ಮೀರಿದ್ದು ವಾಲ್ವ್ ಸುರಕ್ಷಿತವಾಗಿ OFF ಆಗಿದೆ.",
            "action": "ಸಾಧನದ ಆನ್‌ಲೈನ್ ಸ್ಥಿತಿ ಮತ್ತು ವಾಲ್ವ್ ಸಂಪರ್ಕವನ್ನು ಪರಿಶೀಲಿಸಿ.",
        },
    },
    "emergency_stop": {
        "en": {
            "title": "Emergency Valve Stop: {field}",
            "msg": "Emergency stop triggered for {field}. Pending/running irrigation halted immediately.",
            "action": "Inspect field conditions before clearing irrigation lock.",
        },
        "hi": {
            "title": "आपातकालीन वाल्व रोक: {field}",
            "msg": "{field} के लिए आपातकालीन रोक लागू की गई। चल रही सिंचाई तुरंत बंद कर दी गई।",
            "action": "दोबारा सिंचाई शुरू करने से पहले खेत की स्थिति जांचें।",
        },
        "kn": {
            "title": "ತುರ್ತು ವಾಲ್ವ್ ನಿಲುಗಡೆ: {field}",
            "msg": "{field} ಗೆ ತುರ್ತು ನಿಲುಗಡೆ ಜಾರಿಗೊಳಿಸಲಾಗಿದೆ. ಚಾಲ್ತಿಯಲ್ಲಿದ್ದ ನೀರಾವರಿ ತಕ್ಷಣ ನಿಂತಿದೆ.",
            "action": "ಮತ್ತೆ ನೀರಾವರಿ ಪ್ರಾರಂಭಿಸುವ ಮೊದಲು ಜಮೀನಿನ ಸ್ಥಿತಿ ಪರಿಶೀಲಿಸಿ.",
        },
    },
    "device_offline": {
        "en": {
            "title": "IoT Valve Device Offline Mid-Cycle: {field}",
            "msg": "Device {dev} on {field} went offline while command {cmd} was active.",
            "action": "Check power/Wi-Fi and verify field valve shut off safely.",
        },
        "hi": {
            "title": "सिंचाई के दौरान डिवाइस ऑफ़लाइन: {field}",
            "msg": "{field} पर सक्रिय कमांड {cmd} के दौरान डिवाइस {dev} ऑफ़लाइन हो गया।",
            "action": "बिजली/वाई-फाई जांचें और सुनिश्चित करें कि वाल्व बंद है।",
        },
        "kn": {
            "title": "ನೀರಾವರಿ ವೇಳೆ ಸಾಧನ ಆಫ್‌ಲೈನ್: {field}",
            "msg": "{field} ನಲ್ಲಿ ಕಮಾಂಡ್ {cmd} ಸಕ್ರಿಯವಾಗಿದ್ದಾಗ ಸಾಧನ {dev} ಆಫ್‌ಲೈನ್ ಆಗಿದೆ.",
            "action": "ವಿದ್ಯುತ್/ವೈ-ಫೈ ಪರಿಶೀಲಿಸಿ ಮತ್ತು ವಾಲ್ವ್ ಸುರಕ್ಷಿತವಾಗಿ ಮುಚ್ಚಿದೆಯೇ ಖಚಿತಪಡಿಸಿ.",
        },
    },
}


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _iso_or_none(dt: Optional[datetime]) -> Optional[str]:
    u = _ensure_utc(dt)
    return u.isoformat() if u else None


def _execution_source_for_device(sensor: Optional[Sensor]) -> str:
    src = (getattr(sensor, "device_source", None) or "simulated").strip().lower()
    return "physical" if src == "physical" else "wokwi"


def _format_source_display(execution_source: str, lang: str = "en") -> str:
    if execution_source == "physical":
        return {"en": "Physical Device", "hi": "भौतिक डिवाइस", "kn": "ಭೌತಿಕ ಸಾಧನ"}.get(lang, "Physical Device")
    return {"en": "Wokwi Simulation", "hi": "Wokwi सिमुलेशन", "kn": "Wokwi ಸಿಮ್ಯುಲೇಶನ್"}.get(lang, "Wokwi Simulation")


def _select_field_valve_device(
    db: Session,
    field_id: str,
    explicit_device_id: Optional[str] = None,
) -> Optional[Sensor]:
    if explicit_device_id:
        return (
            db.query(Sensor)
            .filter(Sensor.sensor_id == explicit_device_id.strip(), Sensor.field_id == field_id)
            .first()
        )
    sensors = (
        db.query(Sensor)
        .filter(Sensor.field_id == field_id)
        .order_by(Sensor.last_heartbeat.desc(), Sensor.created_at.desc())
        .all()
    )
    if not sensors:
        return None
    for s in sensors:
        if (s.sensor_status or "").strip().lower() != "offline" and s.device_key_hash:
            return s
    return sensors[0]


def authenticate_iot_device(
    db: Session,
    device_id: Optional[str],
    x_device_key: Optional[str],
) -> Tuple[Sensor, Field, Farmer]:
    """Verify X-Device-Key with constant-time comparison and resolve owned field/farmer."""
    if not x_device_key or not x_device_key.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required: missing X-Device-Key header.",
        )
    if not device_id or not device_id.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing device_id parameter for IoT device request.",
        )

    clean_id = device_id.strip()
    sensor = db.query(Sensor).filter(Sensor.sensor_id == clean_id).first()
    if not sensor or not sensor.device_key_hash:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Unregistered or unauthorized IoT device '{clean_id}'.",
        )
    if not verify_device_key(x_device_key.strip(), sensor.device_key_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid X-Device-Key credential.",
        )
    if (sensor.sensor_status or "").strip().lower() == "offline":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Device '{clean_id}' is marked Offline/inactive and cannot execute commands.",
        )

    field = db.query(Field).filter(Field.field_id == sensor.field_id).first()
    if not field:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device field mapping not found.")
    farmer = db.query(Farmer).filter(Farmer.farmer_id == field.farmer_id).first()
    if not farmer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated farmer account not found.")
    return sensor, field, farmer


def _create_and_dispatch_valve_alert(
    db: Session,
    farmer: Farmer,
    field: Field,
    cmd: ValveCommandRecord,
    event_key: str,
    severity: str,
    extra_reason: str = "",
) -> None:
    """Persist deduplicated alert & dispatch notifications respecting farmer language preferences."""
    lang = (getattr(farmer, "preferred_language", None) or "en").strip().lower()
    if lang not in ("en", "hi", "kn"):
        lang = "en"
    tpl = VALVE_EVENT_I18N.get(event_key, VALVE_EVENT_I18N["completed"]).get(lang, VALVE_EVENT_I18N["completed"]["en"])
    src_label = _format_source_display(cmd.execution_source, lang)
    dur = cmd.actual_duration_seconds if cmd.actual_duration_seconds is not None else cmd.requested_duration_seconds
    title = tpl["title"].format(field=field.field_name)[:195]
    message = tpl["msg"].format(
        field=field.field_name,
        source=src_label,
        dur=dur,
        cmd=cmd.command_id,
        dev=cmd.device_id,
        reason=extra_reason or cmd.failure_reason or "error",
    )
    action = tpl["action"][:295]
    dedup_key = f"{farmer.farmer_id}:{field.field_id}:valve_{event_key}:{cmd.command_id}"

    existing = db.query(Alert).filter(Alert.dedup_key == dedup_key).first()
    if existing:
        return

    now_utc = datetime.now(timezone.utc)
    alert_status = "resolved" if event_key == "completed" else "active"
    alert = Alert(
        id=f"alt-{uuid.uuid4().hex[:10]}",
        dedup_key=dedup_key,
        farmer_id=farmer.farmer_id,
        field_id=field.field_id,
        field_name=field.field_name,
        sensor_id=cmd.device_id,
        alert_type=f"valve_{event_key}",
        category="irrigation_recommendation",
        severity=severity,
        source="rule",
        title=title,
        message=message,
        recommended_action=action,
        status=alert_status,
        resolved_at=now_utc if alert_status == "resolved" else None,
        created_at=now_utc,
        updated_at=now_utc,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)

    try:
        from app.services.webpush_service import dispatch_webpush_for_alerts
        dispatch_webpush_for_alerts(db, farmer, [alert])
    except Exception as exc:
        logger.warning("Valve alert Web Push skipped: %s", exc)
    try:
        from app.services.email_service import dispatch_email_for_alerts
        dispatch_email_for_alerts(db, farmer, [alert])
    except Exception as exc:
        logger.warning("Valve alert email skipped: %s", exc)
    try:
        from app.services.telegram_service import dispatch_telegram_for_alerts
        dispatch_telegram_for_alerts(db, farmer, [alert])
    except Exception as exc:
        logger.warning("Valve alert Telegram skipped: %s", exc)


def _get_latest_field_reading(db: Session, field_id: str) -> Optional[SensorReading]:
    return (
        db.query(SensorReading)
        .filter(SensorReading.field_id == field_id)
        .order_by(SensorReading.reading_timestamp.desc())
        .first()
    )


def evaluate_valve_safety_gates(
    db: Session,
    farmer: Farmer,
    field: Field,
    sensor: Optional[Sensor],
    command_type: str,
    trigger_mode: str,
    duration_minutes: int,
    target_volume_liters: Optional[float],
    confirmed: bool,
    schedule_id: Optional[str] = None,
    now: Optional[datetime] = None,
) -> Tuple[bool, Dict[str, Any], Optional[str]]:
    """Run all safety & automation validations before allowing a valve OPEN command."""
    now_utc = _ensure_utc(now) or datetime.now(timezone.utc)
    checks: Dict[str, Any] = {
        "ownership_verified": field.farmer_id == farmer.farmer_id,
        "automation_gate": True,
        "confirmation_gate": True,
        "device_present": sensor is not None,
        "device_online": False,
        "telemetry_fresh": False,
        "rain_deferral_clear": True,
        "no_conflicting_command": True,
        "limits_within_bounds": True,
    }

    if field.farmer_id != farmer.farmer_id:
        return False, checks, "Access denied: field does not belong to authenticated farmer."

    if command_type in ("CLOSE", "EMERGENCY_STOP"):
        return True, checks, None

    if trigger_mode == "automatic" and not bool(getattr(field, "automation_enabled", False)):
        checks["automation_gate"] = False
        return False, checks, "Automated irrigation is disabled for this field; enable automation explicitly first."

    if trigger_mode in ("manual", "scheduled_manual") and not confirmed:
        checks["confirmation_gate"] = False
        return False, checks, "Manual farmer confirmation is required before activating the irrigation valve."

    if sensor is None:
        return False, checks, f"No active IoT valve device is registered for '{field.field_name}'."

    latest_reading = _get_latest_field_reading(db, field.field_id)
    latest_ts = latest_reading.reading_timestamp if latest_reading else None
    activity_ts = latest_ts or sensor.last_heartbeat
    if latest_ts and sensor.last_heartbeat:
        activity_ts = max(_ensure_utc(latest_ts), _ensure_utc(sensor.last_heartbeat))
    eff_status, is_stale_activity = classify_sensor_effective_status(sensor.sensor_status, activity_ts, now=now_utc)
    checks["device_online"] = eff_status == "online" and not is_stale_activity
    if not checks["device_online"]:
        return False, checks, f"Device '{sensor.sensor_id}' is {eff_status}; online heartbeat/telemetry within 6h is required."

    _, is_reading_stale = classify_sensor_effective_status(sensor.sensor_status, latest_ts, now=now_utc)
    if latest_reading is None or is_reading_stale:
        checks["telemetry_fresh"] = False
        return False, checks, "Soil moisture telemetry is missing or stale (>6h); refresh live sensor reading before irrigating."
    checks["telemetry_fresh"] = True

    if trigger_mode in ("scheduled_manual", "automatic"):
        _, max_thr = resolve_field_thresholds(field.crop_type, field.moisture_threshold_min, field.moisture_threshold_max)
        if latest_reading.soil_moisture >= max_thr:
            checks["overwatering_clear"] = False
            return False, checks, f"Soil moisture ({latest_reading.soil_moisture:.1f}%) already meets/exceeds max threshold ({max_thr:.0f}%)."

    # Rain deferral check from linked schedule or latest fresh weather
    if schedule_id:
        sched = db.query(IrrigationScheduleRecord).filter(IrrigationScheduleRecord.id == schedule_id).first()
        if not sched or sched.farmer_id != farmer.farmer_id or sched.field_id != field.field_id:
            return False, checks, "Referenced irrigation schedule was not found for this field."
        if sched.status in ("cancelled", "completed"):
            return False, checks, f"Schedule is already '{sched.status}' and cannot execute."
        if sched.weather_deferral or sched.action == "POSTPONED_RAIN_EXPECTED" or sched.status == "postponed":
            checks["rain_deferral_clear"] = False
            return False, checks, "Rain deferral is active on this schedule; valve execution blocked."

    latest_weather = (
        db.query(WeatherData)
        .filter(WeatherData.field_id == field.field_id)
        .order_by(WeatherData.forecast_timestamp.desc())
        .first()
    )
    if latest_weather:
        w_ts = _ensure_utc(latest_weather.forecast_timestamp)
        if w_ts and (now_utc - w_ts) <= timedelta(hours=STALE_READING_THRESHOLD_HOURS):
            if float(latest_weather.rainfall_probability or 0.0) >= 55.0 or float(latest_weather.expected_precipitation_mm or 0.0) >= 5.0:
                checks["rain_deferral_clear"] = False
                return False, checks, "Rain forecast deferral active (>=55% rain chance or >=5mm precipitation); irrigation postponed."

    # Conflicting active command check
    conflict = (
        db.query(ValveCommandRecord)
        .filter(
            ValveCommandRecord.field_id == field.field_id,
            ValveCommandRecord.status.in_(list(ACTIVE_COMMAND_STATUSES)),
            ValveCommandRecord.command_type == "OPEN",
        )
        .first()
    )
    if conflict:
        checks["no_conflicting_command"] = False
        return False, checks, f"Conflicting active valve command '{conflict.command_id}' ({conflict.status}) is already in progress."

    # Max duration & max volume limits
    max_mins = max(5, min(180, int(getattr(field, "max_irrigation_duration_minutes", 60) or 60)))
    if duration_minutes > max_mins or duration_minutes <= 0:
        checks["limits_within_bounds"] = False
        return False, checks, f"Requested duration ({duration_minutes}m) exceeds field safety limit ({max_mins}m)."

    max_vol = getattr(field, "max_water_volume_liters", None)
    if max_vol is not None and target_volume_liters is not None and target_volume_liters > max_vol:
        checks["limits_within_bounds"] = False
        return False, checks, f"Requested volume ({target_volume_liters:,.0f}L) exceeds field safety cap ({max_vol:,.0f}L)."

    return True, checks, None


def serialize_valve_command(
    db: Session,
    cmd: ValveCommandRecord,
    field: Optional[Field] = None,
    device: Optional[Sensor] = None,
) -> Dict[str, Any]:
    f = field or db.query(Field).filter(Field.field_id == cmd.field_id).first()
    d = device or db.query(Sensor).filter(Sensor.sensor_id == cmd.device_id).first()
    checks: Dict[str, Any] = {}
    if cmd.safety_checks_json:
        try:
            checks = json.loads(cmd.safety_checks_json)
        except Exception:
            pass
    return {
        "command_id": cmd.command_id,
        "field_id": cmd.field_id,
        "field_name": f.field_name if f else cmd.field_id,
        "device_id": cmd.device_id,
        "device_name": (d.device_name or d.sensor_id) if d else cmd.device_id,
        "schedule_id": cmd.schedule_id,
        "command_type": cmd.command_type,
        "trigger_mode": cmd.trigger_mode,
        "execution_source": cmd.execution_source,
        "status": cmd.status,
        "requested_duration_seconds": cmd.requested_duration_seconds,
        "max_duration_seconds": cmd.max_duration_seconds,
        "target_volume_liters": cmd.target_volume_liters,
        "actual_duration_seconds": cmd.actual_duration_seconds,
        "actual_water_liters": cmd.actual_water_liters,
        "confirmed_by_farmer": cmd.confirmed_by_farmer,
        "safety_checks": checks,
        "reason": cmd.reason,
        "failure_reason": cmd.failure_reason,
        "acknowledged_valve_state": cmd.acknowledged_valve_state,
        "device_message": cmd.device_message,
        "created_at": _iso_or_none(cmd.created_at),
        "sent_at": _iso_or_none(cmd.sent_at),
        "acknowledged_at": _iso_or_none(cmd.acknowledged_at),
        "started_at": _iso_or_none(cmd.started_at),
        "expires_at": _iso_or_none(cmd.expires_at),
        "completed_at": _iso_or_none(cmd.completed_at),
        "updated_at": _iso_or_none(cmd.updated_at),
    }


def reconcile_expired_valve_commands(
    db: Session,
    farmer_id: Optional[str] = None,
    field_id: Optional[str] = None,
    now: Optional[datetime] = None,
) -> int:
    """Transition expired active valve commands to TIMEOUT and revert devices to fail-safe OFF."""
    now_utc = _ensure_utc(now) or datetime.now(timezone.utc)
    q = db.query(ValveCommandRecord).filter(
        ValveCommandRecord.status.in_(list(ACTIVE_COMMAND_STATUSES)),
        ValveCommandRecord.expires_at.isnot(None),
        ValveCommandRecord.expires_at < now_utc,
    )
    if farmer_id:
        q = q.filter(ValveCommandRecord.farmer_id == farmer_id)
    if field_id:
        q = q.filter(ValveCommandRecord.field_id == field_id)

    expired = q.all()
    if not expired:
        return 0

    for cmd in expired:
        cmd.status = "TIMEOUT"
        cmd.failure_reason = "Automatic fail-safe timeout reached before device reported completion."
        cmd.acknowledged_valve_state = "OFF"
        cmd.completed_at = now_utc
        cmd.updated_at = now_utc

        sensor = db.query(Sensor).filter(Sensor.sensor_id == cmd.device_id).first()
        if sensor:
            sensor.valve_state = "OFF"
            sensor.last_valve_state_at = now_utc
            sensor.updated_at = now_utc

        if cmd.irrigation_history_id:
            hist = db.query(IrrigationHistory).filter(IrrigationHistory.id == cmd.irrigation_history_id).first()
            if hist and hist.status in ("Starting", "Running"):
                hist.status = "Failed"
                hist.completed_at = now_utc
                hist.notes = ((hist.notes or "") + " [Fail-safe timeout -> OFF]")[:500]

    db.commit()

    for cmd in expired:
        farmer = db.query(Farmer).filter(Farmer.farmer_id == cmd.farmer_id).first()
        field = db.query(Field).filter(Field.field_id == cmd.field_id).first()
        if farmer and field:
            _create_and_dispatch_valve_alert(db, farmer, field, cmd, "timeout", "high")

    return len(expired)


def issue_valve_command(
    db: Session,
    farmer: Farmer,
    field_id: str,
    command_type: str,
    duration_minutes: int = 20,
    target_volume_liters: Optional[float] = None,
    confirmed: bool = False,
    trigger_mode: str = "manual",
    device_id: Optional[str] = None,
    schedule_id: Optional[str] = None,
    idempotency_key: Optional[str] = None,
    reason: Optional[str] = None,
) -> Dict[str, Any]:
    """Create a validated, persistent IoT valve command after enforcing all safety rules."""
    field = db.query(Field).filter(Field.field_id == field_id).first()
    if not field:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Field not found.")
    if field.farmer_id != farmer.farmer_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: You do not own this field.")

    reconcile_expired_valve_commands(db, farmer_id=farmer.farmer_id, field_id=field.field_id)

    clean_key = (idempotency_key or "").strip() or None
    if clean_key:
        existing_idem = (
            db.query(ValveCommandRecord)
            .filter(
                ValveCommandRecord.farmer_id == farmer.farmer_id,
                ValveCommandRecord.idempotency_key == clean_key,
            )
            .first()
        )
        if existing_idem:
            return serialize_valve_command(db, existing_idem, field=field)

    sensor = _select_field_valve_device(db, field.field_id, explicit_device_id=device_id)
    now_utc = datetime.now(timezone.utc)
    clean_cmd_type = command_type.strip().upper()

    if clean_cmd_type == "EMERGENCY_STOP":
        return emergency_stop_valves(db, farmer, field_id=field.field_id, reason=reason or "Farmer triggered emergency stop.")

    if clean_cmd_type == "CLOSE":
        if sensor is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No IoT valve device registered on this field.")
        active_opens = (
            db.query(ValveCommandRecord)
            .filter(
                ValveCommandRecord.field_id == field.field_id,
                ValveCommandRecord.status.in_(list(ACTIVE_COMMAND_STATUSES)),
                ValveCommandRecord.command_type == "OPEN",
            )
            .all()
        )
        for oc in active_opens:
            oc.status = "CANCELLED"
            oc.completed_at = now_utc
            oc.updated_at = now_utc
        close_cmd = ValveCommandRecord(
            farmer_id=farmer.farmer_id,
            field_id=field.field_id,
            device_id=sensor.sensor_id,
            schedule_id=schedule_id,
            command_type="CLOSE",
            trigger_mode=trigger_mode,
            execution_source=_execution_source_for_device(sensor),
            status="PENDING",
            requested_duration_seconds=0,
            max_duration_seconds=60,
            confirmed_by_farmer=True,
            safety_checks_json=json.dumps({"close_override": True}),
            reason=(reason or "Manual close requested by farmer")[:395],
            expires_at=now_utc + timedelta(minutes=2),
            created_at=now_utc,
            updated_at=now_utc,
        )
        db.add(close_cmd)
        db.commit()
        db.refresh(close_cmd)
        return serialize_valve_command(db, close_cmd, field=field, device=sensor)

    ok, checks, fail_reason = evaluate_valve_safety_gates(
        db=db,
        farmer=farmer,
        field=field,
        sensor=sensor,
        command_type=clean_cmd_type,
        trigger_mode=trigger_mode,
        duration_minutes=duration_minutes,
        target_volume_liters=target_volume_liters,
        confirmed=confirmed,
        schedule_id=schedule_id,
        now=now_utc,
    )
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=fail_reason)

    assert sensor is not None
    req_secs = int(duration_minutes) * 60
    max_secs = max(300, min(10800, int(getattr(field, "max_irrigation_duration_minutes", 60) or 60) * 60))
    # Expiry includes poll grace window + requested duration
    expires_at = now_utc + timedelta(seconds=req_secs + 120)

    cmd = ValveCommandRecord(
        idempotency_key=clean_key,
        farmer_id=farmer.farmer_id,
        field_id=field.field_id,
        device_id=sensor.sensor_id,
        schedule_id=schedule_id,
        command_type="OPEN",
        trigger_mode=trigger_mode,
        execution_source=_execution_source_for_device(sensor),
        status="PENDING",
        requested_duration_seconds=req_secs,
        max_duration_seconds=max_secs,
        target_volume_liters=target_volume_liters,
        confirmed_by_farmer=confirmed,
        safety_checks_json=json.dumps(checks),
        reason=(reason or f"{trigger_mode} OPEN ({duration_minutes}m)")[:395],
        expires_at=expires_at,
        created_at=now_utc,
        updated_at=now_utc,
    )
    db.add(cmd)
    db.commit()
    db.refresh(cmd)
    return serialize_valve_command(db, cmd, field=field, device=sensor)


def emergency_stop_valves(
    db: Session,
    farmer: Farmer,
    field_id: Optional[str] = None,
    reason: Optional[str] = None,
) -> Dict[str, Any]:
    """Immediately override and halt all active/pending valve commands for one field or all farmer fields."""
    now_utc = datetime.now(timezone.utc)
    fields_q = db.query(Field).filter(Field.farmer_id == farmer.farmer_id)
    if field_id:
        f_check = db.query(Field).filter(Field.field_id == field_id).first()
        if not f_check:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Field not found.")
        if f_check.farmer_id != farmer.farmer_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: You do not own this field.")
        fields_q = fields_q.filter(Field.field_id == field_id)

    target_fields = fields_q.all()
    field_ids = [f.field_id for f in target_fields]

    active_cmds = (
        db.query(ValveCommandRecord)
        .filter(
            ValveCommandRecord.farmer_id == farmer.farmer_id,
            ValveCommandRecord.field_id.in_(field_ids) if field_ids else False,
            ValveCommandRecord.status.in_(list(ACTIVE_COMMAND_STATUSES)),
        )
        .all()
    )

    for ac in active_cmds:
        ac.status = "EMERGENCY_STOPPED"
        ac.failure_reason = (reason or "Emergency stop triggered by farmer")[:395]
        ac.acknowledged_valve_state = "OFF"
        ac.completed_at = now_utc
        ac.updated_at = now_utc
        if ac.irrigation_history_id:
            hist = db.query(IrrigationHistory).filter(IrrigationHistory.id == ac.irrigation_history_id).first()
            if hist and hist.status in ("Starting", "Running"):
                hist.status = "Stopped"
                hist.completed_at = now_utc
                hist.notes = ((hist.notes or "") + " [Emergency Stopped]")[:500]

    # Stop any running IrrigationHistory rows even without a queued command
    running_hist = (
        db.query(IrrigationHistory)
        .filter(
            IrrigationHistory.farmer_id == farmer.farmer_id,
            IrrigationHistory.field_id.in_(field_ids) if field_ids else False,
            IrrigationHistory.status.in_(["Starting", "Running"]),
        )
        .all()
    )
    for rh in running_hist:
        rh.status = "Stopped"
        rh.completed_at = now_utc
        rh.notes = ((rh.notes or "") + " [Emergency Stopped]")[:500]

    created_stop_cmd: Optional[ValveCommandRecord] = None
    first_field = target_fields[0] if target_fields else None
    for f in target_fields:
        sensor = _select_field_valve_device(db, f.field_id)
        if sensor is None:
            continue
        sensor.valve_state = "OFF"
        sensor.last_valve_state_at = now_utc
        sensor.updated_at = now_utc
        stop_cmd = ValveCommandRecord(
            farmer_id=farmer.farmer_id,
            field_id=f.field_id,
            device_id=sensor.sensor_id,
            command_type="EMERGENCY_STOP",
            trigger_mode="emergency",
            execution_source=_execution_source_for_device(sensor),
            status="EMERGENCY_STOPPED" if not any(ac.device_id == sensor.sensor_id for ac in active_cmds) else "PENDING",
            requested_duration_seconds=0,
            max_duration_seconds=60,
            confirmed_by_farmer=True,
            safety_checks_json=json.dumps({"emergency_override": True}),
            reason=(reason or "Emergency stop triggered by farmer")[:395],
            acknowledged_valve_state="OFF",
            expires_at=now_utc + timedelta(minutes=2),
            completed_at=now_utc if not active_cmds else None,
            created_at=now_utc,
            updated_at=now_utc,
        )
        db.add(stop_cmd)
        if created_stop_cmd is None:
            created_stop_cmd = stop_cmd

    db.commit()
    if created_stop_cmd is not None:
        db.refresh(created_stop_cmd)
        if first_field:
            _create_and_dispatch_valve_alert(db, farmer, first_field, created_stop_cmd, "emergency_stop", "critical")
        return serialize_valve_command(db, created_stop_cmd, field=first_field)

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="No registered IoT valve device found to issue emergency stop.",
    )


def poll_pending_device_command(
    db: Session,
    device_id: str,
    x_device_key: Optional[str],
) -> Dict[str, Any]:
    """Authenticated ESP32/Wokwi polling endpoint: returns oldest pending command (EMERGENCY_STOP prioritized)."""
    sensor, field, farmer = authenticate_iot_device(db, device_id, x_device_key)
    now_utc = datetime.now(timezone.utc)
    sensor.last_heartbeat = now_utc
    sensor.updated_at = now_utc
    reconcile_expired_valve_commands(db, farmer_id=farmer.farmer_id, field_id=field.field_id, now=now_utc)

    pending = (
        db.query(ValveCommandRecord)
        .filter(
            ValveCommandRecord.device_id == sensor.sensor_id,
            ValveCommandRecord.field_id == field.field_id,
            ValveCommandRecord.status == "PENDING",
        )
        .order_by(ValveCommandRecord.created_at.asc())
        .all()
    )

    if not pending:
        db.commit()
        return {"has_command": False, "device_id": sensor.sensor_id, "field_id": field.field_id, "command": None}

    chosen = next((c for c in pending if c.command_type in ("EMERGENCY_STOP", "CLOSE")), pending[0])
    chosen.status = "SENT"
    chosen.sent_at = now_utc
    chosen.updated_at = now_utc
    db.commit()
    db.refresh(chosen)

    return {
        "has_command": True,
        "device_id": sensor.sensor_id,
        "field_id": field.field_id,
        "command": {
            "command_id": chosen.command_id,
            "command_type": chosen.command_type,
            "duration_seconds": chosen.requested_duration_seconds,
            "max_duration_seconds": chosen.max_duration_seconds,
            "target_volume_liters": chosen.target_volume_liters,
            "execution_source": chosen.execution_source,
            "issued_at": _iso_or_none(chosen.created_at),
            "expires_at": _iso_or_none(chosen.expires_at),
        },
    }


def acknowledge_device_command(
    db: Session,
    command_id: str,
    x_device_key: Optional[str],
    device_id: Optional[str],
    accepted: bool = True,
    valve_state: Optional[str] = None,
    message: Optional[str] = None,
) -> Dict[str, Any]:
    """Device acknowledges receipt of a SENT/PENDING command. Blocks replay once acknowledged/terminal."""
    cmd = db.query(ValveCommandRecord).filter(ValveCommandRecord.command_id == command_id).first()
    if not cmd:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Valve command not found.")

    sensor, field, farmer = authenticate_iot_device(db, device_id or cmd.device_id, x_device_key)
    if sensor.sensor_id != cmd.device_id or field.field_id != cmd.field_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Command does not belong to this device/field.")

    if cmd.status in TERMINAL_COMMAND_STATUSES or cmd.status in ("ACKNOWLEDGED", "RUNNING"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Replay blocked: command '{cmd.command_id}' is already in state '{cmd.status}'.",
        )

    now_utc = datetime.now(timezone.utc)
    sensor.last_heartbeat = now_utc
    sensor.updated_at = now_utc
    cmd.acknowledged_at = now_utc
    cmd.updated_at = now_utc
    if message:
        cmd.device_message = message[:295]

    if not accepted:
        cmd.status = "FAILED"
        cmd.failure_reason = (message or "Device rejected valve command")[:395]
        cmd.acknowledged_valve_state = valve_state or "OFF"
        cmd.completed_at = now_utc
        sensor.valve_state = "OFF"
        sensor.last_valve_state_at = now_utc
        db.commit()
        db.refresh(cmd)
        _create_and_dispatch_valve_alert(db, farmer, field, cmd, "failed", "high")
        return serialize_valve_command(db, cmd, field=field, device=sensor)

    if cmd.command_type in ("CLOSE", "EMERGENCY_STOP"):
        cmd.status = "EMERGENCY_STOPPED" if cmd.command_type == "EMERGENCY_STOP" else "COMPLETED"
        cmd.acknowledged_valve_state = "OFF"
        cmd.completed_at = now_utc
        sensor.valve_state = "OFF"
        sensor.last_valve_state_at = now_utc
    else:
        cmd.status = "ACKNOWLEDGED"
        cmd.acknowledged_valve_state = (valve_state or "ON").upper()

    db.commit()
    db.refresh(cmd)
    return serialize_valve_command(db, cmd, field=field, device=sensor)


def report_device_valve_execution(
    db: Session,
    x_device_key: Optional[str],
    device_id: Optional[str],
    command_id: Optional[str],
    event: str,
    valve_state: str,
    actual_duration_seconds: Optional[int] = None,
    actual_water_liters: Optional[float] = None,
    message: Optional[str] = None,
) -> Dict[str, Any]:
    """Authenticated device endpoint reporting execution start, completion, failure, timeout, or state."""
    cmd = None
    if command_id:
        cmd = db.query(ValveCommandRecord).filter(ValveCommandRecord.command_id == command_id).first()
        if not cmd:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Valve command not found.")

    sensor, field, farmer = authenticate_iot_device(db, device_id or (cmd.device_id if cmd else None), x_device_key)
    now_utc = datetime.now(timezone.utc)
    sensor.last_heartbeat = now_utc
    sensor.valve_state = valve_state
    sensor.last_valve_state_at = now_utc
    sensor.updated_at = now_utc

    if event == "STATE_SYNC" or cmd is None:
        db.commit()
        return {
            "status": "ok",
            "device_id": sensor.sensor_id,
            "field_id": field.field_id,
            "valve_state": sensor.valve_state,
            "execution_source": _execution_source_for_device(sensor),
        }

    if sensor.sensor_id != cmd.device_id or field.field_id != cmd.field_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Command does not belong to this device.")

    if cmd.status in TERMINAL_COMMAND_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Replay blocked: command '{cmd.command_id}' is already terminal ('{cmd.status}').",
        )

    if message:
        cmd.device_message = message[:295]
    cmd.acknowledged_valve_state = valve_state
    cmd.updated_at = now_utc
    latest_reading = _get_latest_field_reading(db, field.field_id)

    if event == "RUNNING":
        cmd.status = "RUNNING"
        cmd.started_at = cmd.started_at or now_utc
        if cmd.irrigation_history_id is None:
            is_phys = cmd.execution_source == "physical"
            hist = IrrigationHistory(
                field_id=field.field_id,
                farmer_id=farmer.farmer_id,
                field_name=field.field_name,
                crop_name=field.crop_type,
                valve_zone=f"{sensor.sensor_id} Relay",
                action="start",
                mode="physical_iot" if is_phys else "simulation",
                hardware_controller_id=sensor.sensor_id,
                hardware_connected=is_phys,
                status="Running",
                duration_minutes=max(1, int(round((cmd.requested_duration_seconds or 60) / 60.0))),
                water_volume_liters=actual_water_liters,
                soil_moisture_before=latest_reading.soil_moisture if latest_reading else None,
                trigger_type=f"Stage 15 ({cmd.trigger_mode})",
                notes=(message or f"Command {cmd.command_id} running on {cmd.execution_source}")[:490],
                started_at=now_utc,
            )
            db.add(hist)
            db.flush()
            cmd.irrigation_history_id = hist.id
        db.commit()
        db.refresh(cmd)
        try:
            from app.services.telegram_service import dispatch_telegram_event
            lang = (getattr(farmer, "preferred_language", None) or "en").strip().lower()
            src_lbl = _format_source_display(cmd.execution_source, lang)
            started_title = {
                "en": f"Irrigation Started: {field.field_name}",
                "hi": f"सिंचाई प्रारंभ: {field.field_name}",
                "kn": f"ನೀರಾವರಿ ಪ್ರಾರಂಭ: {field.field_name}",
            }.get(lang, f"Irrigation Started: {field.field_name}")
            started_body = f"<b>[KrishiJal] {started_title}</b>\n• Device: {sensor.sensor_id} ({src_lbl})\n• Duration: {round((cmd.requested_duration_seconds or 0)/60)} min"
            dispatch_telegram_event(
                db=db,
                farmer=farmer,
                event_ref=f"valve_started:{cmd.command_id}",
                category_key="valve_execution",
                title=started_title,
                body_text=started_body,
                field_id=field.field_id,
            )
        except Exception as exc:
            logger.warning("Valve start Telegram notification skipped: %s", exc)
        return serialize_valve_command(db, cmd, field=field, device=sensor)

    # Terminal transition: COMPLETED, FAILED, TIMEOUT, EMERGENCY_STOPPED
    cmd.status = event
    cmd.completed_at = now_utc
    if actual_duration_seconds is not None:
        cmd.actual_duration_seconds = actual_duration_seconds
    elif cmd.started_at:
        cmd.actual_duration_seconds = max(0, int((now_utc - _ensure_utc(cmd.started_at)).total_seconds()))
    if actual_water_liters is not None:
        cmd.actual_water_liters = actual_water_liters

    if event in ("FAILED", "TIMEOUT"):
        cmd.failure_reason = (message or f"Device reported {event}")[:395]
        sensor.valve_state = "OFF" if valve_state != "ERROR" else "ERROR"

    if cmd.irrigation_history_id:
        hist = db.query(IrrigationHistory).filter(IrrigationHistory.id == cmd.irrigation_history_id).first()
        if hist:
            hist.status = "Completed" if event == "COMPLETED" else ("Stopped" if event == "EMERGENCY_STOPPED" else "Failed")
            hist.completed_at = now_utc
            if actual_duration_seconds is not None:
                hist.duration_minutes = max(1, int(round(actual_duration_seconds / 60.0)))
            if actual_water_liters is not None:
                hist.water_volume_liters = actual_water_liters
            hist.soil_moisture_after = latest_reading.soil_moisture if latest_reading else None
    elif event == "COMPLETED":
        is_phys = cmd.execution_source == "physical"
        hist = IrrigationHistory(
            field_id=field.field_id,
            farmer_id=farmer.farmer_id,
            field_name=field.field_name,
            crop_name=field.crop_type,
            valve_zone=f"{sensor.sensor_id} Relay",
            action="start",
            mode="physical_iot" if is_phys else "simulation",
            hardware_controller_id=sensor.sensor_id,
            hardware_connected=is_phys,
            status="Completed",
            duration_minutes=max(1, int(round((cmd.actual_duration_seconds or cmd.requested_duration_seconds or 60) / 60.0))),
            water_volume_liters=actual_water_liters,
            soil_moisture_before=latest_reading.soil_moisture if latest_reading else None,
            trigger_type=f"Stage 15 ({cmd.trigger_mode})",
            notes=(message or f"Command {cmd.command_id} completed")[:490],
            started_at=cmd.started_at or now_utc,
            completed_at=now_utc,
        )
        db.add(hist)
        db.flush()
        cmd.irrigation_history_id = hist.id

    if event == "COMPLETED" and cmd.schedule_id:
        sched = db.query(IrrigationScheduleRecord).filter(IrrigationScheduleRecord.id == cmd.schedule_id).first()
        if sched and sched.farmer_id == farmer.farmer_id:
            sched.status = "completed"
            sched.completed_at = now_utc
            sched.irrigation_required = False
            sched.updated_at = now_utc

    db.commit()
    db.refresh(cmd)

    if event == "COMPLETED":
        _create_and_dispatch_valve_alert(db, farmer, field, cmd, "completed", "low")
    elif event == "FAILED":
        _create_and_dispatch_valve_alert(db, farmer, field, cmd, "failed", "high", message or "")
    elif event == "TIMEOUT":
        _create_and_dispatch_valve_alert(db, farmer, field, cmd, "timeout", "high", message or "")
    elif event == "EMERGENCY_STOPPED":
        _create_and_dispatch_valve_alert(db, farmer, field, cmd, "emergency_stop", "critical", message or "")

    return serialize_valve_command(db, cmd, field=field, device=sensor)


def check_mid_execution_offline_devices(db: Session, now: Optional[datetime] = None) -> int:
    """Detect devices that stop heartbeating while a RUNNING command is active."""
    now_utc = _ensure_utc(now) or datetime.now(timezone.utc)
    running_cmds = db.query(ValveCommandRecord).filter(ValveCommandRecord.status == "RUNNING").all()
    flagged = 0
    for cmd in running_cmds:
        sensor = db.query(Sensor).filter(Sensor.sensor_id == cmd.device_id).first()
        if not sensor:
            continue
        hb = _ensure_utc(sensor.last_heartbeat)
        offline_marked = (sensor.sensor_status or "").strip().lower() == "offline"
        stale_hb = hb is not None and (now_utc - hb).total_seconds() > DISPATCHABLE_DEVICE_OFFLINE_SEC and cmd.started_at and (now_utc - _ensure_utc(cmd.started_at)).total_seconds() > DISPATCHABLE_DEVICE_OFFLINE_SEC
        if offline_marked or stale_hb:
            farmer = db.query(Farmer).filter(Farmer.farmer_id == cmd.farmer_id).first()
            field = db.query(Field).filter(Field.field_id == cmd.field_id).first()
            if farmer and field:
                _create_and_dispatch_valve_alert(db, farmer, field, cmd, "device_offline", "critical")
                flagged += 1
    return flagged


def update_field_automation_config(
    db: Session,
    farmer: Farmer,
    field_id: str,
    automation_enabled: bool,
    max_irrigation_duration_minutes: int,
    max_water_volume_liters: Optional[float],
) -> Field:
    field = db.query(Field).filter(Field.field_id == field_id).first()
    if not field:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Field not found.")
    if field.farmer_id != farmer.farmer_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: You do not own this field.")
    field.automation_enabled = bool(automation_enabled)
    field.max_irrigation_duration_minutes = int(max_irrigation_duration_minutes)
    field.max_water_volume_liters = max_water_volume_liters
    db.commit()
    db.refresh(field)
    return field


def get_valve_control_overview(
    db: Session,
    farmer: Farmer,
    field_id: Optional[str] = None,
    limit: int = 30,
) -> Dict[str, Any]:
    """Return farmer-scoped field valve states, active commands, command stats, and history."""
    reconcile_expired_valve_commands(db, farmer_id=farmer.farmer_id, field_id=field_id)

    fields_q = db.query(Field).filter(Field.farmer_id == farmer.farmer_id)
    if field_id:
        f_check = db.query(Field).filter(Field.field_id == field_id).first()
        if not f_check:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Field not found.")
        if f_check.farmer_id != farmer.farmer_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: You do not own this field.")
        fields_q = fields_q.filter(Field.field_id == field_id)

    fields = fields_q.order_by(Field.created_at.asc()).all()
    all_cmds_q = db.query(ValveCommandRecord).filter(ValveCommandRecord.farmer_id == farmer.farmer_id)
    if field_id:
        all_cmds_q = all_cmds_q.filter(ValveCommandRecord.field_id == field_id)
    all_cmds = all_cmds_q.order_by(ValveCommandRecord.created_at.desc()).all()

    field_summaries: List[Dict[str, Any]] = []
    for f in fields:
        sensor = _select_field_valve_device(db, f.field_id)
        latest_reading = _get_latest_field_reading(db, f.field_id)
        latest_ts = latest_reading.reading_timestamp if latest_reading else None
        act_ts = latest_ts or (sensor.last_heartbeat if sensor else None)
        if latest_ts and sensor and sensor.last_heartbeat:
            act_ts = max(_ensure_utc(latest_ts), _ensure_utc(sensor.last_heartbeat))
        conn_status, _ = classify_sensor_effective_status(sensor.sensor_status if sensor else "Offline", act_ts)
        _, is_stale = classify_sensor_effective_status(sensor.sensor_status if sensor else "Offline", latest_ts)

        f_cmds = [c for c in all_cmds if c.field_id == f.field_id]
        active_cmd = next((c for c in f_cmds if c.status in ACTIVE_COMMAND_STATUSES), None)
        last_done = next((c for c in f_cmds if c.status in TERMINAL_COMMAND_STATUSES), None)

        field_summaries.append({
            "field_id": f.field_id,
            "field_name": f.field_name,
            "crop_type": f.crop_type,
            "automation_enabled": bool(getattr(f, "automation_enabled", False)),
            "max_irrigation_duration_minutes": int(getattr(f, "max_irrigation_duration_minutes", 60) or 60),
            "max_water_volume_liters": getattr(f, "max_water_volume_liters", None),
            "device_id": sensor.sensor_id if sensor else None,
            "device_name": (sensor.device_name or sensor.sensor_id) if sensor else None,
            "device_source": _execution_source_for_device(sensor) if sensor else None,
            "connection_status": conn_status if sensor else "unassigned",
            "is_stale_sensor": is_stale,
            "valve_state": (sensor.valve_state if sensor else "OFF") or "OFF",
            "last_valve_state_at": _iso_or_none(sensor.last_valve_state_at) if sensor else None,
            "active_command": serialize_valve_command(db, active_cmd, field=f, device=sensor) if active_cmd else None,
            "last_execution": serialize_valve_command(db, last_done, field=f, device=sensor) if last_done else None,
        })

    stats = {
        "sent": sum(1 for c in all_cmds if c.sent_at is not None),
        "acknowledged": sum(1 for c in all_cmds if c.acknowledged_at is not None),
        "completed": sum(1 for c in all_cmds if c.status == "COMPLETED"),
        "failed": sum(1 for c in all_cmds if c.status == "FAILED"),
        "timeout": sum(1 for c in all_cmds if c.status == "TIMEOUT"),
        "emergency_stopped": sum(1 for c in all_cmds if c.status == "EMERGENCY_STOPPED"),
        "active": sum(1 for c in all_cmds if c.status in ACTIVE_COMMAND_STATUSES),
    }

    return {
        "fields": field_summaries,
        "commands": [serialize_valve_command(db, c) for c in all_cmds[:limit]],
        "stats": stats,
    }
