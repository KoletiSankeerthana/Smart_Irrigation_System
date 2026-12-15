"""Stage 16 Telegram Bot Notification & Interactive Command Service.

Implements:
1. Secure Telegram Bot API HTTP client with timeout, rate-limit handling, and token redaction.
2. Cryptographically random, short-lived, single-use deep-link tokens (/start <token>) with
   constant-time webhook secret verification, chat-uniqueness enforcement, and unlinking.
3. Granular category preferences, alert/schedule/valve multilingual formatting (EN/HI/KN),
   and NotificationDelivery deduplication.
4. Farmer-scoped bot commands: /start, /help, /status, /alerts, /schedule, /unlink.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import html
import json
import logging
import re
import secrets
import time
from typing import Any, Dict, List, Optional, Tuple
import uuid

from fastapi import HTTPException, status
import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models.alert import Alert
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import IrrigationScheduleRecord, ValveCommandRecord
from app.models.notification import NotificationDelivery, TelegramLinkToken
from app.models.sensor import Sensor, SensorReading
from app.schemas.notification import (
    TelegramCategoryPreferences,
    TelegramDispatchSummary,
)
from app.services.sensor_service import classify_sensor_effective_status

logger = logging.getLogger("krishijal.telegram")

_BOT_TOKEN_RE = re.compile(r"bot\d+:[A-Za-z0-9_-]+", re.IGNORECASE)
_BEARER_RE = re.compile(r"(Bearer\s+\S+|postgresql://\S+)", re.IGNORECASE)

_TG_I18N: Dict[str, Dict[str, Any]] = {
    "en": {
        "brand": "KrishiJal Smart Irrigation",
        "linked_ok": "Telegram account linked to KrishiJal ({farmer})! You will receive field alerts and can check /status, /alerts, /schedule, or /help.",
        "link_invalid": "Invalid, expired, or already used linking token. Generate a fresh Connect Telegram link from KrishiJal Settings.",
        "link_conflict": "This Telegram chat is already linked to another KrishiJal farmer account. Run /unlink there first before connecting a new account.",
        "unlinked_notice": "This Telegram chat is not linked to any KrishiJal account. Open KrishiJal Settings -> Telegram Notifications -> Connect Telegram to link securely.",
        "unlinked_ok": "Your Telegram chat has been disconnected from KrishiJal. You can reconnect anytime from Settings.",
        "help_text": (
            "KrishiJal Bot Commands:\n"
            "/start - Connect your KrishiJal farmer account\n"
            "/status - View your fields & sensor status\n"
            "/alerts - View active field alerts\n"
            "/schedule - View upcoming irrigation schedules\n"
            "/unlink - Disconnect this Telegram chat\n"
            "/help - Show this help message"
        ),
        "unknown_cmd": "Unknown command. Send /help to see supported KrishiJal commands.",
        "no_fields": "No registered fields found for your account.",
        "no_alerts": "No active alerts right now. Your fields look clear.",
        "no_schedules": "No upcoming irrigation schedules logged yet.",
        "status_header": "KrishiJal Field & System Status ({farmer}):",
        "alerts_header": "Active Alerts ({farmer}):",
        "schedule_header": "Upcoming Irrigation Schedules ({farmer}):",
        "test_title": "Telegram Notification Connected",
        "test_body": "Your KrishiJal account ({farmer}) is ready to receive field alerts, schedule updates, and valve notifications via Telegram.",
        "field": "Field",
        "severity": "Severity",
        "action": "Action",
        "time": "Time (UTC)",
        "moisture": "Moisture",
        "sev_map": {"critical": "Critical", "high": "High", "medium": "Medium", "low": "Low"},
    },
    "hi": {
        "brand": "कृषिजल स्मार्ट सिंचाई",
        "linked_ok": "आपका टेलीग्राम खाता कृषिजल ({farmer}) से जुड़ गया है! अब आप खेत अलर्ट प्राप्त कर सकते हैं और /status, /alerts, /schedule या /help चला सकते हैं।",
        "link_invalid": "यह लिंकिंग टोकन अमान्य, समाप्त या पहले ही उपयोग हो चुका है। कृपया कृषिजल सेटिंग्स से नया लिंक बनाएं।",
        "link_conflict": "यह टेलीग्राम चैट पहले से दूसरे कृषिजल किसान खाते से जुड़ी है। नया खाता जोड़ने से पहले /unlink चलाएं।",
        "unlinked_notice": "यह टेलीग्राम चैट किसी कृषिजल खाते से जुड़ी नहीं है। कृपया कृषिजल सेटिंग्स -> टेलीग्राम सूचनाएं -> Connect Telegram से जोड़ें।",
        "unlinked_ok": "आपकी टेलीग्राम चैट कृषिजल से अलग कर दी गई है। आप सेटिंग्स से कभी भी पुनः जोड़ सकते हैं।",
        "help_text": (
            "कृषिजल बॉट कमांड्स:\n"
            "/start - अपना कृषिजल किसान खाता जोड़ें\n"
            "/status - खेत और सेंसर की स्थिति देखें\n"
            "/alerts - सक्रिय अलर्ट देखें\n"
            "/schedule - आगामी सिंचाई कार्यक्रम देखें\n"
            "/unlink - टेलीग्राम खाता अलग करें\n"
            "/help - सहायता सूची देखें"
        ),
        "unknown_cmd": "अमान्य कमांड। उपलब्ध कमांड देखने के लिए /help भेजें।",
        "no_fields": "आपके खाते में कोई पंजीकृत खेत नहीं मिला।",
        "no_alerts": "अभी कोई सक्रिय अलर्ट नहीं है।",
        "no_schedules": "अभी कोई आगामी सिंचाई कार्यक्रम दर्ज नहीं है।",
        "status_header": "कृषिजल खेत और सिस्टम स्थिति ({farmer}):",
        "alerts_header": "सक्रिय अलर्ट ({farmer}):",
        "schedule_header": "आगामी सिंचाई कार्यक्रम ({farmer}):",
        "test_title": "टेलीग्राम सूचना परीक्षण सफल",
        "test_body": "आपका कृषिजल खाता ({farmer}) अब टेलीग्राम पर खेत अलर्ट, सिंचाई कार्यक्रम और वाल्व अपडेट प्राप्त करने के लिए तैयार है।",
        "field": "खेत",
        "severity": "गंभीरता",
        "action": "कार्रवाई",
        "time": "समय (UTC)",
        "moisture": "नमी",
        "sev_map": {"critical": "गंभीर", "high": "उच्च", "medium": "मध्यम", "low": "कम"},
    },
    "kn": {
        "brand": "ಕೃಷಿಜಲ ಸ್ಮಾರ್ಟ್ ನೀರಾವರಿ",
        "linked_ok": "ನಿಮ್ಮ ಟೆಲಿಗ್ರಾಮ್ ಖಾತೆ ಕೃಷಿಜಲ ({farmer}) ಗೆ ಸಂಪರ್ಕಗೊಂಡಿದೆ! ನೀವು ಈಗ ಎಚ್ಚರಿಕೆಗಳನ್ನು ಪಡೆಯಬಹುದು ಮತ್ತು /status, /alerts, /schedule ಅಥವಾ /help ಬಳಸಬಹುದು.",
        "link_invalid": "ಈ ಲಿಂಕಿಂಗ್ ಟೋಕನ್ ಅಮಾನ್ಯವಾಗಿದೆ, ಅವಧಿ ಮೀರಿದೆ ಅಥವಾ ಈಗಾಗಲೇ ಬಳಸಲಾಗಿದೆ. ದಯವಿಟ್ಟು ಸೆಟ್ಟಿಂಗ್‌ಗಳಿಂದ ಹೊಸ ಲಿಂಕ್ ರಚಿಸಿ.",
        "link_conflict": "ಈ ಟೆಲಿಗ್ರಾಮ್ ಚಾಟ್ ಈಗಾಗಲೇ ಬೇರೊಂದು ಕೃಷಿಜಲ ರೈತ ಖಾತೆಗೆ ಸಂಪರ್ಕಗೊಂಡಿದೆ. ಮೊದಲು /unlink ಮಾಡಿ.",
        "unlinked_notice": "ಈ ಟೆಲಿಗ್ರಾಮ್ ಚಾಟ್ ಯಾವುದೇ ಕೃಷಿಜಲ ಖಾತೆಗೆ ಸಂಪರ್ಕಗೊಂಡಿಲ್ಲ. ಕೃಷಿಜಲ ಸೆಟ್ಟಿಂಗ್‌ಗಳು -> ಟೆಲಿಗ್ರಾಮ್ ಮೂಲಕ ಸಂಪರ್ಕಿಸಿ.",
        "unlinked_ok": "ನಿಮ್ಮ ಟೆಲಿಗ್ರಾಮ್ ಚಾಟ್ ಕೃಷಿಜಲದಿಂದ ಸಂಪರ್ಕ ಕಡಿತಗೊಂಡಿದೆ. ನೀವು ಯಾವಾಗ ಬೇಕಾದರೂ ಸೆಟ್ಟಿಂಗ್‌ಗಳಿಂದ ಮರುಸಂಪರ್ಕಿಸಬಹುದು.",
        "help_text": (
            "ಕೃಷಿಜಲ ಬಾಟ್ ಕಮಾಂಡ್‌ಗಳು:\n"
            "/start - ನಿಮ್ಮ ಕೃಷಿಜಲ ಖಾತೆಯನ್ನು ಸಂಪರ್ಕಿಸಿ\n"
            "/status - ಜಮೀನು ಮತ್ತು ಸೆನ್ಸರ್ ಸ್ಥಿತಿ ನೋಡಿ\n"
            "/alerts - ಸಕ್ರಿಯ ಎಚ್ಚರಿಕೆಗಳನ್ನು ನೋಡಿ\n"
            "/schedule - ಮುಂದಿನ ನೀರಾವರಿ ವೇಳಾಪಟ್ಟಿ ನೋಡಿ\n"
            "/unlink - ಟೆಲಿಗ್ರಾಮ್ ಸಂಪರ್ಕ ಕಡಿತಗೊಳಿಸಿ\n"
            "/help - ಸಹಾಯ ಸಂದೇಶ ತೋರಿಸಿ"
        ),
        "unknown_cmd": "ತಿಳಿಯದ ಕಮಾಂಡ್. ಬೆಂಬಲಿತ ಕಮಾಂಡ್‌ಗಳಿಗಾಗಿ /help ಕಳುಹಿಸಿ.",
        "no_fields": "ನಿಮ್ಮ ಖಾತೆಯಲ್ಲಿ ಯಾವುದೇ ನೋಂದಾಯಿತ ಜಮೀನು ಕಂಡುಬಂದಿಲ್ಲ.",
        "no_alerts": "ಪ್ರಸ್ತುತ ಯಾವುದೇ ಸಕ್ರಿಯ ಎಚ್ಚರಿಕೆಗಳಿಲ್ಲ.",
        "no_schedules": "ಮುಂದಿನ ನೀರಾವರಿ ವೇಳಾಪಟ್ಟಿ ದಾಖಲಾಗಿಲ್ಲ.",
        "status_header": "ಕೃಷಿಜಲ ಜಮೀನು ಮತ್ತು ಸಿಸ್ಟಮ್ ಸ್ಥಿತಿ ({farmer}):",
        "alerts_header": "ಸಕ್ರಿಯ ಎಚ್ಚರಿಕೆಗಳು ({farmer}):",
        "schedule_header": "ಮುಂದಿನ ನೀರಾವರಿ ವೇಳಾಪಟ್ಟಿ ({farmer}):",
        "test_title": "ಟೆಲಿಗ್ರಾಮ್ ಸೂಚನೆ ಸಂಪರ್ಕಗೊಂಡಿದೆ",
        "test_body": "ನಿಮ್ಮ ಕೃಷಿಜಲ ಖಾತೆ ({farmer}) ಈಗ ಟೆಲಿಗ್ರಾಮ್ ಮೂಲಕ ಎಚ್ಚರಿಕೆಗಳು ಮತ್ತು ವಾಲ್ವ್ ನವೀಕರಣಗಳನ್ನು ಪಡೆಯಲು ಸಿದ್ಧವಾಗಿದೆ.",
        "field": "ಜಮೀನು",
        "severity": "ತೀವ್ರತೆ",
        "action": "ಕ್ರಮ",
        "time": "ಸಮಯ (UTC)",
        "moisture": "ತೇವಾಂಶ",
        "sev_map": {"critical": "ಗಂಭೀರ", "high": "ಹೆಚ್ಚು", "medium": "ಮಧ್ಯಮ", "low": "ಕಡಿಮೆ"},
    },
}


def _normalize_lang(lang: Optional[str]) -> str:
    clean = (lang or "en").strip().lower()
    return clean if clean in ("en", "hi", "kn") else "en"


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _sanitize_error(exc: Any) -> str:
    raw = str(exc)
    cleaned = _BOT_TOKEN_RE.sub("bot***", raw)
    cleaned = _BEARER_RE.sub("[REDACTED]", cleaned)
    return cleaned[:240]


def mask_chat_id(chat_id: Optional[str]) -> Optional[str]:
    clean = (chat_id or "").strip()
    if not clean:
        return None
    if len(clean) <= 4:
        return "*" * len(clean)
    return ("*" * max(3, len(clean) - 4)) + clean[-4:]


def hash_link_token(raw_token: str) -> str:
    return hashlib.sha256((raw_token or "").strip().encode("utf-8")).hexdigest()


def validate_telegram_config() -> Tuple[bool, Optional[str]]:
    token = (settings.TELEGRAM_BOT_TOKEN or "").strip()
    if not token or token == "your_telegram_bot_token_here" or ":" not in token:
        return False, "TELEGRAM_BOT_TOKEN is not configured on the backend."
    return True, None


def validate_telegram_webhook_secret(received_secret: Optional[str]) -> bool:
    """Verify X-Telegram-Bot-Api-Secret-Token using constant-time comparison (fail-closed)."""
    expected = (settings.TELEGRAM_WEBHOOK_SECRET or "").strip()
    if not expected or expected == "your_random_webhook_secret_here":
        return False
    if not received_secret:
        return False
    return hmac.compare_digest(received_secret.strip(), expected)


def post_telegram_api(method: str, payload: Optional[Dict[str, Any]] = None) -> httpx.Response:
    """Execute official Telegram Bot API request without logging secrets."""
    token = (settings.TELEGRAM_BOT_TOKEN or "").strip()
    base = (settings.TELEGRAM_API_BASE_URL or "https://api.telegram.org").rstrip("/")
    url = f"{base}/bot{token}/{method}"
    timeout = max(2.0, float(settings.TELEGRAM_TIMEOUT_SECONDS or 10.0))
    return httpx.post(url, json=payload or {}, timeout=timeout)


def _send_telegram_with_retry(
    chat_id: str,
    text: str,
    parse_mode: Optional[str] = "HTML",
    sender_fn: Optional[Any] = None,
) -> Tuple[bool, Optional[int], Optional[str], int, Optional[str]]:
    """Send message to Telegram chat with bounded 429 rate-limit and 5xx retries.

    Returns (ok, status_code, message_id, attempts, safe_error_msg).
    """
    call_fn = sender_fn or post_telegram_api
    payload: Dict[str, Any] = {
        "chat_id": str(chat_id),
        "text": text[:4000],
        "disable_web_page_preview": True,
    }
    if parse_mode:
        payload["parse_mode"] = parse_mode

    attempts = 0
    last_code: Optional[int] = None
    last_err: Optional[str] = None
    max_attempts = 3

    while attempts < max_attempts:
        attempts += 1
        try:
            resp = call_fn("sendMessage", payload)
            last_code = int(getattr(resp, "status_code", 0) or 0)
            body: Dict[str, Any] = {}
            try:
                body = resp.json() if hasattr(resp, "json") else {}
            except Exception:
                body = {}

            if 200 <= last_code < 300 and body.get("ok", True):
                msg_obj = body.get("result") or {}
                msg_id = str(msg_obj.get("message_id")) if msg_obj.get("message_id") is not None else None
                return True, last_code, msg_id, attempts, None

            desc = body.get("description") or f"Telegram API HTTP {last_code}"
            last_err = _sanitize_error(desc)

            if last_code == 429 and attempts < max_attempts:
                retry_after = float((body.get("parameters") or {}).get("retry_after") or 0.5)
                time.sleep(min(max(0.05, retry_after), 1.5))
                continue
            if last_code >= 500 and attempts < max_attempts:
                time.sleep(0.25 * attempts)
                continue
            return False, last_code, None, attempts, last_err
        except Exception as exc:
            last_err = _sanitize_error(exc)
            if attempts < max_attempts:
                time.sleep(0.2 * attempts)
                continue
            return False, last_code, None, attempts, last_err

    return False, last_code, None, attempts, last_err


def check_telegram_health(live_probe: bool = False) -> Dict[str, Any]:
    ok, issue = validate_telegram_config()
    webhook_ok = bool((settings.TELEGRAM_WEBHOOK_SECRET or "").strip()) and settings.TELEGRAM_WEBHOOK_SECRET != "your_random_webhook_secret_here"
    bot_user = (settings.TELEGRAM_BOT_USERNAME or "").strip() or None
    reachable: Optional[bool] = None
    if ok and live_probe:
        try:
            resp = post_telegram_api("getMe", {})
            data = resp.json() if resp.status_code == 200 else {}
            reachable = bool(resp.status_code == 200 and data.get("ok"))
            if reachable and not bot_user:
                bot_user = (data.get("result") or {}).get("username")
        except Exception:
            reachable = False
    return {
        "configured": ok,
        "bot_reachable": reachable,
        "bot_username": bot_user,
        "webhook_configured": webhook_ok,
        "configuration_issue": issue,
    }


def get_telegram_category_prefs(farmer: Farmer) -> TelegramCategoryPreferences:
    raw = getattr(farmer, "telegram_category_prefs_json", None)
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return TelegramCategoryPreferences(**parsed)
        except Exception:
            pass
    return TelegramCategoryPreferences()


def set_telegram_category_prefs(farmer: Farmer, prefs: TelegramCategoryPreferences) -> None:
    farmer.telegram_category_prefs_json = json.dumps(prefs.model_dump())


def create_telegram_link_token(db: Session, farmer: Farmer) -> Dict[str, Any]:
    """Generate a single-use, cryptographically secure 256-bit deep-link token."""
    ok, issue = validate_telegram_config()
    ttl_mins = max(2, min(30, int(getattr(settings, "TELEGRAM_LINK_TOKEN_TTL_MINUTES", 10) or 10)))
    now_utc = datetime.now(timezone.utc)
    expires_at = now_utc + timedelta(minutes=ttl_mins)

    # Expire previous unconsumed tokens for this farmer so only latest deep-link works cleanly
    unconsumed = (
        db.query(TelegramLinkToken)
        .filter(
            TelegramLinkToken.farmer_id == farmer.farmer_id,
            TelegramLinkToken.consumed_at.is_(None),
        )
        .all()
    )
    for row in unconsumed:
        row.consumed_at = now_utc

    raw_token = secrets.token_urlsafe(32)
    token_row = TelegramLinkToken(
        id=str(uuid.uuid4()),
        farmer_id=farmer.farmer_id,
        token_hash=hash_link_token(raw_token),
        expires_at=expires_at,
        created_at=now_utc,
    )
    db.add(token_row)
    db.commit()

    bot_user = (settings.TELEGRAM_BOT_USERNAME or "").strip().lstrip("@")
    deep_link = f"https://t.me/{bot_user}?start={raw_token}" if bot_user else None

    return {
        "bot_configured": ok,
        "bot_username": bot_user or None,
        "deep_link_url": deep_link,
        "expires_at": expires_at,
        "expires_in_seconds": ttl_mins * 60,
        "message": (
            "Open the Telegram bot link and tap Start to verify and connect your account."
            if ok
            else (issue or "Telegram bot token not configured; link token created for verification.")
        ),
    }


def unlink_farmer_telegram(db: Session, farmer: Farmer) -> None:
    farmer.telegram_chat_id = None
    farmer.telegram_username = None
    farmer.telegram_linked_at = None
    farmer.telegram_notifications_enabled = False
    db.commit()
    db.refresh(farmer)


def process_telegram_start_link(
    db: Session,
    raw_token: str,
    chat_id: str,
    username: Optional[str] = None,
) -> Tuple[bool, str, Optional[Farmer]]:
    """Consume a single-use deep-link token and bind chat_id uniquely to the farmer."""
    clean_chat = str(chat_id).strip()
    now_utc = datetime.now(timezone.utc)
    token_row = (
        db.query(TelegramLinkToken)
        .filter(TelegramLinkToken.token_hash == hash_link_token(raw_token))
        .first()
    )
    if not token_row or token_row.consumed_at is not None or _ensure_utc(token_row.expires_at) < now_utc:
        return False, _TG_I18N["en"]["link_invalid"], None

    farmer = db.query(Farmer).filter(Farmer.farmer_id == token_row.farmer_id).first()
    if not farmer:
        return False, _TG_I18N["en"]["link_invalid"], None

    lang = _normalize_lang(farmer.preferred_language)
    loc = _TG_I18N[lang]

    # Prevent same Telegram chat from being bound simultaneously to multiple farmer accounts
    existing_owner = (
        db.query(Farmer)
        .filter(
            Farmer.telegram_chat_id == clean_chat,
            Farmer.farmer_id != farmer.farmer_id,
        )
        .first()
    )
    if existing_owner:
        return False, loc["link_conflict"], None

    token_row.consumed_at = now_utc
    token_row.consumed_chat_id = clean_chat
    farmer.telegram_chat_id = clean_chat
    farmer.telegram_username = (username or "").strip()[:95] or None
    farmer.telegram_linked_at = now_utc
    farmer.telegram_notifications_enabled = True
    db.commit()
    db.refresh(farmer)

    return True, loc["linked_ok"].format(farmer=farmer.farmer_name), farmer


def map_alert_to_telegram_category(alert: Alert) -> str:
    atype = (getattr(alert, "alert_type", "") or "").lower()
    cat = (getattr(alert, "category", "") or "").lower()
    if "low_moisture" in atype:
        return "critical_moisture"
    if "weather_heat" in atype or "drought" in cat:
        return "drought_warning"
    if "weather_rain" in atype or "rain_postpon" in atype:
        return "rain_postponements"
    if atype in ("valve_failed", "valve_timeout", "valve_emergency_stop"):
        return "valve_failures_estop"
    if atype in ("valve_completed", "valve_started", "irrigation_running", "irrigation_stopped"):
        return "valve_execution"
    if atype in ("offline_sensor", "stale_sensor", "missing_sensor", "invalid_sensor", "valve_device_offline"):
        return "sensor_offline"
    if "schedule" in atype and "urgent" not in atype:
        return "upcoming_schedules"
    if "irrigation" in cat or "ml_" in atype or "urgent_irrigation_schedule" in atype:
        return "irrigation_recommendations"
    return "system_alerts"


def _format_alert_telegram_message(alert: Alert, farmer: Farmer, field: Optional[Field]) -> Tuple[str, str]:
    lang = _normalize_lang(farmer.preferred_language)
    loc = _TG_I18N[lang]
    sev_raw = (alert.severity or "medium").lower()
    sev_lbl = loc["sev_map"].get(sev_raw, sev_raw.upper())
    field_lbl = alert.field_name or (field.field_name if field else None) or "N/A"
    ts = (_ensure_utc(alert.created_at) or datetime.now(timezone.utc)).strftime("%Y-%m-%d %H:%M UTC")

    lines = [
        f"<b>[{html.escape(loc['brand'])}] {html.escape(alert.title)}</b>",
        f"• <b>{html.escape(loc['field'])}:</b> {html.escape(field_lbl)}",
        f"• <b>{html.escape(loc['severity'])}:</b> {html.escape(sev_lbl)}",
    ]
    if alert.current_moisture is not None:
        lines.append(f"• <b>{html.escape(loc['moisture'])}:</b> {alert.current_moisture:.1f}%")
    lines.append(f"• <b>{html.escape(loc['time'])}:</b> {html.escape(ts)}")
    lines.append("")
    lines.append(html.escape(alert.message or ""))
    if alert.recommended_action:
        lines.append("")
        lines.append(f"<b>{html.escape(loc['action'])}:</b> {html.escape(alert.recommended_action)}")

    return alert.title[:250], "\n".join(lines)


def dispatch_telegram_for_alerts(
    db: Session,
    farmer: Farmer,
    alerts: List[Alert],
    sender_fn: Optional[Any] = None,
) -> TelegramDispatchSummary:
    """Dispatch deduplicated Telegram notifications for eligible alerts."""
    if not alerts:
        return TelegramDispatchSummary(
            attempted=0, sent=0, failed=0, skipped_duplicate=0, skipped_unlinked_or_disabled=0,
            message="No alerts to send.",
        )

    cfg_ok, cfg_issue = validate_telegram_config()
    if not cfg_ok:
        return TelegramDispatchSummary(
            attempted=0, sent=0, failed=0, skipped_duplicate=0, skipped_unlinked_or_disabled=len(alerts),
            message=cfg_issue or "Telegram bot is not configured.",
        )

    chat_id = (getattr(farmer, "telegram_chat_id", None) or "").strip()
    if not chat_id or not bool(getattr(farmer, "telegram_notifications_enabled", False)):
        return TelegramDispatchSummary(
            attempted=0, sent=0, failed=0, skipped_duplicate=0, skipped_unlinked_or_disabled=len(alerts),
            message="Telegram is unlinked or disabled for this farmer.",
        )

    prefs = get_telegram_category_prefs(farmer)
    lang = _normalize_lang(farmer.preferred_language)
    attempted = 0
    sent = 0
    failed = 0
    skipped_dup = 0
    skipped_pref = 0
    now_utc = datetime.now(timezone.utc)

    for alert in alerts:
        cat_key = map_alert_to_telegram_category(alert)
        if not bool(getattr(prefs, cat_key, True)):
            skipped_pref += 1
            continue

        existing = (
            db.query(NotificationDelivery)
            .filter(
                NotificationDelivery.farmer_id == farmer.farmer_id,
                NotificationDelivery.channel == "telegram",
                NotificationDelivery.alert_id == alert.id,
                NotificationDelivery.status == "sent",
            )
            .first()
        )
        if existing:
            skipped_dup += 1
            continue

        field = db.query(Field).filter(Field.field_id == alert.field_id).first() if alert.field_id else None
        title, body = _format_alert_telegram_message(alert, farmer, field)
        attempted += 1

        ok, code, msg_id, attempts, err_msg = _send_telegram_with_retry(
            chat_id=chat_id, text=body, parse_mode="HTML", sender_fn=sender_fn
        )

        delivery = NotificationDelivery(
            id=str(uuid.uuid4()),
            alert_id=alert.id,
            farmer_id=farmer.farmer_id,
            field_id=alert.field_id,
            channel="telegram",
            notification_type=cat_key,
            event_ref=f"alert:{alert.id}",
            recipient=mask_chat_id(chat_id),
            language=lang,
            title=title,
            body=body,
            status="sent" if ok else "failed",
            attempt_count=attempts,
            provider_status_code=code,
            provider_message_sid=msg_id,
            error_message=err_msg,
            last_attempt_at=now_utc,
        )
        db.add(delivery)
        if ok:
            sent += 1
        else:
            failed += 1

    db.commit()
    return TelegramDispatchSummary(
        attempted=attempted,
        sent=sent,
        failed=failed,
        skipped_duplicate=skipped_dup,
        skipped_unlinked_or_disabled=skipped_pref,
        message=f"Telegram dispatch complete: sent={sent}, failed={failed}, skipped={skipped_dup + skipped_pref}.",
    )


def dispatch_telegram_event(
    db: Session,
    farmer: Farmer,
    event_ref: str,
    category_key: str,
    title: str,
    body_text: str,
    field_id: Optional[str] = None,
    sender_fn: Optional[Any] = None,
) -> Tuple[str, Optional[str]]:
    """Send a deduplicated Telegram event (schedules, rain deferral, valve start, test)."""
    cfg_ok, cfg_issue = validate_telegram_config()
    if not cfg_ok:
        return "skipped", cfg_issue

    chat_id = (getattr(farmer, "telegram_chat_id", None) or "").strip()
    if not chat_id or not bool(getattr(farmer, "telegram_notifications_enabled", False)):
        return "skipped", "Telegram unlinked or disabled."

    prefs = get_telegram_category_prefs(farmer)
    if category_key != "test_telegram" and not bool(getattr(prefs, category_key, True)):
        return "skipped", f"Category '{category_key}' disabled."

    if category_key != "test_telegram":
        existing = (
            db.query(NotificationDelivery)
            .filter(
                NotificationDelivery.farmer_id == farmer.farmer_id,
                NotificationDelivery.channel == "telegram",
                NotificationDelivery.event_ref == event_ref,
                NotificationDelivery.status == "sent",
            )
            .first()
        )
        if existing:
            return "skipped_duplicate", None

    lang = _normalize_lang(farmer.preferred_language)
    ok, code, msg_id, attempts, err_msg = _send_telegram_with_retry(
        chat_id=chat_id, text=body_text, parse_mode="HTML", sender_fn=sender_fn
    )
    now_utc = datetime.now(timezone.utc)
    db.add(
        NotificationDelivery(
            id=str(uuid.uuid4()),
            alert_id=None,
            farmer_id=farmer.farmer_id,
            field_id=field_id,
            channel="telegram",
            notification_type=category_key,
            event_ref=event_ref,
            recipient=mask_chat_id(chat_id),
            language=lang,
            title=title[:250],
            body=body_text,
            status="sent" if ok else "failed",
            attempt_count=attempts,
            provider_status_code=code,
            provider_message_sid=msg_id,
            error_message=err_msg,
            last_attempt_at=now_utc,
        )
    )
    db.commit()
    return ("sent" if ok else "failed"), err_msg


def dispatch_test_telegram(
    db: Session,
    farmer: Farmer,
    sender_fn: Optional[Any] = None,
) -> TelegramDispatchSummary:
    cfg_ok, cfg_issue = validate_telegram_config()
    if not cfg_ok:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=cfg_issue or "Telegram bot is not configured on the backend.",
        )
    chat_id = (getattr(farmer, "telegram_chat_id", None) or "").strip()
    if not chat_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Connect your Telegram account first using Connect Telegram before sending a test message.",
        )

    lang = _normalize_lang(farmer.preferred_language)
    loc = _TG_I18N[lang]
    title = loc["test_title"]
    ts_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    body = f"<b>[{html.escape(loc['brand'])}] {html.escape(title)}</b>\n\n{html.escape(loc['test_body'].format(farmer=farmer.farmer_name))}\n• <b>{html.escape(loc['time'])}:</b> {html.escape(ts_str)}"

    ok, code, msg_id, attempts, err_msg = _send_telegram_with_retry(
        chat_id=chat_id, text=body, parse_mode="HTML", sender_fn=sender_fn
    )
    db.add(
        NotificationDelivery(
            id=str(uuid.uuid4()),
            alert_id=None,
            farmer_id=farmer.farmer_id,
            channel="telegram",
            notification_type="test_telegram",
            event_ref=f"test:{uuid.uuid4().hex[:10]}",
            recipient=mask_chat_id(chat_id),
            language=lang,
            title=title[:250],
            body=body,
            status="sent" if ok else "failed",
            attempt_count=attempts,
            provider_status_code=code,
            provider_message_sid=msg_id,
            error_message=err_msg,
            last_attempt_at=datetime.now(timezone.utc),
        )
    )
    db.commit()
    return TelegramDispatchSummary(
        attempted=1,
        sent=1 if ok else 0,
        failed=0 if ok else 1,
        skipped_duplicate=0,
        skipped_unlinked_or_disabled=0,
        message=(
            "Test notification sent to your connected Telegram chat."
            if ok
            else f"Telegram delivery failed: {err_msg or 'unknown error'}"
        ),
    )


def _format_farmer_status_reply(db: Session, farmer: Farmer, loc: Dict[str, Any]) -> str:
    fields = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).order_by(Field.created_at.asc()).all()
    if not fields:
        return loc["no_fields"]
    lines = [f"<b>{html.escape(loc['status_header'].format(farmer=farmer.farmer_name))}</b>"]
    for f in fields[:10]:
        latest = (
            db.query(SensorReading)
            .filter(SensorReading.field_id == f.field_id)
            .order_by(SensorReading.reading_timestamp.desc())
            .first()
        )
        sensor = db.query(Sensor).filter(Sensor.field_id == f.field_id).first()
        eff_st, is_stale = classify_sensor_effective_status(
            sensor.sensor_status if sensor else "Offline",
            latest.reading_timestamp if latest else None,
        )
        sm_txt = f"{latest.soil_moisture:.1f}%" if latest else "N/A"
        valve_txt = (sensor.valve_state if sensor else "OFF") or "OFF"
        stale_tag = " (stale)" if is_stale and latest else ""
        lines.append(
            f"• <b>{html.escape(f.field_name)}</b> ({html.escape(f.crop_type)}): "
            f"{html.escape(loc['moisture'])} {sm_txt}{stale_tag} | {eff_st} | Valve {valve_txt}"
        )
    return "\n".join(lines)


def _format_farmer_alerts_reply(db: Session, farmer: Farmer, loc: Dict[str, Any]) -> str:
    alerts = (
        db.query(Alert)
        .filter(Alert.farmer_id == farmer.farmer_id, Alert.status.in_(["active", "acknowledged"]))
        .order_by(Alert.created_at.desc())
        .limit(8)
        .all()
    )
    if not alerts:
        return loc["no_alerts"]
    lines = [f"<b>{html.escape(loc['alerts_header'].format(farmer=farmer.farmer_name))}</b>"]
    for a in alerts:
        sev = loc["sev_map"].get((a.severity or "medium").lower(), a.severity)
        lines.append(f"• [{html.escape(sev)}] <b>{html.escape(a.title)}</b> — {html.escape((a.field_name or ''))}")
    return "\n".join(lines)


def _format_farmer_schedule_reply(db: Session, farmer: Farmer, loc: Dict[str, Any]) -> str:
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    scheds = (
        db.query(IrrigationScheduleRecord)
        .filter(
            IrrigationScheduleRecord.farmer_id == farmer.farmer_id,
            IrrigationScheduleRecord.scheduled_date >= today_str,
        )
        .order_by(IrrigationScheduleRecord.scheduled_date.asc(), IrrigationScheduleRecord.irrigation_required.desc())
        .limit(8)
        .all()
    )
    if not scheds:
        return loc["no_schedules"]
    lines = [f"<b>{html.escape(loc['schedule_header'].format(farmer=farmer.farmer_name))}</b>"]
    for s in scheds:
        vol_txt = f"{s.recommended_volume_liters:,.0f} L" if s.recommended_volume_liters is not None else "N/A"
        lines.append(
            f"• <b>{html.escape(s.field_name)}</b>: {html.escape(s.status)} | {html.escape(s.time_slot)} | {vol_txt}"
        )
    return "\n".join(lines)


def handle_telegram_webhook_update(
    db: Session,
    update: Dict[str, Any],
    sender_fn: Optional[Any] = None,
) -> Dict[str, Any]:
    """Process authenticated Telegram webhook message updates and bot commands cleanly."""
    msg = update.get("message") or update.get("edited_message")
    if not isinstance(msg, dict):
        return {"ok": True, "action": "ignored_non_message"}

    chat = msg.get("chat") or {}
    chat_id_raw = chat.get("id")
    if chat_id_raw is None:
        return {"ok": True, "action": "ignored_no_chat"}
    chat_id = str(chat_id_raw).strip()
    from_user = msg.get("from") or {}
    username = from_user.get("username")
    text = (msg.get("text") or "").strip()

    if not text.startswith("/"):
        return {"ok": True, "action": "ignored_plain_text"}

    parts = text.split(maxsplit=1)
    cmd_token = parts[0].split("@")[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if cmd_token == "/start":
        if arg:
            linked_ok, reply_txt, linked_farmer = process_telegram_start_link(db, arg, chat_id, username)
            _send_telegram_with_retry(chat_id, reply_txt, parse_mode=None, sender_fn=sender_fn)
            return {
                "ok": True,
                "action": "linked" if linked_ok else "link_rejected",
                "farmer_id": linked_farmer.farmer_id if linked_farmer else None,
                "reply": reply_txt,
            }
        existing_farmer = db.query(Farmer).filter(Farmer.telegram_chat_id == chat_id).first()
        lang = _normalize_lang(existing_farmer.preferred_language) if existing_farmer else "en"
        loc = _TG_I18N[lang]
        reply_txt = loc["help_text"] if existing_farmer else loc["unlinked_notice"]
        _send_telegram_with_retry(chat_id, reply_txt, parse_mode=None, sender_fn=sender_fn)
        return {"ok": True, "action": "start_info", "reply": reply_txt}

    if cmd_token == "/help":
        linked_farmer = db.query(Farmer).filter(Farmer.telegram_chat_id == chat_id).first()
        lang = _normalize_lang(linked_farmer.preferred_language) if linked_farmer else "en"
        reply_txt = _TG_I18N[lang]["help_text"]
        _send_telegram_with_retry(chat_id, reply_txt, parse_mode=None, sender_fn=sender_fn)
        return {"ok": True, "action": "help", "reply": reply_txt}

    # Protected commands: require active verified Farmer link
    farmer = db.query(Farmer).filter(Farmer.telegram_chat_id == chat_id).first()
    if not farmer:
        reply_txt = _TG_I18N["en"]["unlinked_notice"]
        _send_telegram_with_retry(chat_id, reply_txt, parse_mode=None, sender_fn=sender_fn)
        return {"ok": True, "action": "unlinked_rejected", "reply": reply_txt}

    lang = _normalize_lang(farmer.preferred_language)
    loc = _TG_I18N[lang]

    if cmd_token == "/status":
        reply_txt = _format_farmer_status_reply(db, farmer, loc)
        _send_telegram_with_retry(chat_id, reply_txt, parse_mode="HTML", sender_fn=sender_fn)
        return {"ok": True, "action": "status", "farmer_id": farmer.farmer_id, "reply": reply_txt}

    if cmd_token == "/alerts":
        reply_txt = _format_farmer_alerts_reply(db, farmer, loc)
        _send_telegram_with_retry(chat_id, reply_txt, parse_mode="HTML", sender_fn=sender_fn)
        return {"ok": True, "action": "alerts", "farmer_id": farmer.farmer_id, "reply": reply_txt}

    if cmd_token == "/schedule":
        reply_txt = _format_farmer_schedule_reply(db, farmer, loc)
        _send_telegram_with_retry(chat_id, reply_txt, parse_mode="HTML", sender_fn=sender_fn)
        return {"ok": True, "action": "schedule", "farmer_id": farmer.farmer_id, "reply": reply_txt}

    if cmd_token == "/unlink":
        unlink_farmer_telegram(db, farmer)
        reply_txt = loc["unlinked_ok"]
        _send_telegram_with_retry(chat_id, reply_txt, parse_mode=None, sender_fn=sender_fn)
        return {"ok": True, "action": "unlinked", "farmer_id": farmer.farmer_id, "reply": reply_txt}

    reply_txt = loc["unknown_cmd"]
    _send_telegram_with_retry(chat_id, reply_txt, parse_mode=None, sender_fn=sender_fn)
    return {"ok": True, "action": "unknown_command", "reply": reply_txt}
