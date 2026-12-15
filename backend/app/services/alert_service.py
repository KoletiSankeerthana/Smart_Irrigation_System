"""Intelligent Rule-Based & ML Alert Engine with PostgreSQL Lifecycle Management.

Handles:
1. Graduated Drought / Low Moisture alerts (deficit + persistence duration)
2. Overwatering Risk alerts (moisture > max_thr correlated with recorded IrrigationHistory)
3. Sensor Failure detection (stale > 6h, offline connectivity, missing readings, invalid values)
4. ML-Based Irrigation Risk alerts (strictly grounded in valid telemetry; non-fatal fallback)
5. Weather considerations (rainfall / high-heat evapotranspiration)
6. Persistent lifecycle: active -> acknowledged -> resolved / dismissed with full history & deduplication
"""
from datetime import datetime, timedelta, timezone
import math
from typing import Any, Dict, List, Optional, Tuple
import uuid
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.alert import Alert
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import IrrigationHistory
from app.models.sensor import SensorReading
from app.models.weather import WeatherData
from app.services.threshold_utils import WARNING_BUFFER_PCT, resolve_field_thresholds

STALE_READING_HOURS = 6
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
VALID_ALERT_STATUSES = {"all", "active", "acknowledged", "resolved", "dismissed"}
VALID_ALERT_SEVERITIES = {"all", "critical", "high", "medium", "low"}


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _validate_reading_values(reading: SensorReading) -> Optional[str]:
    """Validate stored sensor measurement ranges. Returns anomaly reason if corrupted/invalid."""
    reasons: List[str] = []
    sm = reading.soil_moisture
    if sm is None or not isinstance(sm, (int, float)) or math.isnan(sm) or math.isinf(sm) or sm < 0.0 or sm > 100.0:
        reasons.append(f"soil_moisture={sm} (valid 0–100%)")

    st = reading.soil_temperature
    if st is not None and (not isinstance(st, (int, float)) or math.isnan(st) or st < -20.0 or st > 70.0):
        reasons.append(f"soil_temperature={st}°C (valid -20–70°C)")

    at = reading.air_temperature
    if at is not None and (not isinstance(at, (int, float)) or math.isnan(at) or at < -20.0 or at > 65.0):
        reasons.append(f"air_temperature={at}°C (valid -20–65°C)")

    ph = reading.soil_ph
    if ph is not None and (not isinstance(ph, (int, float)) or math.isnan(ph) or ph < 0.0 or ph > 14.0):
        reasons.append(f"soil_ph={ph} (valid 0–14)")

    return "; ".join(reasons) if reasons else None


def _compute_low_moisture_persistence(
    db: Session,
    field_id: str,
    threshold_ceiling: float,
) -> Tuple[int, float]:
    """Count consecutive recent valid readings <= threshold_ceiling and elapsed hours."""
    recent = (
        db.query(SensorReading)
        .filter(SensorReading.field_id == field_id)
        .order_by(SensorReading.reading_timestamp.desc())
        .limit(20)
        .all()
    )
    valid_streak: List[SensorReading] = []
    for r in recent:
        if _validate_reading_values(r) is not None:
            break
        if float(r.soil_moisture) <= threshold_ceiling:
            valid_streak.append(r)
        else:
            break

    if not valid_streak:
        return 0, 0.0
    newest_ts = _ensure_utc(valid_streak[0].reading_timestamp)
    oldest_ts = _ensure_utc(valid_streak[-1].reading_timestamp)
    hours = max(0.0, (newest_ts - oldest_ts).total_seconds() / 3600.0) if newest_ts and oldest_ts else 0.0
    return len(valid_streak), round(hours, 1)


def _format_alert_item(alert: Alert) -> Dict[str, Any]:
    ts = _ensure_utc(alert.detected_at) or _ensure_utc(alert.created_at) or datetime.now(timezone.utc)
    return {
        "id": alert.dedup_key if alert.status in ("active", "acknowledged") else alert.id,
        "db_id": alert.id,
        "dedup_key": alert.dedup_key,
        "fieldId": alert.field_id,
        "fieldName": alert.field_name,
        "sensorId": alert.sensor_id,
        "type": alert.alert_type,
        "alertType": alert.alert_type,
        "category": alert.category,
        "severity": alert.severity,
        "source": alert.source,
        "sourceLabel": "ML Model Prediction" if alert.source == "ml" else "Rule-Based Engine",
        "title": alert.title,
        "message": alert.message,
        "recommendedAction": alert.recommended_action,
        "actionLabel": alert.action_label,
        "status": alert.status,
        "isRead": alert.status != "active",
        "timestamp": ts.isoformat(),
        "lastDetectedAt": _ensure_utc(alert.last_detected_at).isoformat() if alert.last_detected_at else ts.isoformat(),
        "createdAt": _ensure_utc(alert.created_at).isoformat() if alert.created_at else ts.isoformat(),
        "acknowledgedAt": _ensure_utc(alert.acknowledged_at).isoformat() if alert.acknowledged_at else None,
        "resolvedAt": _ensure_utc(alert.resolved_at).isoformat() if alert.resolved_at else None,
        "dismissedAt": _ensure_utc(alert.dismissed_at).isoformat() if alert.dismissed_at else None,
        "currentMoisture": alert.current_moisture,
        "thresholdMin": alert.threshold_min,
        "thresholdMax": alert.threshold_max,
        "mlModelName": alert.ml_model_name,
        "mlConfidencePct": alert.ml_confidence_pct,
        "mlProbability": alert.ml_probability,
        "mlRecommendedLiters": alert.ml_recommended_liters,
    }


def _evaluate_field_candidates(
    db: Session,
    farmer: Farmer,
    fld: Field,
    now: datetime,
) -> Tuple[List[Dict[str, Any]], bool]:
    """Evaluate all rule-based and ML-based alert candidates for a single field."""
    candidates: List[Dict[str, Any]] = []
    ml_available = True

    min_thr, max_thr = resolve_field_thresholds(
        fld.crop_type,
        fld.moisture_threshold_min,
        fld.moisture_threshold_max,
    )
    latest_reading = (
        db.query(SensorReading)
        .filter(SensorReading.field_id == fld.field_id)
        .order_by(SensorReading.reading_timestamp.desc())
        .first()
    )
    latest_weather = (
        db.query(WeatherData)
        .filter(WeatherData.field_id == fld.field_id)
        .order_by(WeatherData.forecast_timestamp.desc())
        .first()
    )
    active_valve = (
        db.query(IrrigationHistory)
        .filter(
            IrrigationHistory.field_id == fld.field_id,
            IrrigationHistory.status.in_(["Running", "Starting"]),
        )
        .order_by(IrrigationHistory.started_at.desc())
        .first()
    )
    recent_irr = (
        db.query(IrrigationHistory)
        .filter(
            IrrigationHistory.field_id == fld.field_id,
            IrrigationHistory.started_at >= now - timedelta(hours=12),
        )
        .order_by(IrrigationHistory.started_at.desc())
        .first()
    )

    primary_sensor = fld.sensors[0] if fld.sensors else None
    reading_ts = _ensure_utc(latest_reading.reading_timestamp) if latest_reading else None
    sensor_id = (
        latest_reading.sensor_id
        if latest_reading
        else (primary_sensor.sensor_id if primary_sensor else None)
    )

    reading_valid = False
    is_stale_reading = False

    if latest_reading is not None:
        invalid_reason = _validate_reading_values(latest_reading)
        if invalid_reason:
            candidates.append({
                "dedup_key": f"alt-invalid-{fld.field_id}",
                "field_id": fld.field_id,
                "field_name": fld.field_name,
                "sensor_id": sensor_id,
                "alert_type": "invalid_sensor",
                "category": "sensor_disconnected",
                "severity": "high",
                "source": "rule",
                "title": f"Invalid Sensor Telemetry — {fld.field_name}",
                "message": (
                    f"Sensor {sensor_id or 'probe'} on {fld.field_name} reported out-of-range telemetry "
                    f"({invalid_reason}) at {reading_ts.strftime('%Y-%m-%d %H:%M UTC') if reading_ts else 'unknown time'}. "
                    "Corrupted data was excluded from irrigation decisions."
                ),
                "recommended_action": "Recalibrate probe and inspect wiring or signal integrity before irrigation.",
                "action_label": "Sensor Diagnostics",
                "detected_at": reading_ts or now,
                "current_moisture": None,
                "threshold_min": min_thr,
                "threshold_max": max_thr,
            })
        else:
            reading_valid = True
            moisture = round(float(latest_reading.soil_moisture), 1)
            ts_str = reading_ts.strftime("%Y-%m-%d %H:%M UTC") if reading_ts else "unknown time"

            # 1. Drought / Low Moisture
            if moisture < min_thr:
                deficit = round(min_thr - moisture, 1)
                streak_count, persist_hours = _compute_low_moisture_persistence(db, fld.field_id, min_thr)
                sev = "critical" if (deficit >= 5.0 or persist_hours >= 6.0 or streak_count >= 3) else "high"
                persist_note = (
                    f" Condition persisted for {persist_hours:.1f}h across {streak_count} readings."
                    if streak_count > 1
                    else ""
                )
                candidates.append({
                    "dedup_key": f"alt-low-{fld.field_id}",
                    "field_id": fld.field_id,
                    "field_name": fld.field_name,
                    "sensor_id": sensor_id,
                    "alert_type": "low_moisture",
                    "category": "low_moisture",
                    "severity": sev,
                    "source": "rule",
                    "title": f"Critical Moisture Deficit — {fld.field_name}" if sev == "critical" else f"Low Soil Moisture — {fld.field_name}",
                    "message": (
                        f"Soil moisture at {moisture}% is {deficit:.1f}% below the configured {min_thr:.0f}% "
                        f"minimum threshold for {fld.crop_type} ({fld.growth_stage}) as of {ts_str}.{persist_note} "
                        + (
                            "Irrigation valve is currently running."
                            if active_valve
                            else "Initiate irrigation promptly to avoid drought stress."
                        )
                    ),
                    "recommended_action": "Monitor active valve" if active_valve else "Start precision drip irrigation to restore target moisture.",
                    "action_label": "Valve Active" if active_valve else "Irrigate Field",
                    "detected_at": reading_ts or now,
                    "current_moisture": moisture,
                    "threshold_min": min_thr,
                    "threshold_max": max_thr,
                })
            elif moisture <= min_thr + WARNING_BUFFER_PCT:
                streak_count, persist_hours = _compute_low_moisture_persistence(db, fld.field_id, min_thr + WARNING_BUFFER_PCT)
                sev = "high" if persist_hours >= 12.0 else "medium"
                candidates.append({
                    "dedup_key": f"alt-warn-{fld.field_id}",
                    "field_id": fld.field_id,
                    "field_name": fld.field_name,
                    "sensor_id": sensor_id,
                    "alert_type": "low_moisture",
                    "category": "low_moisture",
                    "severity": sev,
                    "source": "rule",
                    "title": f"Moisture Approaching Minimum — {fld.field_name}",
                    "message": (
                        f"Soil moisture at {moisture}% is within {WARNING_BUFFER_PCT:.0f}% of your configured "
                        f"{min_thr:.0f}% minimum threshold for {fld.crop_type} (recorded {ts_str})."
                    ),
                    "recommended_action": "Prepare irrigation schedule or inspect upcoming forecast.",
                    "action_label": "Inspect Schedule",
                    "detected_at": reading_ts or now,
                    "current_moisture": moisture,
                    "threshold_min": min_thr,
                    "threshold_max": max_thr,
                })

            # 2. Overwatering Risk
            elif moisture > max_thr:
                excess = round(moisture - max_thr, 1)
                irr_evidence = active_valve or recent_irr
                if irr_evidence is not None:
                    irr_ts = _ensure_utc(irr_evidence.started_at)
                    irr_desc = (
                        f"Recorded irrigation cycle ({irr_evidence.status}, {irr_evidence.duration_minutes} mins, "
                        f"started {irr_ts.strftime('%Y-%m-%d %H:%M UTC') if irr_ts else 'recently'})"
                    )
                    sev = "critical" if (excess >= 10.0 or active_valve is not None) else "high"
                    msg = (
                        f"Soil moisture at {moisture}% exceeds the configured {max_thr:.0f}% maximum cap on "
                        f"{fld.field_name} (recorded {ts_str}). {irr_desc} may be contributing to root saturation."
                    )
                    rec_action = "Stop active irrigation valve immediately and verify surface drainage."
                    act_lbl = "Hold Irrigation"
                else:
                    sev = "high" if excess >= 10.0 else "medium"
                    msg = (
                        f"Soil moisture at {moisture}% exceeds the configured {max_thr:.0f}% maximum threshold on "
                        f"{fld.field_name} (recorded {ts_str}). No recent irrigation cycle is recorded in irrigation history; "
                        "excess moisture may be caused by rainfall or slow drainage."
                    )
                    rec_action = "Withhold irrigation until moisture drains below threshold and inspect field runoff."
                    act_lbl = "Hold Irrigation"

                candidates.append({
                    "dedup_key": f"alt-excess-{fld.field_id}",
                    "field_id": fld.field_id,
                    "field_name": fld.field_name,
                    "sensor_id": sensor_id,
                    "alert_type": "overwatering_risk",
                    "category": "overwatering_warning",
                    "severity": sev,
                    "source": "rule",
                    "title": f"Excess Moisture / Overwatering Risk — {fld.field_name}",
                    "message": msg,
                    "recommended_action": rec_action,
                    "action_label": act_lbl,
                    "detected_at": reading_ts or now,
                    "current_moisture": moisture,
                    "threshold_min": min_thr,
                    "threshold_max": max_thr,
                })

            # 3a. Stale Sensor Detection (Stage 6 policy: > 6h)
            if reading_ts and (now - reading_ts) > timedelta(hours=STALE_READING_HOURS):
                is_stale_reading = True
                age_hours = int((now - reading_ts).total_seconds() // 3600)
                sev = "high" if age_hours >= 24 else "medium"
                candidates.append({
                    "dedup_key": f"alt-stale-{fld.field_id}",
                    "field_id": fld.field_id,
                    "field_name": fld.field_name,
                    "sensor_id": sensor_id,
                    "alert_type": "stale_sensor",
                    "category": "sensor_disconnected",
                    "severity": sev,
                    "source": "rule",
                    "title": f"Stale Sensor Telemetry — {fld.field_name}",
                    "message": (
                        f"Latest reading ({moisture}%) is {age_hours}h old (captured at {ts_str}). "
                        "Check telemetry connectivity before relying on stale data."
                    ),
                    "recommended_action": "Run sensor diagnostics to restore fresh telemetry packets.",
                    "action_label": "Sensor Diagnostics",
                    "detected_at": reading_ts,
                    "current_moisture": moisture,
                    "threshold_min": min_thr,
                    "threshold_max": max_thr,
                })
    else:
        # 3b. Missing Sensor Readings (distinct from drought!)
        candidates.append({
            "dedup_key": f"alt-noreading-{fld.field_id}",
            "field_id": fld.field_id,
            "field_name": fld.field_name,
            "sensor_id": sensor_id,
            "alert_type": "missing_sensor",
            "category": "sensor_disconnected",
            "severity": "medium",
            "source": "rule",
            "title": f"No Sensor Reading Recorded — {fld.field_name}",
            "message": (
                f"No soil moisture reading has been recorded yet for {fld.field_name}. "
                "Telemetry is unavailable and is not treated as a drought condition."
            ),
            "recommended_action": "Submit a manual sensor reading or check IoT sensor provisioning.",
            "action_label": "Log Sensor Reading",
            "detected_at": _ensure_utc(fld.created_at) or now,
            "current_moisture": None,
            "threshold_min": min_thr,
            "threshold_max": max_thr,
        })

    # 3c. Explicit Offline Sensor Connectivity
    if primary_sensor and (primary_sensor.sensor_status or "").strip().lower() == "offline":
        hb = _ensure_utc(primary_sensor.last_heartbeat) or reading_ts or now
        candidates.append({
            "dedup_key": f"alt-sensor-{fld.field_id}",
            "field_id": fld.field_id,
            "field_name": fld.field_name,
            "sensor_id": primary_sensor.sensor_id,
            "alert_type": "offline_sensor",
            "category": "sensor_disconnected",
            "severity": "high",
            "source": "rule",
            "title": f"Sensor Offline — {primary_sensor.sensor_id}",
            "message": (
                f"Soil probe {primary_sensor.sensor_id} on {fld.field_name} is marked Offline "
                f"(last heartbeat {hb.strftime('%Y-%m-%d %H:%M UTC')})."
            ),
            "recommended_action": "Inspect probe battery, antenna link, or power cycle the telemetry node.",
            "action_label": "Run Diagnostics",
            "detected_at": hb,
            "current_moisture": None,
            "threshold_min": min_thr,
            "threshold_max": max_thr,
        })

    # 4. ML-Based Alert (ONLY when valid telemetry exists; never fabricated if unavailable)
    if reading_valid and latest_reading is not None:
        try:
            from app.ml.predict import predict_for_field
            ml_res = predict_for_field(db, fld.field_id, current_farmer=farmer, include_schedule=True)
            conf = ml_res.get("confidence_pct") if isinstance(ml_res, dict) else None
            pred = ml_res.get("prediction") if isinstance(ml_res, dict) else None
            probs = ml_res.get("probabilities") if isinstance(ml_res, dict) else None
            if (
                isinstance(ml_res, dict)
                and pred in (0, 1)
                and isinstance(conf, (int, float))
                and isinstance(probs, dict)
                and "requires_irrigation" in probs
            ):
                prob_irr = float(probs["requires_irrigation"])
                if pred == 1 and float(conf) >= 65.0:
                    sev = "high" if float(conf) >= 80.0 else "medium"
                    model_used = str(ml_res.get("model_used") or "Trained Classifier")
                    vol_liters = ml_res.get("recommended_volume_liters")
                    start_time = ml_res.get("recommended_start_time")
                    stale_note = " (Note: based on stale sensor telemetry)" if is_stale_reading else ""
                    vol_txt = f" Predicted irrigation volume: ~{float(vol_liters):,.0f} L" if isinstance(vol_liters, (int, float)) and vol_liters > 0 else ""
                    win_txt = f" around {start_time}." if start_time else "."
                    candidates.append({
                        "dedup_key": f"alt-ml-{fld.field_id}",
                        "field_id": fld.field_id,
                        "field_name": fld.field_name,
                        "sensor_id": sensor_id,
                        "alert_type": "ml_irrigation_risk",
                        "category": "irrigation_recommendation",
                        "severity": sev,
                        "source": "ml",
                        "title": f"ML Irrigation Prediction — {fld.field_name}",
                        "message": (
                            f"[ML Prediction • {model_used}] Model recommends irrigation for {fld.crop_type} on "
                            f"{fld.field_name} with {float(conf):.1f}% confidence (probability {prob_irr:.2f})."
                            f"{vol_txt}{win_txt}{stale_note}"
                        ),
                        "recommended_action": "Review ML schedule recommendation or verify live field moisture before watering.",
                        "action_label": "Irrigate Field",
                        "detected_at": reading_ts or now,
                        "current_moisture": round(float(latest_reading.soil_moisture), 1),
                        "threshold_min": min_thr,
                        "threshold_max": max_thr,
                        "ml_model_name": model_used,
                        "ml_confidence_pct": round(float(conf), 1),
                        "ml_probability": round(prob_irr, 4),
                        "ml_recommended_liters": round(float(vol_liters), 0) if isinstance(vol_liters, (int, float)) else None,
                    })
        except Exception:
            ml_available = False

    # 5. Live Weather Considerations
    if latest_weather is not None:
        w_ts = _ensure_utc(latest_weather.forecast_timestamp) or now
        rain_prob = float(latest_weather.rainfall_probability or 0.0)
        rain_mm = float(latest_weather.expected_precipitation_mm or 0.0)
        temp_c = float(latest_weather.temperature or 0.0)
        if rain_prob >= 55.0 or rain_mm >= 5.0:
            candidates.append({
                "dedup_key": f"alt-rain-{fld.field_id}",
                "field_id": fld.field_id,
                "field_name": fld.field_name,
                "sensor_id": None,
                "alert_type": "weather_rain",
                "category": "irrigation_recommendation",
                "severity": "low",
                "source": "rule",
                "title": f"Rainfall Expected — {fld.field_name}",
                "message": (
                    f"Forecast indicates {rain_prob:.0f}% rain probability (~{rain_mm:.1f} mm) "
                    f"for {fld.district or fld.location}. Irrigation can be deferred."
                ),
                "recommended_action": "Delay planned irrigation cycle until post-rainfall moisture check.",
                "action_label": "View Forecast",
                "detected_at": w_ts,
                "current_moisture": None,
                "threshold_min": min_thr,
                "threshold_max": max_thr,
            })
        elif temp_c >= 38.0:
            candidates.append({
                "dedup_key": f"alt-heat-{fld.field_id}",
                "field_id": fld.field_id,
                "field_name": fld.field_name,
                "sensor_id": None,
                "alert_type": "weather_heat",
                "category": "drought_risk",
                "severity": "medium",
                "source": "rule",
                "title": f"High Heat Evapotranspiration — {fld.field_name}",
                "message": (
                    f"Ambient temperature is {temp_c:.1f}°C in {fld.district or fld.location}. "
                    "High evaporation risk expected."
                ),
                "recommended_action": "Schedule irrigation during early morning or evening windows.",
                "action_label": "View Forecast",
                "detected_at": w_ts,
                "current_moisture": None,
                "threshold_min": min_thr,
                "threshold_max": max_thr,
            })

    return candidates, ml_available


def _reconcile_farmer_alerts(
    db: Session,
    farmer_id: str,
    candidates: List[Dict[str, Any]],
    evaluated_field_ids: List[str],
    now: datetime,
    stats_out: Optional[Dict[str, int]] = None,
) -> List[Alert]:
    """Reconcile detected candidates with persisted alerts:
    - Prevent duplicate active/acknowledged alerts for same dedup_key
    - Auto-resolve open alerts when underlying condition clears (keeping history intact)
    - Respect dismissed alerts for ongoing episodes until the condition recovers
    - Return newly created Alert rows so callers on write/event paths can notify farmers
    """
    if not evaluated_field_ids:
        if stats_out is not None:
            stats_out.update({"created": 0, "updated": 0, "resolved": 0})
        return []

    existing_rows = (
        db.query(Alert)
        .filter(
            Alert.farmer_id == farmer_id,
            Alert.field_id.in_(evaluated_field_ids),
        )
        .order_by(Alert.created_at.desc())
        .all()
    )

    open_by_key: Dict[str, Alert] = {}
    latest_dismissed_by_key: Dict[str, Alert] = {}
    created_alerts: List[Alert] = []
    updated_count = 0
    resolved_count = 0
    for row in existing_rows:
        if row.status in ("active", "acknowledged") and row.dedup_key not in open_by_key:
            open_by_key[row.dedup_key] = row
        elif row.status == "dismissed" and row.dedup_key not in latest_dismissed_by_key:
            latest_dismissed_by_key[row.dedup_key] = row

    active_keys = set()
    for cand in candidates:
        dk = cand["dedup_key"]
        active_keys.add(dk)

        open_row = open_by_key.get(dk)
        if open_row is not None:
            updated_count += 1
            open_row.field_name = cand["field_name"]
            open_row.sensor_id = cand.get("sensor_id")
            open_row.alert_type = cand["alert_type"]
            open_row.category = cand["category"]
            open_row.severity = cand["severity"]
            open_row.source = cand["source"]
            open_row.title = cand["title"]
            open_row.message = cand["message"]
            open_row.recommended_action = cand.get("recommended_action")
            open_row.action_label = cand.get("action_label")
            open_row.current_moisture = cand.get("current_moisture")
            open_row.threshold_min = cand.get("threshold_min")
            open_row.threshold_max = cand.get("threshold_max")
            open_row.ml_model_name = cand.get("ml_model_name")
            open_row.ml_confidence_pct = cand.get("ml_confidence_pct")
            open_row.ml_probability = cand.get("ml_probability")
            open_row.ml_recommended_liters = cand.get("ml_recommended_liters")
            open_row.detected_at = cand["detected_at"]
            open_row.last_detected_at = now
            open_row.updated_at = now
            continue

        dismissed_row = latest_dismissed_by_key.get(dk)
        if dismissed_row is not None and dismissed_row.last_trigger_signature != "recovered":
            dismissed_row.last_detected_at = now
            continue

        new_alert = Alert(
            id=f"alt-{uuid.uuid4().hex[:10]}",
            dedup_key=dk,
            farmer_id=farmer_id,
            field_id=cand["field_id"],
            field_name=cand["field_name"],
            sensor_id=cand.get("sensor_id"),
            alert_type=cand["alert_type"],
            category=cand["category"],
            severity=cand["severity"],
            source=cand["source"],
            title=cand["title"],
            message=cand["message"],
            recommended_action=cand.get("recommended_action"),
            action_label=cand.get("action_label"),
            current_moisture=cand.get("current_moisture"),
            threshold_min=cand.get("threshold_min"),
            threshold_max=cand.get("threshold_max"),
            ml_model_name=cand.get("ml_model_name"),
            ml_confidence_pct=cand.get("ml_confidence_pct"),
            ml_probability=cand.get("ml_probability"),
            ml_recommended_liters=cand.get("ml_recommended_liters"),
            status="active",
            detected_at=cand["detected_at"],
            last_detected_at=now,
            last_trigger_signature=dk,
            created_at=now,
            updated_at=now,
        )
        db.add(new_alert)
        created_alerts.append(new_alert)

    # Auto-resolve open alerts whose underlying condition cleared; preserve history
    for dk, open_row in open_by_key.items():
        if dk not in active_keys:
            open_row.status = "resolved"
            open_row.resolved_at = now
            open_row.updated_at = now
            resolved_count += 1

    # Mark cleared dismissed episodes as recovered so future recurrences can trigger fresh alerts
    for dk, dis_row in latest_dismissed_by_key.items():
        if dk not in active_keys and dis_row.last_trigger_signature != "recovered":
            dis_row.last_trigger_signature = "recovered"
            dis_row.updated_at = now

    db.commit()
    for created in created_alerts:
        db.refresh(created)
    if stats_out is not None:
        stats_out.update({
            "created": len(created_alerts),
            "updated": updated_count,
            "resolved": resolved_count,
        })
    return created_alerts


def reconcile_single_field_alerts(
    db: Session,
    farmer_id: str,
    field_id: str,
    now: Optional[datetime] = None,
    stats_out: Optional[Dict[str, int]] = None,
) -> Tuple[Optional[Farmer], List[Alert]]:
    """Evaluate rules and ML alerts for a single farmer-owned field and reconcile PostgreSQL state.
    Returns (farmer, newly_created_alerts) without side-effect notification calls.
    """
    farmer = db.query(Farmer).filter(Farmer.farmer_id == farmer_id).first()
    fld = (
        db.query(Field)
        .filter(Field.field_id == field_id, Field.farmer_id == farmer_id)
        .first()
    )
    if not farmer or not fld:
        if stats_out is not None:
            stats_out.update({"created": 0, "updated": 0, "resolved": 0})
        return None, []

    eval_now = _ensure_utc(now) or datetime.now(timezone.utc)
    candidates, _ = _evaluate_field_candidates(db, farmer, fld, eval_now)
    created_alerts = _reconcile_farmer_alerts(
        db,
        farmer.farmer_id,
        candidates,
        [fld.field_id],
        eval_now,
        stats_out=stats_out,
    )
    return farmer, created_alerts


def trigger_field_alert_evaluation_and_push(
    db: Session,
    farmer_id: str,
    field_id: str,
) -> List[Alert]:
    """Evaluate alerts for a single field on telemetry/irrigation write events (never on GET),
    reconcile PostgreSQL alert lifecycle, and dispatch Web Push ONLY for newly created alerts.
    """
    farmer = db.query(Farmer).filter(Farmer.farmer_id == farmer_id).first()
    fld = db.query(Field).filter(Field.field_id == field_id, Field.farmer_id == farmer_id).first()
    if not farmer or not fld:
        return []

    now = datetime.now(timezone.utc)
    candidates, _ = _evaluate_field_candidates(db, farmer, fld, now)
    created_alerts = _reconcile_farmer_alerts(db, farmer.farmer_id, candidates, [fld.field_id], now)

    if created_alerts:
        try:
            from app.services.webpush_service import dispatch_webpush_for_alerts
            dispatch_webpush_for_alerts(db, farmer, created_alerts)
        except Exception:
            # Never break telemetry ingestion or irrigation writes if push delivery fails
            pass

        try:
            from app.services.sms_service import is_alert_sms_eligible, dispatch_sms_for_alerts_async
            sms_alert_ids = [a.id for a in created_alerts if is_alert_sms_eligible(a)]
            if sms_alert_ids:
                dispatch_sms_for_alerts_async(farmer.farmer_id, sms_alert_ids)
        except Exception:
            # Never break telemetry ingestion, irrigation writes, or Web Push if SMS queuing fails
            pass

        try:
            from app.services.email_service import is_alert_email_eligible, dispatch_email_for_alerts_async
            email_alert_ids = [a.id for a in created_alerts if is_alert_email_eligible(a)]
            if email_alert_ids:
                dispatch_email_for_alerts_async(farmer.farmer_id, email_alert_ids)
        except Exception:
            # Never break telemetry ingestion, irrigation writes, or Web Push if Email queuing fails
            pass

    return created_alerts


def evaluate_and_list_alerts(
    db: Session,
    farmer: Farmer,
    field_id: Optional[str] = None,
    status_filter: str = "open",
    severity_filter: str = "all",
    source_filter: str = "all",
) -> Dict[str, Any]:
    """Evaluate telemetry & ML rules for the authenticated farmer, reconcile PostgreSQL alert lifecycle,
    and return filtered alert items plus status/severity counts.
    """
    clean_status = (status_filter or "open").strip().lower()
    if clean_status not in VALID_ALERT_STATUSES and clean_status != "open":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status '{status_filter}'. Expected: all, active, acknowledged, resolved, dismissed.",
        )

    clean_severity = (severity_filter or "all").strip().lower()
    if clean_severity not in VALID_ALERT_SEVERITIES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid severity '{severity_filter}'. Expected: all, critical, high, medium, low.",
        )

    query = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).order_by(Field.field_id.asc())
    if field_id and field_id.strip() and field_id.strip().lower() != "all":
        clean_fid = field_id.strip()
        target = db.query(Field).filter(Field.field_id == clean_fid).first()
        if not target:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Field '{clean_fid}' not found.")
        if target.farmer_id != farmer.farmer_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: You do not own this field.")
        query = query.filter(Field.field_id == clean_fid)

    fields = query.all()
    now = datetime.now(timezone.utc)
    all_candidates: List[Dict[str, Any]] = []
    ml_available = True

    for fld in fields:
        fld_cands, fld_ml_ok = _evaluate_field_candidates(db, farmer, fld, now)
        all_candidates.extend(fld_cands)
        if not fld_ml_ok:
            ml_available = False

    evaluated_field_ids = [f.field_id for f in fields]
    _reconcile_farmer_alerts(db, farmer.farmer_id, all_candidates, evaluated_field_ids, now)

    all_q = db.query(Alert).filter(Alert.farmer_id == farmer.farmer_id)
    if evaluated_field_ids and field_id and field_id.strip() and field_id.strip().lower() != "all":
        all_q = all_q.filter(Alert.field_id == field_id.strip())
    farmer_alerts = all_q.all()

    open_rows = [a for a in farmer_alerts if a.status in ("active", "acknowledged")]
    critical_count = sum(1 for a in open_rows if a.severity == "critical")
    high_count = sum(1 for a in open_rows if a.severity == "high")
    medium_count = sum(1 for a in open_rows if a.severity == "medium")
    low_count = sum(1 for a in open_rows if a.severity == "low")
    active_count = sum(1 for a in farmer_alerts if a.status == "active")
    acknowledged_count = sum(1 for a in farmer_alerts if a.status == "acknowledged")
    resolved_count = sum(1 for a in farmer_alerts if a.status == "resolved")
    dismissed_count = sum(1 for a in farmer_alerts if a.status == "dismissed")

    filtered = farmer_alerts
    if clean_status == "open":
        filtered = [a for a in filtered if a.status in ("active", "acknowledged")]
    elif clean_status != "all":
        filtered = [a for a in filtered if a.status == clean_status]

    if clean_severity != "all":
        filtered = [a for a in filtered if a.severity == clean_severity]

    if source_filter and source_filter.strip().lower() in ("rule", "ml"):
        src = source_filter.strip().lower()
        filtered = [a for a in filtered if a.source == src]

    formatted = [_format_alert_item(a) for a in filtered]
    formatted.sort(key=lambda item: (
        0 if item["status"] == "active" else 1 if item["status"] == "acknowledged" else 2,
        SEVERITY_ORDER.get(item["severity"], 9),
        item.get("fieldName") or "",
    ))

    return {
        "farmer_id": farmer.farmer_id,
        "generated_at": now.isoformat(),
        "ml_available": ml_available,
        "total_alerts": len(formatted),
        "critical_count": critical_count,
        "high_count": high_count,
        "medium_count": medium_count,
        "low_count": low_count,
        "warning_count": high_count + medium_count,
        "active_count": active_count,
        "acknowledged_count": acknowledged_count,
        "resolved_count": resolved_count,
        "dismissed_count": dismissed_count,
        "alerts": formatted,
    }


def _find_farmer_alert_or_raise(db: Session, farmer_id: str, alert_identifier: str) -> Alert:
    clean_id = alert_identifier.strip()
    alert = db.query(Alert).filter(Alert.id == clean_id).first()
    if not alert:
        alert = (
            db.query(Alert)
            .filter(Alert.dedup_key == clean_id)
            .order_by(Alert.created_at.desc())
            .first()
        )
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Alert '{alert_identifier}' not found.")
    if alert.farmer_id != farmer_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Alert belongs to another farmer.")
    fld = db.query(Field).filter(Field.field_id == alert.field_id).first()
    if not fld or fld.farmer_id != farmer_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: You do not own this field.")
    return alert


def transition_alert_status(
    db: Session,
    farmer: Farmer,
    alert_identifier: str,
    target_status: str,
) -> Alert:
    alert = _find_farmer_alert_or_raise(db, farmer.farmer_id, alert_identifier)
    now = datetime.now(timezone.utc)

    if target_status == "acknowledged":
        if alert.status == "resolved":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Resolved alerts cannot be acknowledged.")
        if alert.status == "dismissed":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Dismissed alerts cannot be acknowledged.")
        alert.status = "acknowledged"
        if not alert.acknowledged_at:
            alert.acknowledged_at = now
    elif target_status == "resolved":
        alert.status = "resolved"
        if not alert.resolved_at:
            alert.resolved_at = now
    elif target_status == "dismissed":
        if alert.status == "resolved":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Resolved alerts are already closed.")
        alert.status = "dismissed"
        if not alert.dismissed_at:
            alert.dismissed_at = now
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unsupported status '{target_status}'.")

    alert.updated_at = now
    db.commit()
    db.refresh(alert)
    return alert
