from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import logging
import re
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import uuid

from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from twilio.base.exceptions import TwilioRestException
from twilio.http.http_client import TwilioHttpClient
from twilio.request_validator import RequestValidator
from twilio.rest import Client

from app.config import settings
from app.database import SessionLocal
from app.models.alert import Alert
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.notification import NotificationDelivery
from app.schemas.notification import SmsDispatchSummary

logger = logging.getLogger("krishijal.sms")

OTP_EXPIRY_SECONDS = 600
OTP_RESEND_COOLDOWN_SECONDS = 60
OTP_MAX_RESENDS_PER_HOUR = 5
OTP_MAX_VERIFY_ATTEMPTS = 5

PERMANENT_TWILIO_ERROR_CODES = {
    20003,  # Authenticate / Invalid credentials
    20005,  # Account not active
    21211,  # Invalid 'To' Phone Number
    21212,  # Invalid 'From' Phone Number
    21408,  # Permission to send SMS has not been enabled for region
    21606,  # 'From' phone number is not owned / SMS-capable
    21608,  # Unverified destination number on Twilio Trial account
    21610,  # Recipient unsubscribed (STOP)
    21612,  # 'To' number not reachable via route
    21614,  # 'To' number is not a valid mobile number
    30005,  # Unknown destination handset
    30006,  # Landline or unreachable carrier
    30007,  # Carrier violation / filtered
    60200,  # Twilio Verify invalid parameter
}

_SMS_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="krishijal-sms")
_PENDING_FUTURES_LOCK = threading.Lock()
_PENDING_FUTURES: List[Future] = []

_SMS_LOCALE = {
    "en": {
        "brand": "[KrishiJal]",
        "moisture": "Moisture",
        "action": "Action",
        "types": {
            "low_moisture": "Critical Drought Alert",
            "overwatering_risk": "Severe Overwatering Alert",
            "offline_sensor": "Critical Sensor Offline",
            "invalid_sensor": "Critical Invalid Sensor Data",
        },
        "test_body": "[KrishiJal] SMS Alerts Active: Your verified number is connected for critical irrigation alerts.",
    },
    "hi": {
        "brand": "[कृषिजल]",
        "moisture": "नमी",
        "action": "सलाह",
        "types": {
            "low_moisture": "गंभीर सूखा अलर्ट",
            "overwatering_risk": "गंभीर अधिक सिंचाई अलर्ट",
            "offline_sensor": "सेंसर ऑफ़लाइन अलर्ट",
            "invalid_sensor": "अमान्य सेंसर डेटा अलर्ट",
        },
        "test_body": "[कृषिजल] SMS अलर्ट सक्रिय: गंभीर सिंचाई चेतावनी के लिए आपका सत्यापित मोबाइल जुड़ गया है।",
    },
    "kn": {
        "brand": "[ಕೃಷಿಜಲ]",
        "moisture": "ತೇವಾಂಶ",
        "action": "ಕ್ರಮ",
        "types": {
            "low_moisture": "ಗಂಭೀರ ಬರ ಎಚ್ಚರಿಕೆ",
            "overwatering_risk": "ಗಂಭೀರ ಅತಿ ನೀರಾವರಿ ಎಚ್ಚರಿಕೆ",
            "offline_sensor": "ಸೆನ್ಸರ್ ಆಫ್‌ಲೈನ್ ಎಚ್ಚರಿಕೆ",
            "invalid_sensor": "ಅಮಾನ್ಯ ಸೆನ್ಸರ್ ಡೇಟಾ",
        },
        "test_body": "[ಕೃಷಿಜಲ] SMS ಎಚ್ಚರಿಕೆ ಸಕ್ರಿಯ: ತುರ್ತು ನೀರಾವರಿ ಸೂಚನೆಗಳಿಗೆ ನಿಮ್ಮ ಪರಿಶೀಲಿಸಿದ ಸಂಖ್ಯೆ ಸಂಪರ್ಕಗೊಂಡಿದೆ.",
    },
}


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _normalize_lang(lang: Optional[str]) -> str:
    code = (lang or "en").strip().lower()
    if code in ("hi", "kn"):
        return code
    return "en"


def is_twilio_sms_configured() -> bool:
    return bool(
        settings.TWILIO_ACCOUNT_SID.strip()
        and settings.TWILIO_AUTH_TOKEN.strip()
        and settings.TWILIO_PHONE_NUMBER.strip()
    )


def is_twilio_verify_configured() -> bool:
    return bool(
        settings.TWILIO_ACCOUNT_SID.strip()
        and settings.TWILIO_AUTH_TOKEN.strip()
        and settings.TWILIO_VERIFY_SERVICE_SID.strip()
    )


def format_indian_e164(mobile: Optional[str]) -> str:
    """Validate and convert an Indian mobile number to E.164 (+91XXXXXXXXXX)."""
    if not mobile or not str(mobile).strip():
        raise ValueError("Farmer does not have a registered mobile number.")
    digits = re.sub(r"[\s\-\(\)\+]", "", str(mobile).strip())
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if not re.fullmatch(r"[6-9]\d{9}", digits):
        raise ValueError("Mobile number must be a valid 10-digit Indian mobile number (+91[6-9]XXXXXXXXX).")
    return f"+91{digits}"


def mask_phone_number(mobile: Optional[str]) -> Optional[str]:
    if not mobile or not str(mobile).strip():
        return None
    digits = re.sub(r"\D", "", str(mobile))
    if len(digits) < 4:
        return "***"
    last4 = digits[-4:]
    return f"+91******{last4}"


def _sanitize_error_text(raw: Any) -> str:
    text = str(raw or "Twilio request failed")
    for secret in (
        settings.TWILIO_ACCOUNT_SID,
        settings.TWILIO_AUTH_TOKEN,
        settings.TWILIO_VERIFY_SERVICE_SID,
    ):
        sec = (secret or "").strip()
        if sec and sec in text:
            text = text.replace(sec, "[REDACTED]")
    # Redact any 10+ digit phone numbers if accidentally echoed
    text = re.sub(r"\+?\d{10,15}", "[REDACTED_PHONE]", text)
    return text[:400]


def get_twilio_client() -> Client:
    http_client = TwilioHttpClient(timeout=settings.TWILIO_TIMEOUT_SECONDS)
    return Client(
        settings.TWILIO_ACCOUNT_SID.strip(),
        settings.TWILIO_AUTH_TOKEN.strip(),
        http_client=http_client,
    )


def _estimate_sms_segments(body: str) -> int:
    is_ascii = all(ord(ch) < 128 for ch in body)
    if is_ascii:
        return 1 if len(body) <= 160 else (len(body) + 152) // 153
    return 1 if len(body) <= 70 else (len(body) + 66) // 67


def build_sms_body(alert: Alert, farmer: Farmer, language: Optional[str] = None) -> Dict[str, Any]:
    """Compose a concise, Unicode-safe SMS grounded strictly in persisted alert fields."""
    lang = _normalize_lang(language or farmer.preferred_language)
    loc = _SMS_LOCALE.get(lang, _SMS_LOCALE["en"])
    type_label = loc["types"].get(alert.alert_type, alert.title or "Critical Alert")
    field_name = (alert.field_name or alert.field_id or "Field").strip()

    moisture_part = ""
    if alert.current_moisture is not None:
        moisture_part = f" ({loc['moisture']}: {round(float(alert.current_moisture), 1)}%)"

    action_raw = (alert.recommended_action or "").strip()
    action_part = f" {loc['action']}: {action_raw}" if action_raw else ""

    sep = " on " if lang == "en" else " - "
    body = f"{loc['brand']} {type_label}{sep}{field_name}{moisture_part}.{action_part}".strip()

    # Keep SMS compact to reduce multi-segment cost while preserving key info
    max_len = 300 if lang == "en" else 134
    if len(body) > max_len:
        body = body[: max_len - 3].rstrip() + "..."

    return {
        "language": lang,
        "title": f"{loc['brand']} {type_label} - {field_name}"[:250],
        "body": body,
        "segments": _estimate_sms_segments(body),
    }


def is_alert_sms_eligible(alert: Alert) -> bool:
    """Only high-priority critical alerts qualify for SMS dispatch."""
    if (alert.status or "").strip().lower() != "active":
        return False
    atype = (alert.alert_type or "").strip().lower()
    sev = (alert.severity or "").strip().lower()
    if atype == "low_moisture" and sev == "critical":
        return True
    if atype == "overwatering_risk" and sev in ("critical", "high"):
        return True
    if atype in ("offline_sensor", "invalid_sensor") and sev in ("critical", "high"):
        return True
    return False


def send_verification_otp(
    db: Session,
    farmer: Farmer,
    client_factory: Optional[Callable[[], Client]] = None,
) -> Dict[str, Any]:
    if not is_twilio_verify_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Twilio Verify is not configured on the backend (TWILIO_VERIFY_SERVICE_SID / credentials missing).",
        )

    if farmer.mobile_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your mobile number is already verified.",
        )

    try:
        e164 = format_indian_e164(farmer.mobile_number)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    now = datetime.now(timezone.utc)
    last_sent = _ensure_utc(farmer.otp_last_sent_at)
    if last_sent is not None:
        elapsed = (now - last_sent).total_seconds()
        if elapsed < OTP_RESEND_COOLDOWN_SECONDS:
            wait_sec = int(OTP_RESEND_COOLDOWN_SECONDS - elapsed) + 1
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Please wait {wait_sec}s before requesting another OTP.",
            )

    win_start = _ensure_utc(farmer.otp_window_started_at)
    resend_count = int(farmer.otp_resend_count or 0)
    if win_start is None or (now - win_start) > timedelta(hours=1):
        win_start = now
        resend_count = 0

    if resend_count >= OTP_MAX_RESENDS_PER_HOUR:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Hourly OTP limit reached. Please try again after 1 hour.",
        )

    try:
        client = (client_factory or get_twilio_client)()
        client.verify.v2.services(settings.TWILIO_VERIFY_SERVICE_SID.strip()).verifications.create(
            to=e164,
            channel="sms",
        )
    except TwilioRestException as exc:
        code = getattr(exc, "code", None)
        http_status = getattr(exc, "status", None)
        safe_msg = _sanitize_error_text(getattr(exc, "msg", exc))
        logger.warning("Twilio Verify send error (code=%s, status=%s): %s", code, http_status, safe_msg)
        if code == 20003:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Twilio authentication failed. Verify TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN.",
            ) from exc
        if code == 60203 or http_status == 429:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Twilio Verify rate limit exceeded. Please wait before requesting a new code.",
            ) from exc
        if code in (60200, 21211, 21608, 21614):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unable to send OTP to registered number (Twilio error {code}).",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"SMS verification provider error ({code or http_status}).",
        ) from exc
    except Exception as exc:
        logger.warning("Twilio Verify unexpected send error: %s", _sanitize_error_text(exc))
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Timed out or failed reaching Twilio Verify service.",
        ) from exc

    farmer.otp_last_sent_at = now
    farmer.otp_window_started_at = win_start
    farmer.otp_resend_count = resend_count + 1
    farmer.otp_verify_attempts = 0
    db.commit()
    db.refresh(farmer)

    masked = mask_phone_number(e164) or "***"
    return {
        "status": "pending",
        "masked_mobile_number": masked,
        "expires_in_seconds": OTP_EXPIRY_SECONDS,
        "resend_cooldown_seconds": OTP_RESEND_COOLDOWN_SECONDS,
        "resends_remaining": max(0, OTP_MAX_RESENDS_PER_HOUR - int(farmer.otp_resend_count)),
        "message": f"Verification OTP sent via Twilio Verify to {masked}.",
    }


def confirm_verification_otp(
    db: Session,
    farmer: Farmer,
    code: str,
    client_factory: Optional[Callable[[], Client]] = None,
) -> Dict[str, Any]:
    if not is_twilio_verify_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Twilio Verify is not configured on the backend.",
        )

    try:
        e164 = format_indian_e164(farmer.mobile_number)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    now = datetime.now(timezone.utc)
    last_sent = _ensure_utc(farmer.otp_last_sent_at)
    if last_sent is None or (now - last_sent).total_seconds() > OTP_EXPIRY_SECONDS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active OTP or verification code expired (10 minute limit). Please request a new code.",
        )

    attempts = int(farmer.otp_verify_attempts or 0)
    if attempts >= OTP_MAX_VERIFY_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Maximum OTP verification attempts exceeded. Please request a new OTP.",
        )

    try:
        client = (client_factory or get_twilio_client)()
        check = client.verify.v2.services(settings.TWILIO_VERIFY_SERVICE_SID.strip()).verification_checks.create(
            to=e164,
            code=code.strip(),
        )
    except TwilioRestException as exc:
        tcode = getattr(exc, "code", None)
        http_status = getattr(exc, "status", None)
        safe_msg = _sanitize_error_text(getattr(exc, "msg", exc))
        logger.warning("Twilio Verify check error (code=%s, status=%s): %s", tcode, http_status, safe_msg)
        if tcode == 20003:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Twilio authentication failed.",
            ) from exc
        if tcode == 20404:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verification session expired or already used. Please request a new OTP.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"OTP verification failed (Twilio error {tcode or http_status}).",
        ) from exc
    except Exception as exc:
        logger.warning("Twilio Verify check connection failure: %s", _sanitize_error_text(exc))
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Failed to reach Twilio Verify service.",
        ) from exc

    approved = getattr(check, "status", None) == "approved" and bool(getattr(check, "valid", False))
    if not approved:
        farmer.otp_verify_attempts = attempts + 1
        db.commit()
        remaining = max(0, OTP_MAX_VERIFY_ATTEMPTS - int(farmer.otp_verify_attempts))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid verification code. {remaining} attempt(s) remaining.",
        )

    farmer.mobile_verified = True
    farmer.mobile_verified_at = now
    farmer.otp_verify_attempts = 0
    db.commit()
    db.refresh(farmer)

    return {
        "verified": True,
        "mobile_verified": True,
        "mobile_verified_at": farmer.mobile_verified_at,
        "message": "Mobile number verified successfully.",
    }


def _send_twilio_message_with_retry(
    client: Client,
    to_e164: str,
    body: str,
) -> Tuple[Optional[str], Optional[int], Optional[str], Optional[str]]:
    """Returns (sid, http_status, error_code, error_message)."""
    create_kwargs: Dict[str, Any] = {
        "to": to_e164,
        "from_": settings.TWILIO_PHONE_NUMBER.strip(),
        "body": body,
    }
    cb_url = settings.TWILIO_STATUS_CALLBACK_URL.strip()
    if cb_url:
        create_kwargs["status_callback"] = cb_url

    max_attempts = 2
    for attempt in range(1, max_attempts + 1):
        try:
            msg = client.messages.create(**create_kwargs)
            return getattr(msg, "sid", None), 201, None, None
        except TwilioRestException as exc:
            tcode = getattr(exc, "code", None)
            http_status = getattr(exc, "status", None)
            safe_err = _sanitize_error_text(getattr(exc, "msg", exc))
            if tcode in PERMANENT_TWILIO_ERROR_CODES or (http_status is not None and 400 <= int(http_status) < 500 and int(http_status) != 429):
                return None, int(http_status) if http_status else 400, str(tcode) if tcode else None, safe_err
            if attempt < max_attempts:
                time.sleep(0.25)
                continue
            return None, int(http_status) if http_status else 502, str(tcode) if tcode else None, safe_err
        except Exception as exc:
            safe_err = _sanitize_error_text(exc)
            if attempt < max_attempts:
                time.sleep(0.25)
                continue
            return None, 504, "NETWORK_ERROR", safe_err

    return None, 500, "UNKNOWN", "Failed to dispatch SMS"


def dispatch_sms_for_alerts(
    db: Session,
    farmer: Farmer,
    alerts: List[Alert],
    client_factory: Optional[Callable[[], Client]] = None,
) -> SmsDispatchSummary:
    eligible_alerts = [a for a in alerts if is_alert_sms_eligible(a)]
    if not eligible_alerts:
        return SmsDispatchSummary(
            attempted=0,
            accepted=0,
            failed=0,
            skipped_duplicate=0,
            skipped_ineligible=len(alerts),
            message="No critical alerts eligible for SMS.",
        )

    if not farmer.sms_notifications_enabled:
        return SmsDispatchSummary(
            attempted=0,
            accepted=0,
            failed=0,
            skipped_duplicate=0,
            skipped_ineligible=len(eligible_alerts),
            message="SMS notifications are disabled in farmer preferences.",
        )

    if not farmer.mobile_verified:
        return SmsDispatchSummary(
            attempted=0,
            accepted=0,
            failed=0,
            skipped_duplicate=0,
            skipped_ineligible=len(eligible_alerts),
            message="Farmer mobile number is not verified.",
        )

    try:
        e164 = format_indian_e164(farmer.mobile_number)
    except ValueError as exc:
        return SmsDispatchSummary(
            attempted=0,
            accepted=0,
            failed=0,
            skipped_duplicate=0,
            skipped_ineligible=len(eligible_alerts),
            message=str(exc),
        )

    if not is_twilio_sms_configured():
        logger.warning("SMS dispatch skipped: Twilio SMS credentials are not configured.")
        return SmsDispatchSummary(
            attempted=0,
            accepted=0,
            failed=0,
            skipped_duplicate=0,
            skipped_ineligible=len(eligible_alerts),
            message="Twilio SMS credentials are not configured.",
        )

    client = (client_factory or get_twilio_client)()
    masked_to = mask_phone_number(e164)
    lang = _normalize_lang(farmer.preferred_language)

    attempted = 0
    accepted = 0
    failed = 0
    skipped_duplicate = 0

    for alert in eligible_alerts:
        # Strict per-alert idempotency (prevent duplicate SMS across retries or re-triggers)
        existing_delivery = (
            db.query(NotificationDelivery)
            .filter(
                NotificationDelivery.alert_id == alert.id,
                NotificationDelivery.channel == "sms",
                NotificationDelivery.status.in_(["attempted", "accepted", "delivered", "sent"]),
            )
            .first()
        )
        if existing_delivery is not None:
            skipped_duplicate += 1
            continue

        composed = build_sms_body(alert, farmer, language=lang)
        now = datetime.now(timezone.utc)
        delivery = NotificationDelivery(
            id=f"dlv-{uuid.uuid4().hex[:12]}",
            alert_id=alert.id,
            farmer_id=farmer.farmer_id,
            field_id=alert.field_id,
            channel="sms",
            subscription_id=None,
            recipient=masked_to,
            language=composed["language"],
            title=composed["title"],
            body=composed["body"],
            status="attempted",
            created_at=now,
            updated_at=now,
        )
        db.add(delivery)
        db.commit()
        db.refresh(delivery)
        attempted += 1

        sid, http_code, err_code, err_msg = _send_twilio_message_with_retry(
            client,
            e164,
            composed["body"],
        )
        finish_now = datetime.now(timezone.utc)
        delivery.updated_at = finish_now
        delivery.provider_status_code = http_code

        if sid:
            accepted += 1
            delivery.status = "accepted"
            delivery.provider_message_sid = sid
            delivery.provider_error_code = None
            delivery.error_message = None
        else:
            failed += 1
            delivery.status = "failed"
            delivery.provider_error_code = err_code
            delivery.error_message = err_msg
            logger.warning(
                "Twilio SMS send failed (farmer=%s, alert=%s, code=%s): %s",
                farmer.farmer_id,
                alert.id,
                err_code,
                err_msg,
            )

        db.commit()

    return SmsDispatchSummary(
        attempted=attempted,
        accepted=accepted,
        failed=failed,
        skipped_duplicate=skipped_duplicate,
        skipped_ineligible=max(0, len(alerts) - len(eligible_alerts)),
        message=f"SMS dispatch summary: {accepted} accepted, {failed} failed, {skipped_duplicate} duplicate skipped.",
    )


def _background_sms_worker(farmer_id: str, alert_ids: List[str]) -> None:
    db = SessionLocal()
    try:
        farmer = db.query(Farmer).filter(Farmer.farmer_id == farmer_id).first()
        if not farmer or not alert_ids:
            return
        alerts = db.query(Alert).filter(Alert.id.in_(alert_ids), Alert.farmer_id == farmer_id).all()
        if alerts:
            dispatch_sms_for_alerts(db, farmer, alerts)
    except Exception as exc:
        logger.warning("Background SMS worker error (farmer=%s): %s", farmer_id, _sanitize_error_text(exc))
    finally:
        db.close()


def dispatch_sms_for_alerts_async(farmer_id: str, alert_ids: List[str]) -> Optional[Future]:
    if not alert_ids:
        return None
    fut = _SMS_EXECUTOR.submit(_background_sms_worker, farmer_id, list(alert_ids))
    with _PENDING_FUTURES_LOCK:
        _PENDING_FUTURES[:] = [f for f in _PENDING_FUTURES if not f.done()]
        _PENDING_FUTURES.append(fut)
    return fut


def wait_for_pending_sms(timeout: float = 5.0) -> None:
    with _PENDING_FUTURES_LOCK:
        pending = list(_PENDING_FUTURES)
    for fut in pending:
        try:
            fut.result(timeout=timeout)
        except Exception:
            pass


def dispatch_test_sms(
    db: Session,
    farmer: Farmer,
    field_id: Optional[str] = None,
    client_factory: Optional[Callable[[], Client]] = None,
) -> SmsDispatchSummary:
    if not farmer.sms_notifications_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enable SMS notifications before sending a test SMS.",
        )
    if not farmer.mobile_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verify your mobile number via OTP before sending SMS notifications.",
        )
    if not is_twilio_sms_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Twilio SMS credentials are not configured on the backend.",
        )

    target_field = None
    if field_id:
        target_field = db.query(Field).filter(Field.field_id == field_id.strip()).first()
        if not target_field:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Field '{field_id}' not found.")
        if target_field.farmer_id != farmer.farmer_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: You do not own this field.")

    try:
        e164 = format_indian_e164(farmer.mobile_number)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    lang = _normalize_lang(farmer.preferred_language)
    loc = _SMS_LOCALE.get(lang, _SMS_LOCALE["en"])
    body_text = loc["test_body"] + (f" ({target_field.field_name})" if target_field else "")
    masked_to = mask_phone_number(e164)
    now = datetime.now(timezone.utc)

    delivery = NotificationDelivery(
        id=f"dlv-{uuid.uuid4().hex[:12]}",
        alert_id=None,
        farmer_id=farmer.farmer_id,
        field_id=target_field.field_id if target_field else None,
        channel="sms",
        subscription_id=None,
        recipient=masked_to,
        language=lang,
        title=f"{loc['brand']} Test SMS",
        body=body_text,
        status="attempted",
        created_at=now,
        updated_at=now,
    )
    db.add(delivery)
    db.commit()
    db.refresh(delivery)

    client = (client_factory or get_twilio_client)()
    sid, http_code, err_code, err_msg = _send_twilio_message_with_retry(client, e164, body_text)
    delivery.updated_at = datetime.now(timezone.utc)
    delivery.provider_status_code = http_code
    if sid:
        delivery.status = "accepted"
        delivery.provider_message_sid = sid
        delivery.provider_error_code = None
        delivery.error_message = None
        db.commit()
        return SmsDispatchSummary(
            attempted=1,
            accepted=1,
            failed=0,
            skipped_duplicate=0,
            skipped_ineligible=0,
            message=f"Test SMS accepted by Twilio for delivery to {masked_to}.",
        )

    delivery.status = "failed"
    delivery.provider_error_code = err_code
    delivery.error_message = err_msg
    db.commit()
    return SmsDispatchSummary(
        attempted=1,
        accepted=0,
        failed=1,
        skipped_duplicate=0,
        skipped_ineligible=0,
        message=f"Twilio SMS failed ({err_code or http_code}): {err_msg}",
    )


def validate_twilio_webhook_signature(url: str, params: Dict[str, Any], signature: str) -> bool:
    auth_token = settings.TWILIO_AUTH_TOKEN.strip()
    if not auth_token:
        return True
    validator = RequestValidator(auth_token)
    return bool(validator.validate(url, params, signature or ""))


def process_twilio_status_callback(
    db: Session,
    message_sid: str,
    message_status: str,
    error_code: Optional[str] = None,
    error_message: Optional[str] = None,
) -> Dict[str, Any]:
    clean_sid = (message_sid or "").strip()
    if not clean_sid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing MessageSid.")

    row = (
        db.query(NotificationDelivery)
        .filter(
            NotificationDelivery.provider_message_sid == clean_sid,
            NotificationDelivery.channel == "sms",
        )
        .first()
    )
    if not row:
        return {"status": "ignored", "reason": "unknown_message_sid"}

    raw_status = (message_status or "").strip().lower()
    if raw_status == "delivered":
        mapped = "delivered"
    elif raw_status == "undelivered":
        mapped = "undelivered"
    elif raw_status in ("failed", "canceled"):
        mapped = "failed"
    elif raw_status in ("queued", "sending", "sent", "accepted"):
        mapped = "accepted"
    else:
        mapped = raw_status or row.status

    row.status = mapped
    if error_code:
        row.provider_error_code = str(error_code).strip()[:32]
    if error_message:
        row.error_message = _sanitize_error_text(error_message)
    row.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": "updated", "delivery_id": row.id, "delivery_status": row.status}
