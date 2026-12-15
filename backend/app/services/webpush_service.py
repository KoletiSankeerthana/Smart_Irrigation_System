import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from pywebpush import webpush, WebPushException

from app.config import settings
from app.models.alert import Alert
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.notification import PushSubscription, NotificationDelivery
from app.schemas.notification import (
    PushSubscriptionCreate,
    PushSubscriptionResponse,
    PushDispatchSummary,
)

logger = logging.getLogger(__name__)

ELIGIBLE_PUSH_SEVERITIES = {"critical", "high", "medium"}

_SEVERITY_LABELS = {
    "en": {"critical": "Critical", "high": "High", "medium": "Medium", "low": "Low"},
    "hi": {"critical": "गंभीर", "high": "उच्च", "medium": "मध्यम", "low": "कम"},
    "kn": {"critical": "ಗಂಭೀರ", "high": "ಹೆಚ್ಚು", "medium": "ಮಧ್ಯಮ", "low": "ಕಡಿಮೆ"},
}

_PUSH_LOCALE = {
    "en": {
        "brand": "KrishiJal Alert",
        "severity": "Severity",
        "action": "Action",
        "field": "Field",
        "type_labels": {
            "low_moisture": "Low Soil Moisture Warning",
            "overwatering_risk": "Overwatering Alert",
            "stale_sensor": "Stale Sensor Telemetry",
            "missing_sensor": "No Sensor Reading",
            "offline_sensor": "Sensor Offline",
            "invalid_sensor": "Invalid Sensor Data",
            "ml_irrigation_risk": "AI Irrigation Recommendation",
            "weather_heat": "High Heat Warning",
            "weather_rain": "Rainfall Advisory",
        },
        "test_title": "KrishiJal — Push Notifications Active",
        "test_body": "Browser push alerts are connected for your farm fields. You will receive instant alerts here.",
        "test_action": "Open Alerts Dashboard",
    },
    "hi": {
        "brand": "कृषिजल अलर्ट",
        "severity": "गंभीरता",
        "action": "सलाह",
        "field": "खेत",
        "type_labels": {
            "low_moisture": "कम मिट्टी नमी चेतावनी",
            "overwatering_risk": "अधिक सिंचाई अलर्ट",
            "stale_sensor": "पुराना सेंसर डेटा",
            "missing_sensor": "सेंसर रीडिंग उपलब्ध नहीं",
            "offline_sensor": "सेंसर ऑफ़लाइन",
            "invalid_sensor": "अमान्य सेंसर डेटा",
            "ml_irrigation_risk": "AI सिंचाई सलाह",
            "weather_heat": "उच्च तापमान चेतावनी",
            "weather_rain": "वर्षा सूचना",
        },
        "test_title": "कृषिजल — वेब पुश सूचना सक्रिय",
        "test_body": "आपके खेतों के लिए ब्राउज़र पुश अलर्ट जुड़ चुके हैं। नई चेतावनी मिलने पर तुरंत सूचना मिलेगी।",
        "test_action": "अलर्ट पेज खोलें",
    },
    "kn": {
        "brand": "ಕೃಷಿಜಲ ಎಚ್ಚರಿಕೆ",
        "severity": "ತೀವ್ರತೆ",
        "action": "ಕ್ರಮ",
        "field": "ಜಮೀನು",
        "type_labels": {
            "low_moisture": "ಕಡಿಮೆ ಮಣ್ಣಿನ ತೇವಾಂಶ ಎಚ್ಚರಿಕೆ",
            "overwatering_risk": "ಅತಿ ನೀರಾವರಿ ಎಚ್ಚರಿಕೆ",
            "stale_sensor": "ಹಳೆಯ ಸೆನ್ಸರ್ ಮಾಹಿತಿ",
            "missing_sensor": "ಸೆನ್ಸರ್ ರೀಡಿಂಗ್ ಲಭ್ಯವಿಲ್ಲ",
            "offline_sensor": "ಸೆನ್ಸರ್ ಆಫ್‌ಲೈನ್",
            "invalid_sensor": "ಅಮಾನ್ಯ ಸೆನ್ಸರ್ ಡೇಟಾ",
            "ml_irrigation_risk": "AI ನೀರಾವರಿ ಶಿಫಾರಸು",
            "weather_heat": "ಅತಿ ಉಷ್ಣತೆ ಎಚ್ಚರಿಕೆ",
            "weather_rain": "ಮಳೆ ಮುನ್ಸೂಚನೆ",
        },
        "test_title": "ಕೃಷಿಜಲ — ವೆಬ್ ಪುಶ್ ಸೂಚನೆ ಸಕ್ರಿಯ",
        "test_body": "ನಿಮ್ಮ ಜಮೀನುಗಳಿಗಾಗಿ ಬ್ರೌಸರ್ ಪುಶ್ ಎಚ್ಚರಿಕೆಗಳು ಸಂಪರ್ಕಗೊಂಡಿವೆ. ಹೊಸ ಎಚ್ಚರಿಕೆ ಬಂದಾಗ ತಕ್ಷಣ ತಿಳಿಸಲಾಗುತ್ತದೆ.",
        "test_action": "ಎಚ್ಚರಿಕೆ ಪುಟ ತೆರೆಯಿರಿ",
    },
}


def is_vapid_configured() -> bool:
    return bool(settings.VAPID_PUBLIC_KEY.strip() and settings.VAPID_PRIVATE_KEY.strip())


def _mask_endpoint(endpoint: str) -> str:
    if len(endpoint) <= 44:
        return endpoint
    return f"{endpoint[:30]}...{endpoint[-10:]}"


def _format_subscription(sub: PushSubscription) -> PushSubscriptionResponse:
    return PushSubscriptionResponse(
        id=sub.id,
        farmer_id=sub.farmer_id,
        endpoint=sub.endpoint,
        endpoint_preview=_mask_endpoint(sub.endpoint),
        device_label=sub.device_label,
        is_active=bool(sub.is_active),
        failure_count=int(sub.failure_count or 0),
        last_error=sub.last_error,
        last_success_at=sub.last_success_at,
        created_at=sub.created_at,
        updated_at=sub.updated_at,
    )


def upsert_push_subscription(
    db: Session,
    farmer: Farmer,
    payload: PushSubscriptionCreate,
) -> PushSubscriptionResponse:
    now = datetime.now(timezone.utc)
    existing = db.query(PushSubscription).filter(PushSubscription.endpoint == payload.endpoint).first()

    if existing is not None:
        existing.farmer_id = farmer.farmer_id
        existing.p256dh = payload.keys.p256dh
        existing.auth = payload.keys.auth
        existing.expiration_time = payload.expirationTime
        existing.user_agent = (payload.user_agent or existing.user_agent or "")[:255] or None
        existing.device_label = (payload.device_label or existing.device_label or "")[:100] or None
        existing.is_active = True
        existing.failure_count = 0
        existing.last_error = None
        existing.updated_at = now
        db.commit()
        db.refresh(existing)
        return _format_subscription(existing)

    new_sub = PushSubscription(
        id=f"sub-{uuid.uuid4().hex[:12]}",
        farmer_id=farmer.farmer_id,
        endpoint=payload.endpoint,
        p256dh=payload.keys.p256dh,
        auth=payload.keys.auth,
        expiration_time=payload.expirationTime,
        user_agent=payload.user_agent[:255] if payload.user_agent else None,
        device_label=payload.device_label[:100] if payload.device_label else None,
        is_active=True,
        failure_count=0,
        created_at=now,
        updated_at=now,
    )
    db.add(new_sub)
    db.commit()
    db.refresh(new_sub)
    return _format_subscription(new_sub)


def list_farmer_subscriptions(db: Session, farmer: Farmer) -> List[PushSubscriptionResponse]:
    rows = (
        db.query(PushSubscription)
        .filter(PushSubscription.farmer_id == farmer.farmer_id)
        .order_by(PushSubscription.updated_at.desc())
        .all()
    )
    return [_format_subscription(row) for row in rows]


def delete_push_subscription(
    db: Session,
    farmer: Farmer,
    subscription_id: Optional[str] = None,
    endpoint: Optional[str] = None,
) -> Dict[str, Any]:
    if subscription_id:
        row = db.query(PushSubscription).filter(PushSubscription.id == subscription_id).first()
    elif endpoint:
        row = db.query(PushSubscription).filter(PushSubscription.endpoint == endpoint.strip()).first()
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide subscription_id or endpoint to remove push subscription.",
        )

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Push subscription not found.",
        )

    if row.farmer_id != farmer.farmer_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You do not own this push subscription.",
        )

    removed_id = row.id
    db.delete(row)
    db.commit()
    return {"status": "deleted", "subscription_id": removed_id}


def is_alert_push_eligible(alert: Alert) -> bool:
    if (alert.status or "").lower() != "active":
        return False
    return (alert.severity or "").lower() in ELIGIBLE_PUSH_SEVERITIES


def _normalize_lang(lang: Optional[str]) -> str:
    code = (lang or "en").strip().lower()
    if code in ("hi", "kn"):
        return code
    return "en"


def build_push_payload(alert: Alert, farmer: Farmer, language: Optional[str] = None) -> Dict[str, Any]:
    lang = _normalize_lang(language or farmer.preferred_language)
    loc = _PUSH_LOCALE.get(lang, _PUSH_LOCALE["en"])
    sev_map = _SEVERITY_LABELS.get(lang, _SEVERITY_LABELS["en"])

    sev_key = (alert.severity or "medium").lower()
    sev_label = sev_map.get(sev_key, sev_key.capitalize())
    type_label = loc["type_labels"].get(alert.alert_type, alert.title or loc["brand"])
    field_name = alert.field_name or alert.field_id or ""

    if lang == "en":
        title = f"{loc['brand']} ({sev_label}): {alert.title}"
    else:
        title = f"{loc['brand']} ({sev_label}): {type_label}" + (f" — {field_name}" if field_name else "")

    parts = []
    if field_name:
        parts.append(f"{loc['field']}: {field_name}")
    if alert.message:
        parts.append(alert.message.strip())
    if alert.recommended_action:
        parts.append(f"{loc['action']}: {alert.recommended_action.strip()}")

    body_text = " | ".join(parts)
    if len(body_text) > 280:
        body_text = body_text[:277] + "..."

    ts_dt = alert.detected_at or alert.created_at or datetime.now(timezone.utc)
    if ts_dt.tzinfo is None:
        ts_dt = ts_dt.replace(tzinfo=timezone.utc)
    timestamp_iso = ts_dt.astimezone(timezone.utc).isoformat()

    deep_url = f"/alerts?alert_id={alert.id}"
    if alert.field_id:
        deep_url += f"&field_id={alert.field_id}"

    return {
        "title": title[:160],
        "body": body_text,
        "alert_id": alert.id,
        "alert_type": alert.alert_type,
        "field_id": alert.field_id,
        "field_name": field_name,
        "severity": sev_key,
        "severity_label": sev_label,
        "recommended_action": alert.recommended_action or "",
        "timestamp": timestamp_iso,
        "language": lang,
        "url": deep_url,
        "tag": f"krishijal-{alert.dedup_key or alert.id}",
    }


def _default_webpush_sender(subscription_info: Dict[str, Any], payload_json: str) -> None:
    webpush(
        subscription_info=subscription_info,
        data=payload_json,
        vapid_private_key=settings.VAPID_PRIVATE_KEY,
        vapid_claims={"sub": settings.VAPID_SUBJECT or "mailto:alerts@krishijal.app"},
        ttl=3600,
    )


def _extract_status_code(exc: Exception) -> Optional[int]:
    if isinstance(exc, WebPushException) and getattr(exc, "response", None) is not None:
        return getattr(exc.response, "status_code", None)
    return getattr(exc, "status_code", None)


def dispatch_webpush_for_alerts(
    db: Session,
    farmer: Farmer,
    alerts: List[Alert],
    sender_fn: Optional[Callable[[Dict[str, Any], str], None]] = None,
) -> PushDispatchSummary:
    eligible_alerts = [a for a in alerts if is_alert_push_eligible(a)]
    if not eligible_alerts:
        return PushDispatchSummary(sent=0, failed=0, removed_invalid=0, skipped_duplicate=0, message="No eligible alerts.")

    if not is_vapid_configured():
        logger.warning("Web Push skipped: VAPID keys are not configured on backend.")
        return PushDispatchSummary(
            sent=0,
            failed=0,
            removed_invalid=0,
            skipped_duplicate=0,
            message="VAPID keys not configured.",
        )

    subscriptions = (
        db.query(PushSubscription)
        .filter(
            PushSubscription.farmer_id == farmer.farmer_id,
            PushSubscription.is_active.is_(True),
        )
        .all()
    )
    if not subscriptions:
        return PushDispatchSummary(
            sent=0,
            failed=0,
            removed_invalid=0,
            skipped_duplicate=0,
            message="No active browser push subscriptions for farmer.",
        )

    send_impl = sender_fn or _default_webpush_sender
    now = datetime.now(timezone.utc)
    lang = _normalize_lang(farmer.preferred_language)
    sent = 0
    failed = 0
    removed_invalid = 0
    skipped_duplicate = 0

    for alert in eligible_alerts:
        payload = build_push_payload(alert, farmer, language=lang)
        payload_json = json.dumps(payload, ensure_ascii=False)

        for sub in list(subscriptions):
            # Prevent duplicate Web Push for the exact same alert & subscription
            existing_sent = (
                db.query(NotificationDelivery)
                .filter(
                    NotificationDelivery.alert_id == alert.id,
                    NotificationDelivery.channel == "web_push",
                    NotificationDelivery.subscription_id == sub.id,
                    NotificationDelivery.status == "sent",
                )
                .first()
            )
            if existing_sent is not None:
                skipped_duplicate += 1
                continue

            sub_info = {
                "endpoint": sub.endpoint,
                "keys": {
                    "p256dh": sub.p256dh,
                    "auth": sub.auth,
                },
            }

            try:
                send_impl(sub_info, payload_json)
                sent += 1
                sub.last_success_at = now
                sub.failure_count = 0
                sub.last_error = None
                sub.updated_at = now
                db.add(
                    NotificationDelivery(
                        id=f"dlv-{uuid.uuid4().hex[:12]}",
                        alert_id=alert.id,
                        farmer_id=farmer.farmer_id,
                        field_id=alert.field_id,
                        channel="web_push",
                        subscription_id=sub.id,
                        recipient=_mask_endpoint(sub.endpoint),
                        language=lang,
                        title=payload["title"][:255],
                        body=payload["body"],
                        status="sent",
                        provider_status_code=201,
                        created_at=now,
                    )
                )
            except Exception as exc:
                code = _extract_status_code(exc)
                err_msg = str(exc)[:400]
                if code in (404, 410):
                    removed_invalid += 1
                    logger.info("Pruning expired Web Push subscription %s (HTTP %s).", sub.id, code)
                    db.add(
                        NotificationDelivery(
                            id=f"dlv-{uuid.uuid4().hex[:12]}",
                            alert_id=alert.id,
                            farmer_id=farmer.farmer_id,
                            field_id=alert.field_id,
                            channel="web_push",
                            subscription_id=sub.id,
                            recipient=_mask_endpoint(sub.endpoint),
                            language=lang,
                            title=payload["title"][:255],
                            body=payload["body"],
                            status="expired_removed",
                            provider_status_code=code,
                            error_message=err_msg,
                            created_at=now,
                        )
                    )
                    db.delete(sub)
                    subscriptions = [s for s in subscriptions if s.id != sub.id]
                else:
                    failed += 1
                    logger.warning("Web Push delivery failed for subscription %s (code=%s): %s", sub.id, code, err_msg)
                    sub.failure_count = int(sub.failure_count or 0) + 1
                    sub.last_error = err_msg
                    sub.updated_at = now
                    if sub.failure_count >= 5:
                        sub.is_active = False
                    db.add(
                        NotificationDelivery(
                            id=f"dlv-{uuid.uuid4().hex[:12]}",
                            alert_id=alert.id,
                            farmer_id=farmer.farmer_id,
                            field_id=alert.field_id,
                            channel="web_push",
                            subscription_id=sub.id,
                            recipient=_mask_endpoint(sub.endpoint),
                            language=lang,
                            title=payload["title"][:255],
                            body=payload["body"],
                            status="failed",
                            provider_status_code=code,
                            error_message=err_msg,
                            created_at=now,
                        )
                    )

    db.commit()
    return PushDispatchSummary(
        sent=sent,
        failed=failed,
        removed_invalid=removed_invalid,
        skipped_duplicate=skipped_duplicate,
        message=f"Dispatched Web Push: {sent} sent, {failed} failed, {removed_invalid} expired removed, {skipped_duplicate} duplicate skipped.",
    )


def dispatch_test_webpush(
    db: Session,
    farmer: Farmer,
    field_id: Optional[str] = None,
    sender_fn: Optional[Callable[[Dict[str, Any], str], None]] = None,
) -> PushDispatchSummary:
    if not is_vapid_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="VAPID keys are not configured on the backend.",
        )

    target_field = None
    if field_id:
        target_field = db.query(Field).filter(Field.field_id == field_id.strip()).first()
        if not target_field:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Field '{field_id}' not found.")
        if target_field.farmer_id != farmer.farmer_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: You do not own this field.")

    subscriptions = (
        db.query(PushSubscription)
        .filter(
            PushSubscription.farmer_id == farmer.farmer_id,
            PushSubscription.is_active.is_(True),
        )
        .all()
    )
    if not subscriptions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active push subscription found for your account. Enable push notifications first.",
        )

    lang = _normalize_lang(farmer.preferred_language)
    loc = _PUSH_LOCALE.get(lang, _PUSH_LOCALE["en"])
    now = datetime.now(timezone.utc)
    field_label = target_field.field_name if target_field else None
    body_text = loc["test_body"] + (f" ({loc['field']}: {field_label})" if field_label else "")
    payload = {
        "title": loc["test_title"],
        "body": body_text,
        "alert_id": None,
        "alert_type": "test_push",
        "field_id": target_field.field_id if target_field else None,
        "field_name": field_label or "",
        "severity": "medium",
        "recommended_action": loc["test_action"],
        "timestamp": now.isoformat(),
        "language": lang,
        "url": f"/alerts?field_id={target_field.field_id}" if target_field else "/alerts",
        "tag": "krishijal-test-push",
    }
    payload_json = json.dumps(payload, ensure_ascii=False)
    send_impl = sender_fn or _default_webpush_sender

    sent = 0
    failed = 0
    removed_invalid = 0

    for sub in list(subscriptions):
        sub_info = {"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}}
        try:
            send_impl(sub_info, payload_json)
            sent += 1
            sub.last_success_at = now
            sub.failure_count = 0
            sub.last_error = None
            sub.updated_at = now
            db.add(
                NotificationDelivery(
                    id=f"dlv-{uuid.uuid4().hex[:12]}",
                    alert_id=None,
                    farmer_id=farmer.farmer_id,
                    field_id=target_field.field_id if target_field else None,
                    channel="web_push",
                    subscription_id=sub.id,
                    recipient=_mask_endpoint(sub.endpoint),
                    language=lang,
                    title=payload["title"][:255],
                    body=payload["body"],
                    status="sent",
                    provider_status_code=201,
                    created_at=now,
                )
            )
        except Exception as exc:
            code = _extract_status_code(exc)
            err_msg = str(exc)[:400]
            if code in (404, 410):
                removed_invalid += 1
                db.add(
                    NotificationDelivery(
                        id=f"dlv-{uuid.uuid4().hex[:12]}",
                        alert_id=None,
                        farmer_id=farmer.farmer_id,
                        field_id=target_field.field_id if target_field else None,
                        channel="web_push",
                        subscription_id=sub.id,
                        recipient=_mask_endpoint(sub.endpoint),
                        language=lang,
                        title=payload["title"][:255],
                        body=payload["body"],
                        status="expired_removed",
                        provider_status_code=code,
                        error_message=err_msg,
                        created_at=now,
                    )
                )
                db.delete(sub)
            else:
                failed += 1
                sub.failure_count = int(sub.failure_count or 0) + 1
                sub.last_error = err_msg
                sub.updated_at = now
                db.add(
                    NotificationDelivery(
                        id=f"dlv-{uuid.uuid4().hex[:12]}",
                        alert_id=None,
                        farmer_id=farmer.farmer_id,
                        field_id=target_field.field_id if target_field else None,
                        channel="web_push",
                        subscription_id=sub.id,
                        recipient=_mask_endpoint(sub.endpoint),
                        language=lang,
                        title=payload["title"][:255],
                        body=payload["body"],
                        status="failed",
                        provider_status_code=code,
                        error_message=err_msg,
                        created_at=now,
                    )
                )

    db.commit()
    return PushDispatchSummary(
        sent=sent,
        failed=failed,
        removed_invalid=removed_invalid,
        skipped_duplicate=0,
        message=f"Test notification result: {sent} sent, {failed} failed, {removed_invalid} expired removed.",
    )
