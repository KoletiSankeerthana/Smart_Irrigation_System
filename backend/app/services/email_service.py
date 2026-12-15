from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timezone
import html
import logging
import re
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import uuid

from fastapi import HTTPException, status
import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models.alert import Alert
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import IrrigationHistory
from app.models.notification import NotificationDelivery
from app.models.sensor import SensorReading
from app.schemas.notification import EmailDispatchSummary

logger = logging.getLogger("krishijal.email")

_EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_EMAIL_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="krishijal-email")
_EMAIL_FUTURES_LOCK = threading.Lock()
_EMAIL_FUTURES: List[Future] = []

_SEVERITY_LABELS = {
    "en": {"critical": "Critical", "high": "High", "medium": "Medium", "low": "Low"},
    "hi": {"critical": "गंभीर", "high": "उच्च", "medium": "मध्यम", "low": "कम"},
    "kn": {"critical": "ಗಂಭೀರ", "high": "ಹೆಚ್ಚು", "medium": "ಮಧ್ಯಮ", "low": "ಕಡಿಮೆ"},
}

_EMAIL_LOCALE = {
    "en": {
        "brand": "KrishiJal Smart Irrigation",
        "greeting": "Hello",
        "alert_intro": "An important irrigation monitoring event requires your attention:",
        "simulated_banner": "[SIMULATED TELEMETRY] This alert was generated from simulated sensor data and does not represent live hardware probe measurements.",
        "field_label": "Field",
        "type_label": "Alert Event",
        "severity_label": "Severity",
        "moisture_label": "Recorded Soil Moisture",
        "action_label": "Recommended Action",
        "time_label": "Timestamp (UTC)",
        "details_label": "Details",
        "unavailable": "Unavailable",
        "cta": "Open KrishiJal Dashboard",
        "footer": "Sent by KrishiJal Alert Engine. Never share passwords or tokens by email.",
        "types": {
            "low_moisture": "Critical Low Soil Moisture / Drought Warning",
            "weather_heat": "Severe Drought / High Heat Warning",
            "overwatering_risk": "Overwatering Detected",
            "offline_sensor": "Sensor Offline Warning",
            "invalid_sensor": "Invalid Sensor Telemetry",
            "stale_sensor": "Prolonged Stale Sensor Warning",
            "ml_irrigation_risk": "Critical ML Irrigation Recommendation",
            "irrigation_running": "Irrigation Valve Started",
            "irrigation_stopped": "Irrigation Valve Stopped",
        },
        "irr_subject": "[KrishiJal] Irrigation Update — {field}",
        "irr_intro": "An irrigation valve state change was recorded for your field:",
        "irr_status_label": "Valve Status",
        "irr_duration_label": "Duration",
        "irr_volume_label": "Water Volume",
        "irr_mode_label": "Execution Mode",
        "test_subject": "[KrishiJal] Email Notification Verification",
        "test_body": "Your KrishiJal farmer account is connected to Resend email notifications for critical field alerts and irrigation updates.",
    },
    "hi": {
        "brand": "कृषिजल स्मार्ट सिंचाई",
        "greeting": "नमस्ते",
        "alert_intro": "आपके पंजीकृत खेत में एक महत्वपूर्ण सिंचाई चेतावनी दर्ज की गई है:",
        "simulated_banner": "[सिम्युलेटेड डेटा] यह चेतावनी सिम्युलेटेड सेंसर रीडिंग से उत्पन्न हुई है, लाइव हार्डवेयर माप नहीं है।",
        "field_label": "खेत",
        "type_label": "अलर्ट प्रकार",
        "severity_label": "गंभीरता",
        "moisture_label": "दर्ज मृदा नमी",
        "action_label": "सुझाई गई कार्रवाई",
        "time_label": "समय (UTC)",
        "details_label": "विवरण",
        "unavailable": "उपलब्ध नहीं",
        "cta": "कृषिजल डैशबोर्ड खोलें",
        "footer": "कृषिजल अलर्ट प्रणाली द्वारा प्रेषित। ईमेल द्वारा कभी पासवर्ड साझा न करें।",
        "types": {
            "low_moisture": "गंभीर कम मृदा नमी / सूखा चेतावनी",
            "weather_heat": "गंभीर सूखा / उच्च तापमान चेतावनी",
            "overwatering_risk": "अधिक सिंचाई का पता चला",
            "offline_sensor": "सेंसर ऑफ़लाइन चेतावनी",
            "invalid_sensor": "अमान्य सेंसर रीडिंग",
            "stale_sensor": "लंबे समय से पुराना सेंसर डेटा",
            "ml_irrigation_risk": "महत्वपूर्ण ML सिंचाई अनुशंसा",
            "irrigation_running": "सिंचाई वाल्व चालू हुआ",
            "irrigation_stopped": "सिंचाई वाल्व बंद हुआ",
        },
        "irr_subject": "[कृषिजल] सिंचाई अपडेट — {field}",
        "irr_intro": "आपके खेत के सिंचाई वाल्व में नया अपडेट दर्ज हुआ है:",
        "irr_status_label": "वाल्व स्थिति",
        "irr_duration_label": "अवधि",
        "irr_volume_label": "पानी की मात्रा",
        "irr_mode_label": "संचालन मोड",
        "test_subject": "[कृषिजल] ईमेल सूचना परीक्षण सफल",
        "test_body": "आपका कृषिजल किसान खाता महत्वपूर्ण खेत अलर्ट और सिंचाई अपडेट के लिए Resend ईमेल सूचनाओं से जुड़ चुका है।",
    },
    "kn": {
        "brand": "ಕೃಷಿಜಲ ಸ್ಮಾರ್ಟ್ ನೀರಾವರಿ",
        "greeting": "ನಮಸ್ಕಾರ",
        "alert_intro": "ನಿಮ್ಮ ನೋಂದಾಯಿತ ಜಮೀನಿನಲ್ಲಿ ಪ್ರಮುಖ ನೀರಾವರಿ ಎಚ್ಚರಿಕೆ ದಾಖಲಾಗಿದೆ:",
        "simulated_banner": "[ಸಿಮ್ಯುಲೇಟೆಡ್ ಡೇಟಾ] ಈ ಎಚ್ಚರಿಕೆಯು ಸಿಮ್ಯುಲೇಟೆಡ್ ಸೆನ್ಸರ್ ಮಾಪನದಿಂದ ಬಂದಿದೆ, ನೇರ ಹಾರ್ಡ್‌ವೇರ್ ಮಾಪನವಲ್ಲ.",
        "field_label": "ಜಮೀನು",
        "type_label": "ಎಚ್ಚರಿಕೆ ವಿಧ",
        "severity_label": "ತೀವ್ರತೆ",
        "moisture_label": "ದಾಖಲಾದ ಮಣ್ಣಿನ ತೇವಾಂಶ",
        "action_label": "ಶಿಫಾರಸು ಮಾಡಿದ ಕ್ರಮ",
        "time_label": "ಸಮಯ (UTC)",
        "details_label": "ವಿವರ",
        "unavailable": "ಲಭ್ಯವಿಲ್ಲ",
        "cta": "ಕೃಷಿಜಲ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್ ತೆರೆಯಿರಿ",
        "footer": "ಕೃಷಿಜಲ ಎಚ್ಚರಿಕೆ ವ್ಯವಸ್ಥೆಯಿಂದ ಕಳುಹಿಸಲಾಗಿದೆ. ಪಾಸ್‌ವರ್ಡ್‌ಗಳನ್ನು ಹಂಚಿಕೊಳ್ಳಬೇಡಿ.",
        "types": {
            "low_moisture": "ಗಂಭೀರ ಕಡಿಮೆ ಮಣ್ಣಿನ ತೇವಾಂಶ / ಬರ ಎಚ್ಚರಿಕೆ",
            "weather_heat": "ತೀವ್ರ ಬರ / ಅಧಿಕ ಉಷ್ಣತೆ ಎಚ್ಚರಿಕೆ",
            "overwatering_risk": "ಅತಿ ನೀರಾವರಿ ಪತ್ತೆಯಾಗಿದೆ",
            "offline_sensor": "ಸೆನ್ಸರ್ ಆಫ್‌ಲೈನ್ ಎಚ್ಚರಿಕೆ",
            "invalid_sensor": "ಅಮಾನ್ಯ ಸೆನ್ಸರ್ ಡೇಟಾ",
            "stale_sensor": "ದೀರ್ಘಕಾಲದ ಹಳೆಯ ಸೆನ್ಸರ್ ಮಾಪನ",
            "ml_irrigation_risk": "ಪ್ರಮುಖ ML ನೀರಾವರಿ ಶಿಫಾರಸು",
            "irrigation_running": "ನೀರಾವರಿ ವಾಲ್ವ್ ಪ್ರಾರಂಭವಾಗಿದೆ",
            "irrigation_stopped": "ನೀರಾವರಿ ವಾಲ್ವ್ ನಿಲ್ಲಿಸಲಾಗಿದೆ",
        },
        "irr_subject": "[ಕೃಷಿಜಲ] ನೀರಾವರಿ ಮಾಹಿತಿ — {field}",
        "irr_intro": "ನಿಮ್ಮ ಜಮೀನಿನ ನೀರಾವರಿ ವಾಲ್ವ್ ಸ್ಥಿತಿಯಲ್ಲಿ ಬದಲಾವಣೆ ದಾಖಲಾಗಿದೆ:",
        "irr_status_label": "ವಾಲ್ವ್ ಸ್ಥಿತಿ",
        "irr_duration_label": "ಅವಧಿ",
        "irr_volume_label": "ನೀರಿನ ಪ್ರಮಾಣ",
        "irr_mode_label": "ಕಾರ್ಯಾಚರಣೆ ವಿಧಾನ",
        "test_subject": "[ಕೃಷಿಜಲ] ಇಮೇಲ್ ಸೂಚನೆ ಪರಿಶೀಲನೆ",
        "test_body": "ಪ್ರಮುಖ ಜಮೀನು ಎಚ್ಚರಿಕೆಗಳು ಮತ್ತು ನೀರಾವರಿ ಮಾಹಿತಿಗಾಗಿ ನಿಮ್ಮ ಕೃಷಿಜಲ ರೈತ ಖಾತೆಯು Resend ಇಮೇಲ್ ಸೂಚನೆಗಳಿಗೆ ಸಂಪರ್ಕಗೊಂಡಿದೆ.",
    },
}


def _normalize_lang(lang: Optional[str]) -> str:
    code = (lang or "en").strip().lower()
    if code in ("hi", "kn"):
        return code
    return "en"


def mask_email_address(email: Optional[str]) -> Optional[str]:
    cleaned = (email or "").strip()
    if not cleaned or "@" not in cleaned:
        return None
    local, domain = cleaned.split("@", 1)
    if len(local) <= 2:
        masked_local = local[0] + "*"
    else:
        masked_local = local[:2] + "***"
    return f"{masked_local}@{domain}"


def _sanitize_error_message(raw: Any) -> str:
    text = str(raw or "Resend delivery failure")
    api_key = (settings.RESEND_API_KEY or "").strip()
    if api_key and api_key in text:
        text = text.replace(api_key, "[REDACTED]")
    text = re.sub(r"re_[A-Za-z0-9_-]{8,}", "[REDACTED_RESEND_KEY]", text)
    return text[:400]


def validate_resend_config() -> Tuple[bool, Optional[str]]:
    """Validate Resend API key and verified sender email without exposing secrets."""
    api_key = (settings.RESEND_API_KEY or "").strip()
    from_email = (settings.RESEND_FROM_EMAIL or "").strip()

    if not api_key or api_key in ("your_resend_api_key_here", "CHANGE_ME"):
        return False, "RESEND_API_KEY is not configured; email notifications are disabled."
    if not from_email or not _EMAIL_REGEX.fullmatch(from_email):
        return False, "RESEND_FROM_EMAIL is missing or not a valid email address."
    if from_email.endswith("@yourdomain.com"):
        return False, "RESEND_FROM_EMAIL uses placeholder domain; configure a verified Resend sender email."
    return True, None


def is_alert_email_eligible(alert: Alert) -> bool:
    """Determine if a newly created alert qualifies for automatic Resend email dispatch."""
    if (alert.status or "").strip().lower() != "active":
        return False

    atype = (alert.alert_type or "").strip().lower()
    sev = (alert.severity or "").strip().lower()

    if atype == "low_moisture" and sev in ("critical", "high"):
        return True
    if atype == "weather_heat" and sev in ("critical", "high"):
        return True
    if atype == "overwatering_risk" and sev in ("critical", "high"):
        return True
    if atype in ("offline_sensor", "invalid_sensor"):
        return True
    if atype == "stale_sensor" and sev in ("critical", "high"):
        return True
    if atype == "ml_irrigation_risk" and sev in ("critical", "high"):
        has_valid_ml = (
            bool((alert.ml_model_name or "").strip())
            and alert.ml_confidence_pct is not None
            and alert.ml_probability is not None
        )
        return has_valid_ml
    return False


def _is_alert_simulated_telemetry(db: Session, alert: Alert) -> Optional[bool]:
    q = db.query(SensorReading)
    if alert.sensor_id:
        q = q.filter(SensorReading.sensor_id == alert.sensor_id)
    elif alert.field_id:
        q = q.filter(SensorReading.field_id == alert.field_id)
    else:
        return None
    latest = q.order_by(SensorReading.reading_timestamp.desc()).first()
    if latest is None:
        return None
    return bool(latest.is_simulated)


def _format_utc_ts(dt: Optional[datetime]) -> str:
    ref = dt or datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    return ref.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def build_alert_email_content(
    alert: Alert,
    farmer: Farmer,
    is_simulated: bool = False,
    language: Optional[str] = None,
) -> Dict[str, str]:
    lang = _normalize_lang(language or farmer.preferred_language)
    loc = _EMAIL_LOCALE.get(lang, _EMAIL_LOCALE["en"])
    sev_labels = _SEVERITY_LABELS.get(lang, _SEVERITY_LABELS["en"])

    sev_key = (alert.severity or "medium").lower()
    sev_display = f"{sev_labels.get(sev_key, sev_key.capitalize())} ({sev_key.upper()})"
    event_name = loc["types"].get(alert.alert_type, alert.title or "Alert")
    field_name = (alert.field_name or alert.field_id or "").strip() or loc["unavailable"]
    moisture_val = (
        f"{round(float(alert.current_moisture), 1)}%"
        if alert.current_moisture is not None
        else loc["unavailable"]
    )
    rec_action = (alert.recommended_action or "").strip() or loc["unavailable"]
    ts_str = _format_utc_ts(alert.detected_at or alert.created_at)
    farmer_name = (farmer.farmer_name or "Farmer").strip()

    app_base = (settings.FRONTEND_APP_URL or "http://localhost:3000").rstrip("/")
    dash_link = f"{app_base}/alerts?alert_id={alert.id}"
    if alert.field_id:
        dash_link += f"&field_id={alert.field_id}"

    sim_prefix = "[SIMULATED] " if is_simulated else ""
    subject = f"{sim_prefix}[KrishiJal] {sev_labels.get(sev_key, sev_key.title())} — {event_name}: {field_name}"[:240]

    sim_text_block = f"\n{loc['simulated_banner']}\n" if is_simulated else ""
    plain_text = (
        f"{loc['greeting']} {farmer_name},\n\n"
        f"{loc['alert_intro']}{sim_text_block}\n"
        f"- {loc['type_label']}: {event_name}\n"
        f"- {loc['field_label']}: {field_name}\n"
        f"- {loc['severity_label']}: {sev_display}\n"
        f"- {loc['moisture_label']}: {moisture_val}\n"
        f"- {loc['action_label']}: {rec_action}\n"
        f"- {loc['time_label']}: {ts_str}\n"
        f"- {loc['details_label']}: {alert.message}\n\n"
        f"{loc['cta']}: {dash_link}\n\n"
        f"{loc['footer']}"
    )

    sim_html_block = (
        f'<div style="background:#fef3c7;border:1px solid #f59e0b;color:#78350f;padding:10px 12px;'
        f'border-radius:8px;font-size:12px;font-weight:bold;margin:12px 0;">'
        f"{html.escape(loc['simulated_banner'])}</div>"
        if is_simulated
        else ""
    )

    badge_color = "#b91c1c" if sev_key == "critical" else "#b45309" if sev_key == "high" else "#1d4ed8"
    html_body = f"""<!DOCTYPE html>
<html lang="{lang}">
<body style="font-family:Arial,sans-serif;background:#f8fafc;padding:20px;color:#0f172a;">
  <div style="max-width:600px;margin:0 auto;background:#ffffff;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;">
    <div style="background:#163826;color:#ffffff;padding:16px 20px;">
      <h2 style="margin:0;font-size:18px;">{html.escape(loc['brand'])}</h2>
    </div>
    <div style="padding:20px;font-size:14px;line-height:1.5;">
      <p style="margin-top:0;">{html.escape(loc['greeting'])} <strong>{html.escape(farmer_name)}</strong>,</p>
      <p>{html.escape(loc['alert_intro'])}</p>
      {sim_html_block}
      <table style="width:100%;border-collapse:collapse;margin:14px 0;font-size:13px;">
        <tr><td style="padding:6px 8px;border-bottom:1px solid #f1f5f9;font-weight:bold;">{html.escape(loc['type_label'])}</td><td style="padding:6px 8px;border-bottom:1px solid #f1f5f9;">{html.escape(event_name)}</td></tr>
        <tr><td style="padding:6px 8px;border-bottom:1px solid #f1f5f9;font-weight:bold;">{html.escape(loc['field_label'])}</td><td style="padding:6px 8px;border-bottom:1px solid #f1f5f9;">{html.escape(field_name)}</td></tr>
        <tr><td style="padding:6px 8px;border-bottom:1px solid #f1f5f9;font-weight:bold;">{html.escape(loc['severity_label'])}</td><td style="padding:6px 8px;border-bottom:1px solid #f1f5f9;color:{badge_color};font-weight:bold;">{html.escape(sev_display)}</td></tr>
        <tr><td style="padding:6px 8px;border-bottom:1px solid #f1f5f9;font-weight:bold;">{html.escape(loc['moisture_label'])}</td><td style="padding:6px 8px;border-bottom:1px solid #f1f5f9;">{html.escape(moisture_val)}</td></tr>
        <tr><td style="padding:6px 8px;border-bottom:1px solid #f1f5f9;font-weight:bold;">{html.escape(loc['action_label'])}</td><td style="padding:6px 8px;border-bottom:1px solid #f1f5f9;">{html.escape(rec_action)}</td></tr>
        <tr><td style="padding:6px 8px;border-bottom:1px solid #f1f5f9;font-weight:bold;">{html.escape(loc['time_label'])}</td><td style="padding:6px 8px;border-bottom:1px solid #f1f5f9;">{html.escape(ts_str)}</td></tr>
      </table>
      <p style="background:#f8fafc;padding:10px 12px;border-radius:8px;border:1px solid #e2e8f0;font-size:13px;">{html.escape(alert.message or '')}</p>
      <p style="margin:18px 0 8px;">
        <a href="{html.escape(dash_link)}" style="display:inline-block;background:#166534;color:#ffffff;text-decoration:none;padding:10px 18px;border-radius:8px;font-weight:bold;font-size:13px;">{html.escape(loc['cta'])}</a>
      </p>
      <p style="font-size:11px;color:#64748b;margin-top:20px;">{html.escape(loc['footer'])}</p>
    </div>
  </div>
</body>
</html>"""

    return {
        "language": lang,
        "subject": subject,
        "plain_text": plain_text,
        "html": html_body,
    }


def build_irrigation_email_content(
    record: IrrigationHistory,
    field: Field,
    farmer: Farmer,
    is_simulated: bool = False,
    language: Optional[str] = None,
) -> Dict[str, str]:
    lang = _normalize_lang(language or farmer.preferred_language)
    loc = _EMAIL_LOCALE.get(lang, _EMAIL_LOCALE["en"])
    farmer_name = (farmer.farmer_name or "Farmer").strip()
    field_name = (field.field_name or record.field_name or field.field_id).strip()
    vol_txt = f"{record.water_volume_liters} L" if record.water_volume_liters is not None else loc["unavailable"]
    dur_txt = f"{record.duration_minutes} mins" if record.duration_minutes is not None else loc["unavailable"]
    moisture_txt = f"{round(float(record.soil_moisture_before), 1)}%" if record.soil_moisture_before is not None else loc["unavailable"]
    ts_str = _format_utc_ts(record.completed_at or record.started_at)

    app_base = (settings.FRONTEND_APP_URL or "http://localhost:3000").rstrip("/")
    dash_link = f"{app_base}/history"

    sim_prefix = "[SIMULATED] " if is_simulated else ""
    subject = f"{sim_prefix}{loc['irr_subject'].format(field=field_name)}"[:240]
    sim_line = f"\n{loc['simulated_banner']}\n" if is_simulated else ""
    plain_text = (
        f"{loc['greeting']} {farmer_name},\n\n"
        f"{loc['irr_intro']}{sim_line}\n"
        f"- {loc['field_label']}: {field_name}\n"
        f"- {loc['irr_status_label']}: {record.status}\n"
        f"- {loc['irr_duration_label']}: {dur_txt}\n"
        f"- {loc['irr_volume_label']}: {vol_txt}\n"
        f"- {loc['moisture_label']}: {moisture_txt}\n"
        f"- {loc['irr_mode_label']}: {record.mode}\n"
        f"- {loc['time_label']}: {ts_str}\n\n"
        f"{loc['cta']}: {dash_link}\n\n"
        f"{loc['footer']}"
    )
    html_body = (
        f"<div style='font-family:Arial,sans-serif;max-width:600px;margin:0 auto;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;'>"
        f"<div style='background:#163826;color:#fff;padding:16px 20px;'><h2 style='margin:0;font-size:18px;'>{html.escape(loc['brand'])}</h2></div>"
        f"<div style='padding:20px;font-size:14px;'>"
        f"<p>{html.escape(loc['greeting'])} <strong>{html.escape(farmer_name)}</strong>,</p>"
        f"<p>{html.escape(loc['irr_intro'])}</p>"
        f"<ul>"
        f"<li><strong>{html.escape(loc['field_label'])}:</strong> {html.escape(field_name)}</li>"
        f"<li><strong>{html.escape(loc['irr_status_label'])}:</strong> {html.escape(str(record.status))}</li>"
        f"<li><strong>{html.escape(loc['irr_duration_label'])}:</strong> {html.escape(dur_txt)}</li>"
        f"<li><strong>{html.escape(loc['irr_volume_label'])}:</strong> {html.escape(vol_txt)}</li>"
        f"<li><strong>{html.escape(loc['moisture_label'])}:</strong> {html.escape(moisture_txt)}</li>"
        f"<li><strong>{html.escape(loc['time_label'])}:</strong> {html.escape(ts_str)}</li>"
        f"</ul>"
        f"<p><a href='{html.escape(dash_link)}' style='display:inline-block;background:#166534;color:#fff;text-decoration:none;padding:10px 16px;border-radius:8px;font-weight:bold;'>{html.escape(loc['cta'])}</a></p>"
        f"<p style='font-size:11px;color:#64748b;'>{html.escape(loc['footer'])}</p>"
        f"</div></div>"
    )
    return {"language": lang, "subject": subject, "plain_text": plain_text, "html": html_body}


def post_resend_email(
    payload: Dict[str, Any],
    headers: Dict[str, str],
    timeout: float,
) -> httpx.Response:
    url = f"{settings.RESEND_API_BASE_URL.rstrip('/')}/emails"
    return httpx.post(url, json=payload, headers=headers, timeout=timeout)


def _send_via_resend(
    to_email: str,
    subject: str,
    plain_text: str,
    html_content: str,
    sender_fn: Optional[Callable[[Dict[str, Any], Dict[str, str], float], Any]] = None,
) -> Tuple[Optional[str], int, Optional[str], int]:
    """Send email via official Resend HTTPS API. Returns (resend_message_id, http_status_code, error_message, attempt_count)."""
    from_addr = settings.RESEND_FROM_EMAIL.strip()
    from_name = (settings.RESEND_FROM_NAME or "KrishiJal Smart Irrigation").strip()
    from_header = f"{from_name} <{from_addr}>" if from_name else from_addr

    payload: Dict[str, Any] = {
        "from": from_header,
        "to": [to_email],
        "subject": subject,
        "html": html_content,
        "text": plain_text,
    }
    headers = {
        "Authorization": f"Bearer {settings.RESEND_API_KEY.strip()}",
        "Content-Type": "application/json",
    }

    dispatch_call = sender_fn or post_resend_email
    max_attempts = 2
    for attempt in range(1, max_attempts + 1):
        try:
            resp = dispatch_call(payload, headers, settings.RESEND_TIMEOUT_SECONDS)
            status_code = int(getattr(resp, "status_code", 0) or 0)
            body_json: Dict[str, Any] = {}
            try:
                body_json = resp.json() if callable(getattr(resp, "json", None)) else {}
            except Exception:
                body_json = {}

            if 200 <= status_code < 300:
                msg_id = body_json.get("id") if isinstance(body_json, dict) else None
                return (str(msg_id) if msg_id else None), status_code, None, attempt

            err_detail = (
                body_json.get("message")
                if isinstance(body_json, dict) and body_json.get("message")
                else (getattr(resp, "text", None) or f"Resend HTTP {status_code}")
            )

            # Permanent client / sender / auth error -> do NOT retry
            if 400 <= status_code < 500 and status_code != 429:
                return None, status_code, _sanitize_error_message(err_detail), attempt

            if attempt < max_attempts:
                time.sleep(0.25)
                continue
            return None, status_code, _sanitize_error_message(f"Resend temporary error HTTP {status_code}: {err_detail}"), attempt
        except Exception as exc:
            status_code = int(getattr(exc, "status_code", 0) or 0)
            body_err = getattr(exc, "text", None) or str(exc)
            if 400 <= status_code < 500 and status_code != 429:
                return None, status_code, _sanitize_error_message(body_err), attempt
            if attempt < max_attempts:
                time.sleep(0.25)
                continue
            return None, (status_code or 502), _sanitize_error_message(body_err), attempt

    return None, 500, "Unknown Resend delivery failure", max_attempts


def _deliver_email_record(
    db: Session,
    farmer: Farmer,
    to_email: str,
    notification_type: str,
    content: Dict[str, str],
    alert_id: Optional[str] = None,
    event_ref: Optional[str] = None,
    field_id: Optional[str] = None,
    sender_fn: Optional[Callable[[Dict[str, Any], Dict[str, str], float], Any]] = None,
    allow_dedup_skip: bool = True,
) -> Tuple[str, Optional[str]]:
    """Persist/reuse a single NotificationDelivery row across retries and dispatch via Resend.
    Returns (outcome: 'sent'|'failed'|'skipped_duplicate', error_or_msg_id).
    """
    existing = None
    if allow_dedup_skip:
        q = db.query(NotificationDelivery).filter(
            NotificationDelivery.farmer_id == farmer.farmer_id,
            NotificationDelivery.channel == "email",
        )
        if alert_id:
            existing = q.filter(NotificationDelivery.alert_id == alert_id).first()
        elif event_ref:
            existing = q.filter(NotificationDelivery.event_ref == event_ref).first()

        if existing is not None and existing.status in ("sent", "accepted", "delivered", "attempted"):
            return "skipped_duplicate", None

    now = datetime.now(timezone.utc)
    if existing is not None:
        # Reuse the same delivery row on retry instead of creating duplicate delivery rows
        delivery = existing
        delivery.status = "attempted"
        delivery.last_attempt_at = now
        delivery.updated_at = now
    else:
        delivery = NotificationDelivery(
            id=f"dlv-{uuid.uuid4().hex[:12]}",
            alert_id=alert_id,
            event_ref=event_ref,
            farmer_id=farmer.farmer_id,
            field_id=field_id,
            channel="email",
            notification_type=notification_type,
            subscription_id=None,
            recipient=mask_email_address(to_email),
            language=content["language"],
            title=content["subject"][:255],
            body=content["plain_text"],
            status="attempted",
            attempt_count=0,
            last_attempt_at=now,
            created_at=now,
            updated_at=now,
        )
        db.add(delivery)

    db.commit()
    db.refresh(delivery)

    resend_id, http_code, err_msg, attempts_used = _send_via_resend(
        to_email=to_email,
        subject=content["subject"],
        plain_text=content["plain_text"],
        html_content=content["html"],
        sender_fn=sender_fn,
    )

    finish_now = datetime.now(timezone.utc)
    delivery.attempt_count = int(delivery.attempt_count or 0) + attempts_used
    delivery.last_attempt_at = finish_now
    delivery.updated_at = finish_now
    delivery.provider_status_code = http_code

    if err_msg is None:
        delivery.status = "sent"
        delivery.provider_message_sid = resend_id
        delivery.error_message = None
        db.commit()
        return "sent", resend_id

    delivery.status = "failed"
    delivery.error_message = err_msg
    db.commit()
    logger.warning(
        "Resend email delivery failed (farmer=%s, type=%s, status=%s): %s",
        farmer.farmer_id,
        notification_type,
        http_code,
        err_msg,
    )
    return "failed", err_msg


def dispatch_email_for_alerts(
    db: Session,
    farmer: Farmer,
    alerts: List[Alert],
    allow_simulated: Optional[bool] = None,
    sender_fn: Optional[Callable[[Dict[str, Any], Dict[str, str], float], Any]] = None,
) -> EmailDispatchSummary:
    if not alerts:
        return EmailDispatchSummary(attempted=0, sent=0, failed=0, skipped_duplicate=0, skipped_ineligible=0, skipped_simulated=0, message="No alerts to process.")

    cfg_ok, cfg_issue = validate_resend_config()
    if not cfg_ok:
        return EmailDispatchSummary(
            attempted=0,
            sent=0,
            failed=0,
            skipped_duplicate=0,
            skipped_ineligible=len(alerts),
            skipped_simulated=0,
            message=cfg_issue or "Resend is not configured.",
        )

    if not getattr(farmer, "email_notifications_enabled", True):
        return EmailDispatchSummary(
            attempted=0,
            sent=0,
            failed=0,
            skipped_duplicate=0,
            skipped_ineligible=len(alerts),
            skipped_simulated=0,
            message="Email notifications are disabled in farmer preferences.",
        )

    to_email = (farmer.email or "").strip()
    if not to_email or not _EMAIL_REGEX.fullmatch(to_email):
        return EmailDispatchSummary(
            attempted=0,
            sent=0,
            failed=0,
            skipped_duplicate=0,
            skipped_ineligible=len(alerts),
            skipped_simulated=0,
            message="Farmer does not have a valid email address.",
        )

    sim_allowed = settings.RESEND_ALLOW_SIMULATED_ALERTS if allow_simulated is None else bool(allow_simulated)
    attempted = 0
    sent = 0
    failed = 0
    skipped_duplicate = 0
    skipped_ineligible = 0
    skipped_simulated = 0

    for alert in alerts:
        if not is_alert_email_eligible(alert):
            skipped_ineligible += 1
            continue

        sim_flag = _is_alert_simulated_telemetry(db, alert)
        if sim_flag is True and not sim_allowed:
            skipped_simulated += 1
            continue

        content = build_alert_email_content(alert, farmer, is_simulated=bool(sim_flag))
        attempted += 1
        outcome, _ = _deliver_email_record(
            db=db,
            farmer=farmer,
            to_email=to_email,
            notification_type=alert.alert_type,
            content=content,
            alert_id=alert.id,
            field_id=alert.field_id,
            sender_fn=sender_fn,
            allow_dedup_skip=True,
        )
        if outcome == "sent":
            sent += 1
        elif outcome == "skipped_duplicate":
            attempted -= 1
            skipped_duplicate += 1
        else:
            failed += 1

    return EmailDispatchSummary(
        attempted=attempted,
        sent=sent,
        failed=failed,
        skipped_duplicate=skipped_duplicate,
        skipped_ineligible=skipped_ineligible,
        skipped_simulated=skipped_simulated,
        message=f"Email summary: {sent} sent, {failed} failed, {skipped_duplicate} duplicate skipped, {skipped_simulated} simulated skipped.",
    )


def dispatch_irrigation_update_email(
    db: Session,
    farmer: Farmer,
    record: IrrigationHistory,
    field: Field,
    allow_simulated: Optional[bool] = None,
    sender_fn: Optional[Callable[[Dict[str, Any], Dict[str, str], float], Any]] = None,
) -> EmailDispatchSummary:
    cfg_ok, cfg_issue = validate_resend_config()
    if not cfg_ok:
        return EmailDispatchSummary(attempted=0, sent=0, failed=0, skipped_duplicate=0, skipped_ineligible=1, skipped_simulated=0, message=cfg_issue or "Resend not configured.")
    if not getattr(farmer, "email_notifications_enabled", True):
        return EmailDispatchSummary(attempted=0, sent=0, failed=0, skipped_duplicate=0, skipped_ineligible=1, skipped_simulated=0, message="Email notifications are disabled.")
    to_email = (farmer.email or "").strip()
    if not to_email or not _EMAIL_REGEX.fullmatch(to_email):
        return EmailDispatchSummary(attempted=0, sent=0, failed=0, skipped_duplicate=0, skipped_ineligible=1, skipped_simulated=0, message="Farmer email unavailable.")

    is_sim = (record.mode or "").lower() != "physical_iot"
    sim_allowed = settings.RESEND_ALLOW_SIMULATED_ALERTS if allow_simulated is None else bool(allow_simulated)
    if is_sim and not sim_allowed:
        return EmailDispatchSummary(attempted=0, sent=0, failed=0, skipped_duplicate=0, skipped_ineligible=0, skipped_simulated=1, message="Simulated irrigation update skipped.")

    event_ref = f"irr-{record.id}-{(record.status or '').lower()}"
    notif_type = f"irrigation_{(record.status or 'update').lower()}"
    content = build_irrigation_email_content(record, field, farmer, is_simulated=is_sim)
    outcome, _ = _deliver_email_record(
        db=db,
        farmer=farmer,
        to_email=to_email,
        notification_type=notif_type,
        content=content,
        event_ref=event_ref,
        field_id=field.field_id,
        sender_fn=sender_fn,
        allow_dedup_skip=True,
    )
    return EmailDispatchSummary(
        attempted=0 if outcome == "skipped_duplicate" else 1,
        sent=1 if outcome == "sent" else 0,
        failed=1 if outcome == "failed" else 0,
        skipped_duplicate=1 if outcome == "skipped_duplicate" else 0,
        skipped_ineligible=0,
        skipped_simulated=0,
        message=f"Irrigation update email {outcome}.",
    )


def dispatch_test_email(
    db: Session,
    farmer: Farmer,
    field_id: Optional[str] = None,
    sender_fn: Optional[Callable[[Dict[str, Any], Dict[str, str], float], Any]] = None,
) -> EmailDispatchSummary:
    cfg_ok, cfg_issue = validate_resend_config()
    if not cfg_ok:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=cfg_issue or "Resend not configured.")

    if not getattr(farmer, "email_notifications_enabled", True):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Enable email notifications before sending a test email.",
        )

    to_email = (farmer.email or "").strip()
    if not to_email or not _EMAIL_REGEX.fullmatch(to_email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Farmer profile does not contain a valid email address.")

    target_field = None
    if field_id:
        target_field = db.query(Field).filter(Field.field_id == field_id.strip()).first()
        if not target_field:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Field '{field_id}' not found.")
        if target_field.farmer_id != farmer.farmer_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: You do not own this field.")

    lang = _normalize_lang(farmer.preferred_language)
    loc = _EMAIL_LOCALE.get(lang, _EMAIL_LOCALE["en"])
    app_base = (settings.FRONTEND_APP_URL or "http://localhost:3000").rstrip("/")
    dash_link = f"{app_base}/alerts" + (f"?field_id={target_field.field_id}" if target_field else "")
    field_note = f" ({loc['field_label']}: {target_field.field_name})" if target_field else ""
    ts_str = _format_utc_ts(datetime.now(timezone.utc))
    farmer_name = (farmer.farmer_name or "Farmer").strip()

    plain_text = (
        f"{loc['greeting']} {farmer_name},\n\n"
        f"{loc['test_body']}{field_note}\n"
        f"- {loc['time_label']}: {ts_str}\n\n"
        f"{loc['cta']}: {dash_link}\n\n"
        f"{loc['footer']}"
    )
    html_body = (
        f"<div style='font-family:Arial,sans-serif;max-width:600px;margin:0 auto;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;'>"
        f"<div style='background:#163826;color:#fff;padding:16px 20px;'><h2 style='margin:0;font-size:18px;'>{html.escape(loc['brand'])}</h2></div>"
        f"<div style='padding:20px;font-size:14px;'>"
        f"<p>{html.escape(loc['greeting'])} <strong>{html.escape(farmer_name)}</strong>,</p>"
        f"<p>{html.escape(loc['test_body'] + field_note)}</p>"
        f"<p><strong>{html.escape(loc['time_label'])}:</strong> {html.escape(ts_str)}</p>"
        f"<p><a href='{html.escape(dash_link)}' style='display:inline-block;background:#166534;color:#fff;text-decoration:none;padding:10px 16px;border-radius:8px;font-weight:bold;'>{html.escape(loc['cta'])}</a></p>"
        f"<p style='font-size:11px;color:#64748b;'>{html.escape(loc['footer'])}</p>"
        f"</div></div>"
    )
    content = {"language": lang, "subject": loc["test_subject"], "plain_text": plain_text, "html": html_body}

    outcome, detail = _deliver_email_record(
        db=db,
        farmer=farmer,
        to_email=to_email,
        notification_type="test_email",
        content=content,
        field_id=target_field.field_id if target_field else None,
        sender_fn=sender_fn,
        allow_dedup_skip=False,
    )
    masked = mask_email_address(to_email)
    return EmailDispatchSummary(
        attempted=1,
        sent=1 if outcome == "sent" else 0,
        failed=1 if outcome == "failed" else 0,
        skipped_duplicate=0,
        skipped_ineligible=0,
        skipped_simulated=0,
        message=f"Test email accepted by Resend for {masked}." if outcome == "sent" else f"Resend test email failed: {detail}",
    )


def _background_email_worker(farmer_id: str, alert_ids: List[str]) -> None:
    db = SessionLocal()
    try:
        farmer = db.query(Farmer).filter(Farmer.farmer_id == farmer_id).first()
        if not farmer or not alert_ids:
            return
        alerts = db.query(Alert).filter(Alert.id.in_(alert_ids), Alert.farmer_id == farmer_id).all()
        if alerts:
            dispatch_email_for_alerts(db, farmer, alerts)
    except Exception as exc:
        logger.warning("Background email worker error (farmer=%s): %s", farmer_id, _sanitize_error_message(exc))
    finally:
        db.close()


def _background_irrigation_email_worker(farmer_id: str, record_id: int, field_id: str) -> None:
    db = SessionLocal()
    try:
        farmer = db.query(Farmer).filter(Farmer.farmer_id == farmer_id).first()
        record = db.query(IrrigationHistory).filter(IrrigationHistory.id == record_id, IrrigationHistory.farmer_id == farmer_id).first()
        field = db.query(Field).filter(Field.field_id == field_id, Field.farmer_id == farmer_id).first()
        if farmer and record and field:
            dispatch_irrigation_update_email(db, farmer, record, field)
    except Exception as exc:
        logger.warning("Background irrigation email error (farmer=%s): %s", farmer_id, _sanitize_error_message(exc))
    finally:
        db.close()


def dispatch_email_for_alerts_async(farmer_id: str, alert_ids: List[str]) -> Optional[Future]:
    if not alert_ids:
        return None
    fut = _EMAIL_EXECUTOR.submit(_background_email_worker, farmer_id, list(alert_ids))
    with _EMAIL_FUTURES_LOCK:
        _EMAIL_FUTURES[:] = [f for f in _EMAIL_FUTURES if not f.done()]
        _EMAIL_FUTURES.append(fut)
    return fut


def dispatch_irrigation_email_async(farmer_id: str, record_id: int, field_id: str) -> Future:
    fut = _EMAIL_EXECUTOR.submit(_background_irrigation_email_worker, farmer_id, record_id, field_id)
    with _EMAIL_FUTURES_LOCK:
        _EMAIL_FUTURES[:] = [f for f in _EMAIL_FUTURES if not f.done()]
        _EMAIL_FUTURES.append(fut)
    return fut


def wait_for_pending_emails(timeout: float = 5.0) -> None:
    with _EMAIL_FUTURES_LOCK:
        pending = list(_EMAIL_FUTURES)
    for fut in pending:
        try:
            fut.result(timeout=timeout)
        except Exception:
            pass
