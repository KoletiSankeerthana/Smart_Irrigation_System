"""Server-Side Multilingual PDF Report Generation Service for KrishiJal.

Generates A4 PDF reports strictly scoped to the authenticated farmer's
PostgreSQL records (fields, sensor readings, irrigation history, water usage,
weather records, and alert lifecycle), supporting English, Hindi, and Kannada
with HarfBuzz Unicode shaping and embedded Matplotlib analytics charts.
Never invents missing readings, weather, or unmetered irrigation water volumes.
"""
from collections import defaultdict
from datetime import datetime, timezone
import io
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from fpdf import FPDF
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sqlalchemy.orm import Session

from app.models.alert import Alert
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import IrrigationHistory
from app.models.sensor import Sensor, SensorReading
from app.models.weather import WeatherData
from app.services.sensor_service import classify_sensor_effective_status
from app.services.sustainability_analytics_service import compute_sustainability_analytics
from app.services.threshold_utils import resolve_field_thresholds

VALID_REPORT_TYPES = {
    "field_monitoring",
    "irrigation_history",
    "water_usage",
    "soil_moisture_analytics",
    "alert_summary",
    "comprehensive_farmer",
    "sustainability_analytics",
}

MAX_PDF_TABLE_ROWS = 80
_WINDOWS_NIRMALA_FONT = r"C:\Windows\Fonts\Nirmala.ttc"
_LINUX_BASE_FONTS = [
    (
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    ),
    (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ),
    (
        "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ),
]
_LINUX_INDIC_FALLBACKS = [
    ("NotoDeva", "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"),
    ("NotoKannada", "/usr/share/fonts/truetype/noto/NotoSansKannada-Regular.ttf"),
]
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

_PDF_LOCALE: Dict[str, Dict[str, Any]] = {
    "en": {
        "brand": "KrishiJal Smart Irrigation",
        "tagline": "AI-Powered Smart Irrigation & Predictive Water Management",
        "generated_at": "Generated (UTC)",
        "date_range": "Date Range",
        "all_dates": "All Recorded Dates",
        "scope_field": "Field Scope",
        "all_fields": "All Registered Fields",
        "page_label": "Page",
        "of_label": "of",
        "farmer_section": "Farmer & Scope Details",
        "farmer_name": "Farmer",
        "location": "Location",
        "fields_count": "Registered Fields",
        "unavailable": "Unavailable",
        "unmetered": "Unavailable (Not Metered)",
        "actual_iot": "Actual IoT",
        "simulated": "Simulated",
        "yes": "Yes",
        "no": "No",
        "summary_section": "Executive Summary",
        "fields_section": "Registered Fields & Live Sensor Status",
        "moisture_section": "Soil Moisture Analytics & Recorded Readings",
        "water_section": "Water Usage & Field Comparison",
        "irrigation_section": "Irrigation History Log",
        "weather_section": "Recorded Weather Conditions",
        "alerts_section": "Alerts & Lifecycle Summary",
        "empty_notice": "No database records were found for the selected report filters. Missing values are omitted rather than estimated.",
        "water_unmetered_note": "Note: Unmetered irrigation cycles are marked Unavailable and excluded from recorded liters totals.",
        "status_online": "Online",
        "status_stale": "Stale (>6h)",
        "status_offline": "Offline",
        "sev_critical": "Critical",
        "sev_high": "High",
        "sev_medium": "Medium",
        "sev_low": "Low",
        "alert_active": "Active",
        "alert_acknowledged": "Acknowledged",
        "alert_resolved": "Resolved",
        "alert_dismissed": "Dismissed",
        "src_rule": "Rule Engine",
        "src_ml": "ML Model",
        "report_titles": {
            "field_monitoring": "Field Monitoring Report",
            "irrigation_history": "Irrigation History Report",
            "water_usage": "Water Usage Analytics Report",
            "soil_moisture_analytics": "Soil Moisture Analytics Report",
            "alert_summary": "Alert Summary Report",
            "comprehensive_farmer": "Comprehensive Farmer Report",
            "sustainability_analytics": "Sustainability & Water Conservation Report",
        },
        "sustainability_section": "Water Conservation & Sustainability Comparison",
        "sustainability_crop_section": "Crop-Wise Water & Frequency Summary",
        "sustainability_recommendations": "Explainable Water Management Recommendations",
        "sustainability_limitations": "Data Completeness & Methodology Limitations",
        "sus_actual_recorded": "Actual Metered Usage",
        "sus_estimated_req": "Estimated Agronomic Req.",
        "sus_ml_predicted": "ML-Predicted Volume",
        "sus_potential_opp": "Computed Optimization Gap (Est.)",
        "sus_completeness": "Metered Data Completeness",
        "sus_unverified_disclaimer": "Note: Differences between actual and estimated/ML volumes represent potential optimization opportunities only and are NOT verified measured water savings.",
        "sus_col_actual": "Actual (L)",
        "sus_col_est": "Estimated (L)",
        "sus_col_ml": "ML Pred (L)",
        "sus_col_opp": "Gap / Opp (L)",
        "sus_col_freq": "Cycles",
        "sus_col_seasonal": "Seasonal ETc (L)",
        "kpis": {
            "total_readings": "Total Readings",
            "actual_vs_sim": "Actual / Simulated",
            "avg_moisture": "Mean Soil Moisture",
            "min_max_moisture": "Min / Max Moisture",
            "irrigation_cycles": "Irrigation Cycles",
            "metered_water": "Metered Water Total",
            "active_alerts": "Active Alerts",
            "resolved_alerts": "Resolved Alerts",
        },
        "cols": {
            "field": "Field",
            "crop": "Crop",
            "thresholds": "Thresholds",
            "sensor_status": "Sensor Status",
            "latest_moisture": "Latest Moisture",
            "timestamp": "Timestamp (UTC)",
            "moisture": "Moisture",
            "soil_temp": "Soil Temp",
            "ph": "pH",
            "source": "Source",
            "duration": "Duration",
            "water": "Water (L)",
            "status": "Status",
            "weather": "Condition / Temp",
            "rain": "Rain Prob / mm",
            "severity": "Severity",
            "title": "Alert Title",
            "action": "Recommendation",
        },
    },
    "hi": {
        "brand": "कृषिजल स्मार्ट सिंचाई",
        "tagline": "AI आधारित स्मार्ट सिंचाई एवं जल प्रबंधन प्रणाली",
        "generated_at": "निर्माण समय (UTC)",
        "date_range": "तिथि सीमा",
        "all_dates": "सभी दर्ज तिथियां",
        "scope_field": "खेत चयन",
        "all_fields": "सभी पंजीकृत खेत",
        "page_label": "पृष्ठ",
        "of_label": "/",
        "farmer_section": "किसान और रिपोर्ट विवरण",
        "farmer_name": "किसान",
        "location": "स्थान",
        "fields_count": "पंजीकृत खेत",
        "unavailable": "उपलब्ध नहीं",
        "unmetered": "उपलब्ध नहीं (मापित नहीं)",
        "actual_iot": "वास्तविक IoT",
        "simulated": "सिमुलेटेड",
        "yes": "हाँ",
        "no": "नहीं",
        "summary_section": "सारांश आंकड़े",
        "fields_section": "पंजीकृत खेत और सेंसर स्थिति",
        "moisture_section": "मृदा नमी विश्लेषण और रीडिंग",
        "water_section": "पानी उपयोग और खेत तुलना",
        "irrigation_section": "सिंचाई इतिहास तालिका",
        "weather_section": "दर्ज मौसम जानकारी",
        "alerts_section": "अलर्ट और स्थिति सारांश",
        "empty_notice": "चयनित फ़िल्टर के लिए कोई डेटाबेस रिकॉर्ड नहीं मिला। अनुपलब्ध मान अनुमानित नहीं किए जाते।",
        "water_unmetered_note": "नोट: बिना मीटर वाले सिंचाई चक्र उपलब्ध नहीं के रूप में चिह्नित हैं और कुल लीटर में शामिल नहीं हैं।",
        "status_online": "ऑनलाइन",
        "status_stale": "पुराना (>6h)",
        "status_offline": "ऑफ़लाइन",
        "sev_critical": "गंभीर",
        "sev_high": "उच्च",
        "sev_medium": "मध्यम",
        "sev_low": "कम",
        "alert_active": "सक्रिय",
        "alert_acknowledged": "स्वीकृत",
        "alert_resolved": "हल",
        "alert_dismissed": "खारिज",
        "src_rule": "नियम इंजन",
        "src_ml": "ML मॉडल",
        "report_titles": {
            "field_monitoring": "खेत निगरानी रिपोर्ट",
            "irrigation_history": "सिंचाई इतिहास रिपोर्ट",
            "water_usage": "पानी उपयोग विश्लेषण रिपोर्ट",
            "soil_moisture_analytics": "मृदा नमी विश्लेषण रिपोर्ट",
            "alert_summary": "अलर्ट सारांश रिपोर्ट",
            "comprehensive_farmer": "संपूर्ण किसान रिपोर्ट",
            "sustainability_analytics": "जल संरक्षण एवं सतत सिंचाई रिपोर्ट",
        },
        "sustainability_section": "जल संरक्षण एवं वास्तविक बनाम अनुमानित तुलना",
        "sustainability_crop_section": "फसल-वार पानी उपयोग एवं सिंचाई आवृत्ति",
        "sustainability_recommendations": "व्याख्यात्मक जल प्रबंधन सुझाव",
        "sustainability_limitations": "डेटा पूर्णता एवं सीमाएं",
        "sus_actual_recorded": "वास्तविक मापित उपयोग",
        "sus_estimated_req": "अनुमानित कृषि आवश्यकता",
        "sus_ml_predicted": "ML अनुमानित मात्रा",
        "sus_potential_opp": "अनुमानित बचत अवसर अंतर",
        "sus_completeness": "मापित डेटा पूर्णता",
        "sus_unverified_disclaimer": "नोट: वास्तविक और अनुमानित/ML मात्रा के बीच का अंतर केवल संभावित सुधार अवसर है, सत्यापित मापी गई बचत नहीं।",
        "sus_col_actual": "वास्तविक (L)",
        "sus_col_est": "अनुमानित (L)",
        "sus_col_ml": "ML अनुमान (L)",
        "sus_col_opp": "अंतर / अवसर (L)",
        "sus_col_freq": "चक्र",
        "sus_col_seasonal": "मौसमी ETc (L)",
        "kpis": {
            "total_readings": "कुल रीडिंग",
            "actual_vs_sim": "वास्तविक / सिमुलेटेड",
            "avg_moisture": "औसत मृदा नमी",
            "min_max_moisture": "न्यूनतम / अधिकतम नमी",
            "irrigation_cycles": "सिंचाई चक्र",
            "metered_water": "कुल मापित पानी",
            "active_alerts": "सक्रिय अलर्ट",
            "resolved_alerts": "हल अलर्ट",
        },
        "cols": {
            "field": "खेत",
            "crop": "फसल",
            "thresholds": "सीमा",
            "sensor_status": "सेंसर स्थिति",
            "latest_moisture": "ताज़ा नमी",
            "timestamp": "समय (UTC)",
            "moisture": "नमी",
            "soil_temp": "मृदा ताप",
            "ph": "pH",
            "source": "स्रोत",
            "duration": "अवधि",
            "water": "पानी (L)",
            "status": "स्थिति",
            "weather": "मौसम / तापमान",
            "rain": "वर्षा संभावना",
            "severity": "गंभीरता",
            "title": "अलर्ट विवरण",
            "action": "सुझाव",
        },
    },
    "kn": {
        "brand": "ಕೃಷಿಜಲ ಸ್ಮಾರ್ಟ್ ನೀರಾವರಿ",
        "tagline": "AI ಆಧಾರಿತ ಸ್ಮಾರ್ಟ್ ನೀರಾವರಿ ಮತ್ತು ನೀರಿನ ನಿರ್ವಹಣಾ ವ್ಯವಸ್ಥೆ",
        "generated_at": "ರಚಿಸಿದ ಸಮಯ (UTC)",
        "date_range": "ದಿನಾಂಕ ವ್ಯಾಪ್ತಿ",
        "all_dates": "ಎಲ್ಲಾ ದಾಖಲಾದ ದಿನಾಂಕಗಳು",
        "scope_field": "ಜಮೀನು ಆಯ್ಕೆ",
        "all_fields": "ಎಲ್ಲಾ ನೋಂದಾಯಿತ ಜಮೀನುಗಳು",
        "page_label": "ಪುಟ",
        "of_label": "/",
        "farmer_section": "ರೈತ ಮತ್ತು ವರದಿ ವಿವರಗಳು",
        "farmer_name": "ರೈತ",
        "location": "ಸ್ಥಳ",
        "fields_count": "ನೋಂದಾಯಿತ ಜಮೀನುಗಳು",
        "unavailable": "ಲಭ್ಯವಿಲ್ಲ",
        "unmetered": "ಲಭ್ಯವಿಲ್ಲ (ಅಳತೆ ಇಲ್ಲ)",
        "actual_iot": "ನೈಜ IoT",
        "simulated": "ಸಿಮ್ಯುಲೇಟೆಡ್",
        "yes": "ಹೌದು",
        "no": "ಇಲ್ಲ",
        "summary_section": "ಮುಖ್ಯ ಸಾರಾಂಶ",
        "fields_section": "ಜಮೀನುಗಳು ಮತ್ತು ಸೆನ್ಸರ್ ಸ್ಥಿತಿ",
        "moisture_section": "ಮಣ್ಣಿನ ತೇವಾಂಶ ವಿಶ್ಲೇಷಣೆ ಮತ್ತು ದಾಖಲೆಗಳು",
        "water_section": "ನೀರಿನ ಬಳಕೆ ಮತ್ತು ಜಮೀನು ಹೋಲಿಕೆ",
        "irrigation_section": "ನೀರಾವರಿ ಇತಿಹಾಸ ಪಟ್ಟಿ",
        "weather_section": "ದಾಖಲಾದ ಹವಾಮಾನ ಮಾಹಿತಿ",
        "alerts_section": "ಎಚ್ಚರಿಕೆ ಮತ್ತು ಸ್ಥಿತಿ ಸಾರಾಂಶ",
        "empty_notice": "ಆಯ್ಕೆಮಾಡಿದ ಫಿಲ್ಟರ್‌ಗಳಿಗೆ ಯಾವುದೇ ಡೇಟಾಬೇಸ್ ದಾಖಲೆಗಳು ಕಂಡುಬಂದಿಲ್ಲ. ಲಭ್ಯವಿಲ್ಲದ ಮೌಲ್ಯಗಳನ್ನು ಅಂದಾಜು ಮಾಡಲಾಗುವುದಿಲ್ಲ.",
        "water_unmetered_note": "ಗಮನಿಸಿ: ಅಳತೆ ಇಲ್ಲದ ನೀರಾವರಿ ಚಕ್ರಗಳನ್ನು ಲಭ್ಯವಿಲ್ಲ ಎಂದು ಗುರುತಿಸಲಾಗಿದೆ ಮತ್ತು ಒಟ್ಟು ಲೀಟರ್‌ನಲ್ಲಿ ಸೇರಿಸಲಾಗಿಲ್ಲ.",
        "status_online": "ಆನ್‌ಲೈನ್",
        "status_stale": "ಹಳೆಯದು (>6h)",
        "status_offline": "ಆಫ್‌ಲೈನ್",
        "sev_critical": "ಗಂಭೀರ",
        "sev_high": "ಹೆಚ್ಚು",
        "sev_medium": "ಮಧ್ಯಮ",
        "sev_low": "ಕಡಿಮೆ",
        "alert_active": "ಸಕ್ರಿಯ",
        "alert_acknowledged": "ದೃಢೀಕೃತ",
        "alert_resolved": "ಪರಿಹೃತ",
        "alert_dismissed": "ತಿರಸ್ಕೃತ",
        "src_rule": "ನಿಯಮ ಎಂಜಿನ್",
        "src_ml": "ML ಮಾದರಿ",
        "report_titles": {
            "field_monitoring": "ಜಮೀನು ಮೇಲ್ವಿಚಾರಣೆ ವರದಿ",
            "irrigation_history": "ನೀರಾವರಿ ಇತಿಹಾಸ ವರದಿ",
            "water_usage": "ನೀರಿನ ಬಳಕೆ ವಿಶ್ಲೇಷಣೆ ವರದಿ",
            "soil_moisture_analytics": "ಮಣ್ಣಿನ ತೇವಾಂಶ ವಿಶ್ಲೇಷಣೆ ವರದಿ",
            "alert_summary": "ಎಚ್ಚರಿಕೆ ಸಾರಾಂಶ ವರದಿ",
            "comprehensive_farmer": "ಸಮಗ್ರ ರೈತ ವರದಿ",
            "sustainability_analytics": "ಜಲ ಸಂರಕ್ಷಣೆ ಮತ್ತು ಸುಸ್ಥಿರ ನೀರಾವರಿ ವರದಿ",
        },
        "sustainability_section": "ಜಲ ಸಂರಕ್ಷಣೆ ಮತ್ತು ನೈಜ vs ಅಂದಾಜು ಹೋಲಿಕೆ",
        "sustainability_crop_section": "ಬೆಳೆ-ವಾರು ನೀರಿನ ಬಳಕೆ ಮತ್ತು ಆವರ್ತನ ಸಾರಾಂಶ",
        "sustainability_recommendations": "ವಿವರಣಾತ್ಮಕ ಜಲ ನಿರ್ವಹಣಾ ಶಿಫಾರಸುಗಳು",
        "sustainability_limitations": "ದತ್ತಾಂಶ ಪೂರ್ಣತೆ ಮತ್ತು ಮಿತಿಗಳು",
        "sus_actual_recorded": "ನೈಜ ಅಳತೆ ಬಳಕೆ",
        "sus_estimated_req": "ಅಂದಾಜು ಕೃಷಿ ಅಗತ್ಯ",
        "sus_ml_predicted": "ML ಅಂದಾಜಿತ ಪ್ರಮಾಣ",
        "sus_potential_opp": "ಅಂದಾಜು ಉಳಿತಾಯ ಅವಕಾಶ ವ್ಯತ್ಯಾಸ",
        "sus_completeness": "ಅಳತೆ ದತ್ತಾಂಶ ಪೂರ್ಣತೆ",
        "sus_unverified_disclaimer": "ಗಮನಿಸಿ: ನೈಜ ಮತ್ತು ಅಂದಾಜು/ML ಪ್ರಮಾಣಗಳ ನಡುವಿನ ವ್ಯತ್ಯಾಸವು ಸಂಭಾವ್ಯ ಸುಧಾರಣಾ ಅವಕಾಶ ಮಾತ್ರ; ಇದು ಪರಿಶೀಲಿಸಿದ ಅಳತೆ ಉಳಿತಾಯವಲ್ಲ.",
        "sus_col_actual": "ನೈಜ (L)",
        "sus_col_est": "ಅಂದಾಜು (L)",
        "sus_col_ml": "ML ಅಂದಾಜು (L)",
        "sus_col_opp": "ವ್ಯತ್ಯಾಸ (L)",
        "sus_col_freq": "ಚಕ್ರಗಳು",
        "sus_col_seasonal": "ಋತುಮಾನ ETc (L)",
        "kpis": {
            "total_readings": "ಒಟ್ಟು ಮಾಪನಗಳು",
            "actual_vs_sim": "ನೈಜ / ಸಿಮ್ಯುಲೇಟೆಡ್",
            "avg_moisture": "ಸರಾಸರಿ ಮಣ್ಣಿನ ತೇವಾಂಶ",
            "min_max_moisture": "ಕನಿಷ್ಠ / ಗರಿಷ್ಠ ತೇವಾಂಶ",
            "irrigation_cycles": "ನೀರಾವರಿ ಚಕ್ರಗಳು",
            "metered_water": "ಅಳತೆ ಮಾಡಿದ ಒಟ್ಟು ನೀರು",
            "active_alerts": "ಸಕ್ರಿಯ ಎಚ್ಚರಿಕೆಗಳು",
            "resolved_alerts": "ಪರಿಹರಿಸಿದ ಎಚ್ಚರಿಕೆಗಳು",
        },
        "cols": {
            "field": "ಜಮೀನು",
            "crop": "ಬೆಳೆ",
            "thresholds": "ಮಿತಿ",
            "sensor_status": "ಸೆನ್ಸರ್ ಸ್ಥಿತಿ",
            "latest_moisture": "ಇತ್ತೀಚಿನ ತೇವಾಂಶ",
            "timestamp": "ಸಮಯ (UTC)",
            "moisture": "ತೇವಾಂಶ",
            "soil_temp": "ಮಣ್ಣಿನ ತಾಪ",
            "ph": "pH",
            "source": "ಮೂಲ",
            "duration": "ಅವಧಿ",
            "water": "ನೀರು (L)",
            "status": "ಸ್ಥಿತಿ",
            "weather": "ಹವಾಮಾನ / ತಾಪ",
            "rain": "ಮಳೆ ಸಂಭವ",
            "severity": "ತೀವ್ರತೆ",
            "title": "ಎಚ್ಚರಿಕೆ ಶೀರ್ಷಿಕೆ",
            "action": "ಶಿಫಾರಸು",
        },
    },
}


def _normalize_lang(language: Optional[str]) -> str:
    code = (language or "en").strip().lower()
    if code in ("hi", "kn"):
        return code
    return "en"


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _fmt_dt(dt: Optional[datetime], fallback: str) -> str:
    utc_dt = _ensure_utc(dt)
    if utc_dt is None:
        return fallback
    return utc_dt.strftime("%Y-%m-%d %H:%M UTC")


def _truncate(text: Optional[str], max_len: int = 80) -> str:
    clean = " ".join(str(text or "").split())
    if len(clean) <= max_len:
        return clean
    return clean[: max_len - 3] + "..."


class _KrishiJalPdf(FPDF):
    def __init__(self, loc: Dict[str, Any], report_title: str, generated_str: str):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.loc = loc
        self.report_title = report_title
        self.generated_str = generated_str
        self.has_unicode_font = False
        self.unicode_font_family = "Nirmala"
        self.set_auto_page_break(auto=True, margin=16)
        self.set_margins(12, 16, 12)
        self.alias_nb_pages()

        if os.path.exists(_WINDOWS_NIRMALA_FONT):
            self.set_text_shaping(True)
            self.add_font("Nirmala", "", _WINDOWS_NIRMALA_FONT)
            self.add_font("Nirmala", "B", _WINDOWS_NIRMALA_FONT)
            self.unicode_font_family = "Nirmala"
            self.has_unicode_font = True
        else:
            for reg_path, bold_path in _LINUX_BASE_FONTS:
                if os.path.exists(reg_path):
                    self.set_text_shaping(True)
                    self.add_font("KrishiUnicode", "", reg_path)
                    self.add_font("KrishiUnicode", "B", bold_path if os.path.exists(bold_path) else reg_path)
                    self.unicode_font_family = "KrishiUnicode"
                    self.has_unicode_font = True
                    fallback_names = []
                    for fb_name, fb_path in _LINUX_INDIC_FALLBACKS:
                        if os.path.exists(fb_path):
                            self.add_font(fb_name, "", fb_path)
                            fallback_names.append(fb_name)
                    if fallback_names and hasattr(self, "set_fallback_fonts"):
                        self.set_fallback_fonts(fallback_names)
                    break

    def use_font(self, style: str = "", size: int = 9) -> None:
        if self.has_unicode_font:
            self.set_font(self.unicode_font_family, style, size)
        else:
            self.set_font("Helvetica", style, size)

    def safe_text(self, text: Any) -> str:
        val = str(text if text is not None else "")
        if self.has_unicode_font:
            return val
        return val.encode("latin-1", "replace").decode("latin-1")

    def header(self) -> None:
        self.set_fill_color(22, 56, 38)
        self.rect(0, 0, 210, 22, "F")
        self.set_text_color(255, 255, 255)
        self.set_xy(12, 4)
        self.use_font("B", 13)
        self.cell(110, 6, self.safe_text(self.loc["brand"]))
        self.set_xy(12, 11)
        self.use_font("", 8)
        self.set_text_color(200, 240, 215)
        self.cell(110, 5, self.safe_text(self.loc["tagline"]))

        self.set_xy(120, 4)
        self.set_text_color(255, 255, 255)
        self.use_font("B", 10)
        self.cell(78, 6, self.safe_text(self.report_title), align="R")
        self.set_xy(120, 11)
        self.use_font("", 7)
        self.set_text_color(210, 235, 220)
        self.cell(78, 5, self.safe_text(f"{self.loc['generated_at']}: {self.generated_str}"), align="R")

        self.set_text_color(15, 23, 42)
        self.set_y(27)

    def footer(self) -> None:
        self.set_y(-12)
        self.set_draw_color(226, 232, 240)
        self.line(12, self.get_y(), 198, self.get_y())
        self.set_y(-10)
        self.use_font("", 8)
        self.set_text_color(100, 116, 139)
        self.cell(120, 6, self.safe_text(f"{self.loc['brand']} | {self.generated_str}"))
        self.cell(
            66,
            6,
            self.safe_text(f"{self.loc['page_label']} {self.page_no()} {self.loc['of_label']} {{nb}}"),
            align="R",
        )

    def section_heading(self, title: str) -> None:
        if self.get_y() > 258:
            self.add_page()
        self.ln(2)
        self.set_fill_color(236, 253, 245)
        self.set_draw_color(16, 185, 129)
        self.set_text_color(6, 78, 59)
        self.use_font("B", 10)
        self.cell(186, 7, self.safe_text(f"  {title}"), border="L", fill=True, new_x="LMARGIN", new_y="NEXT")
        self.set_text_color(15, 23, 42)
        self.ln(1.5)

    def draw_kv_grid(self, pairs: List[Tuple[str, str]]) -> None:
        col_w = 91
        for idx in range(0, len(pairs), 2):
            if self.get_y() > 266:
                self.add_page()
            y0 = self.get_y()
            row_items = pairs[idx : idx + 2]
            for j, (k, v) in enumerate(row_items):
                x0 = 12 + j * (col_w + 4)
                self.set_fill_color(248, 250, 252)
                self.set_draw_color(226, 232, 240)
                self.rect(x0, y0, col_w, 12, "DF")
                self.set_xy(x0 + 2.5, y0 + 1.5)
                self.use_font("", 7)
                self.set_text_color(100, 116, 139)
                self.cell(col_w - 5, 3.5, self.safe_text(k))
                self.set_xy(x0 + 2.5, y0 + 5.5)
                self.use_font("B", 9)
                self.set_text_color(15, 23, 42)
                self.cell(col_w - 5, 5, self.safe_text(_truncate(v, 44)))
            self.set_y(y0 + 14)

    def draw_table(self, headers: List[str], col_widths: List[float], rows: List[List[str]]) -> None:
        if not rows:
            return
        total_w = sum(col_widths)
        # Render header
        def _render_hdr():
            self.set_fill_color(22, 101, 52)
            self.set_text_color(255, 255, 255)
            self.use_font("B", 8)
            for h, w in zip(headers, col_widths):
                self.cell(w, 6.5, self.safe_text(_truncate(h, 24)), border=1, fill=True)
            self.ln()
            self.set_text_color(15, 23, 42)

        if self.get_y() > 258:
            self.add_page()
        _render_hdr()

        for r_idx, row in enumerate(rows):
            if self.get_y() > 268:
                self.add_page()
                _render_hdr()
            fill = (r_idx % 2 == 1)
            self.set_fill_color(248, 250, 252)
            self.use_font("", 7)
            for val, w in zip(row, col_widths):
                max_chars = max(8, int(w * 0.62))
                self.cell(w, 6, self.safe_text(_truncate(val, max_chars)), border=1, fill=fill)
            self.ln()
        _ = total_w


def _build_moisture_chart_png(readings: List[SensorReading]) -> Optional[io.BytesIO]:
    if not readings:
        return None
    chron = sorted(readings, key=lambda r: _ensure_utc(r.reading_timestamp) or datetime.now(timezone.utc))[-80:]
    actual_x, actual_y, sim_x, sim_y = [], [], [], []
    for r in chron:
        ts = _ensure_utc(r.reading_timestamp)
        if ts is None or r.soil_moisture is None:
            continue
        if r.is_simulated:
            sim_x.append(ts)
            sim_y.append(float(r.soil_moisture))
        else:
            actual_x.append(ts)
            actual_y.append(float(r.soil_moisture))

    if not actual_x and not sim_x:
        return None

    fig, ax = plt.subplots(figsize=(7.2, 2.5), dpi=150)
    try:
        if actual_x:
            ax.plot(actual_x, actual_y, marker="o", markersize=3.5, linewidth=1.6, color="#15803d", label="Actual IoT (% VWC)")
        if sim_x:
            ax.plot(sim_x, sim_y, marker="s", markersize=3.0, linestyle="--", linewidth=1.3, color="#d97706", label="Simulated (% VWC)")
        ax.set_ylim(0, 105)
        ax.set_title("Recorded Soil Moisture Timeline (% VWC)", fontsize=9.5, fontweight="bold")
        ax.set_ylabel("% VWC", fontsize=8)
        ax.grid(True, linestyle=":", alpha=0.5)
        ax.legend(fontsize=7.5, loc="upper right")
        fig.autofmt_xdate(rotation=25)
        plt.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=150)
        buf.seek(0)
        return buf
    finally:
        plt.close(fig)


def _build_sustainability_chart_png(field_comparisons: List[Dict[str, Any]]) -> Optional[io.BytesIO]:
    plot_rows = [
        fc for fc in field_comparisons
        if fc.get("actual_recorded_water_liters") is not None
        or fc.get("estimated_requirement_liters") is not None
        or fc.get("ml_predicted_volume_liters") is not None
    ]
    if not plot_rows:
        return None

    plot_rows = plot_rows[:8]
    labels = [str(fc.get("field_name") or fc.get("field_id"))[:16] for fc in plot_rows]
    x = list(range(len(labels)))
    width = 0.25

    fig, ax = plt.subplots(figsize=(7.2, 2.5), dpi=150)
    try:
        actual_bars = [
            (idx - width, float(fc["actual_recorded_water_liters"]))
            for idx, fc in enumerate(plot_rows)
            if fc.get("actual_recorded_water_liters") is not None
        ]
        est_bars = [
            (idx, float(fc["estimated_requirement_liters"]))
            for idx, fc in enumerate(plot_rows)
            if fc.get("estimated_requirement_liters") is not None
        ]
        ml_bars = [
            (idx + width, float(fc["ml_predicted_volume_liters"]))
            for idx, fc in enumerate(plot_rows)
            if fc.get("ml_predicted_volume_liters") is not None
        ]

        if actual_bars:
            ax.bar([p[0] for p in actual_bars], [p[1] for p in actual_bars], width=width, color="#0d9488", label="Actual Metered (L)")
        if est_bars:
            ax.bar([p[0] for p in est_bars], [p[1] for p in est_bars], width=width, color="#2563eb", label="Estimated ETc Req (L)")
        if ml_bars:
            ax.bar([p[0] for p in ml_bars], [p[1] for p in ml_bars], width=width, color="#7c3aed", label="ML Predicted (L)")

        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=20, fontsize=7.5)
        ax.set_ylabel("Liters (L)", fontsize=8)
        ax.set_title("Actual Metered vs Estimated vs ML-Predicted Water Volume (L)", fontsize=9.2, fontweight="bold")
        ax.grid(True, axis="y", linestyle=":", alpha=0.5)
        ax.legend(fontsize=7.2, loc="upper right")
        plt.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=150)
        buf.seek(0)
        return buf
    finally:
        plt.close(fig)


def _build_water_chart_png(irrigation_records: List[IrrigationHistory]) -> Optional[io.BytesIO]:
    metered = [r for r in irrigation_records if r.water_volume_liters is not None]
    if not metered:
        return None

    buckets: Dict[str, float] = defaultdict(float)
    for r in metered:
        dt = _ensure_utc(r.started_at) or datetime.now(timezone.utc)
        buckets[dt.strftime("%Y-%m-%d")] += float(r.water_volume_liters)

    labels = sorted(buckets.keys())[-14:]
    vals = [round(buckets[k], 1) for k in labels]
    if not labels:
        return None

    fig, ax = plt.subplots(figsize=(7.2, 2.4), dpi=150)
    try:
        ax.bar(labels, vals, color="#0d9488", width=0.55)
        ax.set_title("Recorded Metered Water Consumption by Date (Liters)", fontsize=9.5, fontweight="bold")
        ax.set_ylabel("Liters (L)", fontsize=8)
        ax.grid(True, axis="y", linestyle=":", alpha=0.5)
        plt.xticks(rotation=25, fontsize=7.5)
        plt.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=150)
        buf.seek(0)
        return buf
    finally:
        plt.close(fig)


def _build_sustainability_chart_png(field_comparisons: List[Dict[str, Any]]) -> Optional[io.BytesIO]:
    plot_rows = [
        fc for fc in field_comparisons
        if fc.get("actual_recorded_water_liters") is not None
        or fc.get("estimated_requirement_liters") is not None
        or fc.get("ml_predicted_volume_liters") is not None
    ]
    if not plot_rows:
        return None

    plot_rows = plot_rows[:8]
    labels = [str(fc.get("field_name") or fc.get("field_id"))[:16] for fc in plot_rows]
    x = list(range(len(labels)))
    width = 0.25

    fig, ax = plt.subplots(figsize=(7.2, 2.5), dpi=150)
    try:
        actual_bars = [
            (idx - width, float(fc["actual_recorded_water_liters"]))
            for idx, fc in enumerate(plot_rows)
            if fc.get("actual_recorded_water_liters") is not None
        ]
        est_bars = [
            (idx, float(fc["estimated_requirement_liters"]))
            for idx, fc in enumerate(plot_rows)
            if fc.get("estimated_requirement_liters") is not None
        ]
        ml_bars = [
            (idx + width, float(fc["ml_predicted_volume_liters"]))
            for idx, fc in enumerate(plot_rows)
            if fc.get("ml_predicted_volume_liters") is not None
        ]

        if actual_bars:
            ax.bar([p[0] for p in actual_bars], [p[1] for p in actual_bars], width=width, color="#0d9488", label="Actual Metered (L)")
        if est_bars:
            ax.bar([p[0] for p in est_bars], [p[1] for p in est_bars], width=width, color="#2563eb", label="Estimated ETc Req (L)")
        if ml_bars:
            ax.bar([p[0] for p in ml_bars], [p[1] for p in ml_bars], width=width, color="#7c3aed", label="ML Predicted (L)")

        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=20, fontsize=7.5)
        ax.set_ylabel("Liters (L)", fontsize=8)
        ax.set_title("Actual Metered vs Estimated vs ML-Predicted Water Volume (L)", fontsize=9.2, fontweight="bold")
        ax.grid(True, axis="y", linestyle=":", alpha=0.5)
        ax.legend(fontsize=7.2, loc="upper right")
        plt.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=150)
        buf.seek(0)
        return buf
    finally:
        plt.close(fig)


def _resolve_date_bounds(
    start_date: Optional[datetime],
    end_date: Optional[datetime],
) -> Tuple[Optional[datetime], Optional[datetime]]:
    s_utc = _ensure_utc(start_date)
    e_utc = _ensure_utc(end_date)
    if s_utc and e_utc and s_utc > e_utc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date range: start_date must be earlier than or equal to end_date.",
        )
    return s_utc, e_utc


def generate_farmer_pdf_report(
    db: Session,
    farmer: Farmer,
    report_type: str,
    field_id: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    language: Optional[str] = None,
) -> Tuple[bytes, str]:
    """Generate an authenticated, farmer-scoped A4 PDF report as raw bytes and safe filename."""
    rtype = (report_type or "").strip().lower()
    if rtype not in VALID_REPORT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid report_type '{report_type}'. Expected one of: {', '.join(sorted(VALID_REPORT_TYPES))}.",
        )

    s_utc, e_utc = _resolve_date_bounds(start_date, end_date)
    lang = _normalize_lang(language or farmer.preferred_language)
    loc = _PDF_LOCALE.get(lang, _PDF_LOCALE["en"])
    now_utc = datetime.now(timezone.utc)

    # Strictly load authenticated farmer's owned fields
    farmer_fields = (
        db.query(Field)
        .filter(Field.farmer_id == farmer.farmer_id)
        .order_by(Field.field_name.asc())
        .all()
    )
    fields_by_id = {f.field_id: f for f in farmer_fields}

    selected_field: Optional[Field] = None
    clean_fid = (field_id or "").strip()
    if clean_fid and clean_fid.lower() != "all":
        selected_field = fields_by_id.get(clean_fid)
        if not selected_field:
            other_field = db.query(Field).filter(Field.field_id == clean_fid).first()
            if other_field:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: You do not own the requested field.",
                )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Field '{clean_fid}' not found.",
            )
        scoped_fields = [selected_field]
    else:
        scoped_fields = farmer_fields

    scoped_fids = [f.field_id for f in scoped_fields]

    # Query PostgreSQL telemetry, irrigation, weather, and alerts scoped to farmer & selected fields
    readings: List[SensorReading] = []
    irrigation_rows: List[IrrigationHistory] = []
    weather_rows: List[WeatherData] = []
    alert_rows: List[Alert] = []
    sensors_by_field: Dict[str, List[Sensor]] = defaultdict(list)

    if scoped_fids:
        for sen in db.query(Sensor).filter(Sensor.field_id.in_(scoped_fids)).all():
            sensors_by_field[sen.field_id].append(sen)

        rq = db.query(SensorReading).filter(SensorReading.field_id.in_(scoped_fids))
        if s_utc:
            rq = rq.filter(SensorReading.reading_timestamp >= s_utc)
        if e_utc:
            rq = rq.filter(SensorReading.reading_timestamp <= e_utc)
        readings = rq.order_by(SensorReading.reading_timestamp.desc()).limit(500).all()

        iq = db.query(IrrigationHistory).filter(
            IrrigationHistory.farmer_id == farmer.farmer_id,
            IrrigationHistory.field_id.in_(scoped_fids),
        )
        if s_utc:
            iq = iq.filter(IrrigationHistory.started_at >= s_utc)
        if e_utc:
            iq = iq.filter(IrrigationHistory.started_at <= e_utc)
        irrigation_rows = iq.order_by(IrrigationHistory.started_at.desc()).limit(300).all()

        wq = db.query(WeatherData).filter(WeatherData.field_id.in_(scoped_fids))
        if s_utc:
            wq = wq.filter(WeatherData.forecast_timestamp >= s_utc)
        if e_utc:
            wq = wq.filter(WeatherData.forecast_timestamp <= e_utc)
        weather_rows = wq.order_by(WeatherData.forecast_timestamp.desc()).limit(100).all()

        aq = db.query(Alert).filter(
            Alert.farmer_id == farmer.farmer_id,
            Alert.field_id.in_(scoped_fids),
        )
        if s_utc:
            aq = aq.filter(Alert.detected_at >= s_utc)
        if e_utc:
            aq = aq.filter(Alert.detected_at <= e_utc)
        alert_rows = aq.order_by(Alert.detected_at.desc()).limit(200).all()

    # Compute exact factual aggregates (never invent missing quantities)
    moisture_vals = [float(r.soil_moisture) for r in readings if r.soil_moisture is not None]
    actual_r_count = sum(1 for r in readings if not r.is_simulated)
    sim_r_count = sum(1 for r in readings if r.is_simulated)
    avg_moist = f"{round(sum(moisture_vals) / len(moisture_vals), 1)}%" if moisture_vals else loc["unavailable"]
    min_max_moist = (
        f"{round(min(moisture_vals), 1)}% / {round(max(moisture_vals), 1)}%"
        if moisture_vals
        else loc["unavailable"]
    )

    metered_rows = [r for r in irrigation_rows if r.water_volume_liters is not None]
    total_metered_l = (
        f"{round(sum(float(r.water_volume_liters) for r in metered_rows), 1):,.1f} L"
        if metered_rows
        else loc["unavailable"]
    )
    active_alerts_cnt = sum(1 for a in alert_rows if a.status in ("active", "acknowledged"))
    resolved_alerts_cnt = sum(1 for a in alert_rows if a.status == "resolved")

    report_title = loc["report_titles"][rtype]
    gen_str = now_utc.strftime("%Y-%m-%d %H:%M UTC")
    pdf = _KrishiJalPdf(loc=loc, report_title=report_title, generated_str=gen_str)
    pdf.add_page()

    # 1. Farmer & Filter Scope Header
    pdf.section_heading(loc["farmer_section"])
    if s_utc or e_utc:
        range_label = f"{s_utc.strftime('%Y-%m-%d') if s_utc else '...'} to {e_utc.strftime('%Y-%m-%d') if e_utc else '...'}"
    else:
        range_label = loc["all_dates"]
    scope_label = f"{selected_field.field_name} ({selected_field.crop_type})" if selected_field else loc["all_fields"]
    loc_label = ", ".join(p for p in [farmer.village, farmer.district, farmer.state] if p) or loc["unavailable"]

    pdf.draw_kv_grid([
        (loc["farmer_name"], f"{farmer.farmer_name} ({farmer.farmer_id})"),
        (loc["location"], loc_label),
        (loc["scope_field"], scope_label),
        (loc["date_range"], range_label),
        (loc["fields_count"], str(len(scoped_fields))),
        (loc["generated_at"], gen_str),
    ])

    # 2. Executive Summary KPIs
    pdf.section_heading(loc["summary_section"])
    kpis = loc["kpis"]
    pdf.draw_kv_grid([
        (kpis["total_readings"], str(len(readings))),
        (kpis["actual_vs_sim"], f"{actual_r_count} / {sim_r_count}"),
        (kpis["avg_moisture"], avg_moist),
        (kpis["min_max_moisture"], min_max_moist),
        (kpis["irrigation_cycles"], str(len(irrigation_rows))),
        (kpis["metered_water"], total_metered_l),
        (kpis["active_alerts"], str(active_alerts_cnt)),
        (kpis["resolved_alerts"], str(resolved_alerts_cnt)),
    ])

    # Empty data handling banner when chosen dataset has zero records across report sections
    has_any_records = bool(readings or irrigation_rows or weather_rows or alert_rows)
    if (
        (rtype == "soil_moisture_analytics" and not readings)
        or (rtype == "irrigation_history" and not irrigation_rows)
        or (rtype == "water_usage" and not irrigation_rows)
        or (rtype == "alert_summary" and not alert_rows)
        or (rtype == "field_monitoring" and not readings and not weather_rows and not alert_rows)
        or (rtype == "comprehensive_farmer" and not has_any_records)
        or (not has_any_records and not scoped_fields)
    ):
        pdf.ln(1)
        pdf.set_fill_color(254, 249, 195)
        pdf.set_draw_color(234, 179, 8)
        pdf.use_font("", 8)
        pdf.multi_cell(186, 5.5, pdf.safe_text(loc["empty_notice"]), border=1, fill=True)
        pdf.ln(2)

    cols = loc["cols"]

    # Section A: Field Monitoring Overview
    if rtype in ("field_monitoring", "comprehensive_farmer") and scoped_fields:
        pdf.section_heading(loc["fields_section"])
        latest_by_field: Dict[str, SensorReading] = {}
        for r in readings:
            if r.field_id not in latest_by_field:
                latest_by_field[r.field_id] = r

        fld_rows: List[List[str]] = []
        for f in scoped_fields[:MAX_PDF_TABLE_ROWS]:
            min_t, max_t = resolve_field_thresholds(f.crop_type, f.moisture_threshold_min, f.moisture_threshold_max)
            latest_r = latest_by_field.get(f.field_id)
            sen = sensors_by_field.get(f.field_id, [None])[0]
            eff_st, _ = classify_sensor_effective_status(
                sen.sensor_status if sen else None,
                latest_r.reading_timestamp if latest_r else None,
                now_utc,
            )
            st_lbl = (
                loc["status_offline"]
                if eff_st == "offline"
                else loc["status_stale"]
                if eff_st == "stale"
                else loc["status_online"]
            )
            moist_txt = (
                f"{round(float(latest_r.soil_moisture), 1)}% ({loc['simulated'] if latest_r.is_simulated else loc['actual_iot']})"
                if latest_r and latest_r.soil_moisture is not None
                else loc["unavailable"]
            )
            fld_rows.append([
                f.field_name,
                f.crop_type or loc["unavailable"],
                f"{min_t:.0f}%–{max_t:.0f}%",
                st_lbl,
                moist_txt,
                _fmt_dt(latest_r.reading_timestamp if latest_r else None, loc["unavailable"]),
            ])
        pdf.draw_table(
            [cols["field"], cols["crop"], cols["thresholds"], cols["sensor_status"], cols["latest_moisture"], cols["timestamp"]],
            [36, 24, 24, 26, 38, 38],
            fld_rows,
        )

    # Section B: Soil Moisture Analytics + Chart
    if rtype in ("soil_moisture_analytics", "field_monitoring", "comprehensive_farmer") and readings:
        pdf.section_heading(loc["moisture_section"])
        chart_buf = _build_moisture_chart_png(readings)
        if chart_buf is not None:
            if pdf.get_y() > 215:
                pdf.add_page()
            pdf.image(chart_buf, x=14, w=182)
            pdf.ln(3)

        r_rows: List[List[str]] = []
        for r in readings[:MAX_PDF_TABLE_ROWS]:
            f_name = fields_by_id[r.field_id].field_name if r.field_id in fields_by_id else r.field_id
            r_rows.append([
                _fmt_dt(r.reading_timestamp, loc["unavailable"]),
                f_name,
                f"{round(float(r.soil_moisture), 1)}%" if r.soil_moisture is not None else loc["unavailable"],
                f"{round(float(r.soil_temperature), 1)}°C" if r.soil_temperature is not None else loc["unavailable"],
                f"{round(float(r.soil_ph), 2)}" if r.soil_ph is not None else loc["unavailable"],
                loc["simulated"] if r.is_simulated else loc["actual_iot"],
            ])
        pdf.draw_table(
            [cols["timestamp"], cols["field"], cols["moisture"], cols["soil_temp"], cols["ph"], cols["source"]],
            [40, 46, 25, 25, 20, 30],
            r_rows,
        )

    # Section C: Water Usage Chart & Field Comparison
    if rtype in ("water_usage", "comprehensive_farmer") and irrigation_rows:
        pdf.section_heading(loc["water_section"])
        if len(metered_rows) < len(irrigation_rows):
            pdf.use_font("", 8)
            pdf.set_text_color(146, 64, 14)
            pdf.multi_cell(186, 5, pdf.safe_text(loc["water_unmetered_note"]))
            pdf.set_text_color(15, 23, 42)
            pdf.ln(1)

        water_buf = _build_water_chart_png(irrigation_rows)
        if water_buf is not None:
            if pdf.get_y() > 215:
                pdf.add_page()
            pdf.image(water_buf, x=14, w=182)
            pdf.ln(3)

        by_field_water: Dict[str, Dict[str, Any]] = {}
        for r in irrigation_rows:
            entry = by_field_water.setdefault(
                r.field_id,
                {
                    "name": r.field_name or (fields_by_id[r.field_id].field_name if r.field_id in fields_by_id else r.field_id),
                    "crop": r.crop_name or loc["unavailable"],
                    "cycles": 0,
                    "dur": 0,
                    "metered_cnt": 0,
                    "liters": 0.0,
                },
            )
            entry["cycles"] += 1
            entry["dur"] += int(r.duration_minutes or 0)
            if r.water_volume_liters is not None:
                entry["metered_cnt"] += 1
                entry["liters"] += float(r.water_volume_liters)

        w_rows = [
            [
                v["name"],
                v["crop"],
                str(v["cycles"]),
                f"{v['dur']} mins",
                f"{round(v['liters'], 1):,.1f} L" if v["metered_cnt"] > 0 else loc["unmetered"],
            ]
            for v in by_field_water.values()
        ]
        pdf.draw_table(
            [cols["field"], cols["crop"], loc["kpis"]["irrigation_cycles"], cols["duration"], cols["water"]],
            [52, 34, 30, 30, 40],
            w_rows,
        )

    # Section D: Irrigation History Table
    if rtype in ("irrigation_history", "water_usage", "comprehensive_farmer") and irrigation_rows:
        pdf.section_heading(loc["irrigation_section"])
        i_rows: List[List[str]] = []
        for r in irrigation_rows[:MAX_PDF_TABLE_ROWS]:
            src_lbl = loc["actual_iot"] if r.mode == "physical_iot" else loc["simulated"]
            water_lbl = f"{round(float(r.water_volume_liters), 1):,.1f} L" if r.water_volume_liters is not None else loc["unmetered"]
            i_rows.append([
                _fmt_dt(r.started_at, loc["unavailable"]),
                r.field_name or r.field_id,
                r.crop_name or loc["unavailable"],
                f"{int(r.duration_minutes or 0)} min",
                water_lbl,
                r.status,
                src_lbl,
            ])
        pdf.draw_table(
            [cols["timestamp"], cols["field"], cols["crop"], cols["duration"], cols["water"], cols["status"], cols["source"]],
            [36, 36, 22, 20, 28, 22, 22],
            i_rows,
        )

    # Section E: Recorded Weather Data
    if rtype in ("field_monitoring", "comprehensive_farmer") and weather_rows:
        pdf.section_heading(loc["weather_section"])
        wt_rows: List[List[str]] = []
        for w in weather_rows[:30]:
            f_name = fields_by_id[w.field_id].field_name if w.field_id in fields_by_id else w.field_id
            rain_mm = f"{round(float(w.expected_precipitation_mm or 0.0), 1)} mm"
            wt_rows.append([
                _fmt_dt(w.forecast_timestamp, loc["unavailable"]),
                f_name,
                f"{w.weather_condition} / {round(float(w.temperature), 1)}°C",
                f"{round(float(w.rainfall_probability), 0):.0f}% / {rain_mm}",
                loc["actual_iot"] if w.is_live else loc["simulated"],
            ])
        pdf.draw_table(
            [cols["timestamp"], cols["field"], cols["weather"], cols["rain"], cols["source"]],
            [38, 42, 46, 36, 24],
            wt_rows,
        )

    # Section F: Alerts Summary & History
    if rtype in ("alert_summary", "field_monitoring", "comprehensive_farmer") and alert_rows:
        pdf.section_heading(loc["alerts_section"])
        sev_map = {
            "critical": loc["sev_critical"],
            "high": loc["sev_high"],
            "medium": loc["sev_medium"],
            "low": loc["sev_low"],
        }
        st_map = {
            "active": loc["alert_active"],
            "acknowledged": loc["alert_acknowledged"],
            "resolved": loc["alert_resolved"],
            "dismissed": loc["alert_dismissed"],
        }
        al_rows: List[List[str]] = []
        for a in alert_rows[:MAX_PDF_TABLE_ROWS]:
            src_txt = loc["src_ml"] if a.source == "ml" else loc["src_rule"]
            al_rows.append([
                _fmt_dt(a.detected_at, loc["unavailable"]),
                a.field_name or a.field_id,
                sev_map.get((a.severity or "").lower(), a.severity),
                st_map.get((a.status or "").lower(), a.status),
                src_txt,
                _truncate(a.title, 44),
            ])
        pdf.draw_table(
            [cols["timestamp"], cols["field"], cols["severity"], cols["status"], cols["source"], cols["title"]],
            [35, 32, 20, 24, 24, 51],
            al_rows,
        )

    # Section G: Sustainability & Water Conservation Analytics
    if rtype == "sustainability_analytics":
        sus_data = compute_sustainability_analytics(
            db=db,
            farmer=farmer,
            period="weekly",
            date_range="custom" if (s_utc or e_utc) else "all",
            field_id=field_id if field_id and field_id != "all" else None,
            start_date=s_utc,
            end_date=e_utc,
        )
        pdf.section_heading(loc["sustainability_section"])

        def _fmt_liters(val: Optional[float]) -> str:
            return f"{round(float(val), 1):,.1f} L" if val is not None else loc["unavailable"]

        comp_pct = sus_data.get("water_completeness_pct")
        comp_txt = f"{round(float(comp_pct), 1)}%" if comp_pct is not None else loc["unavailable"]
        pdf.draw_kv_grid([
            (loc["sus_actual_recorded"], _fmt_liters(sus_data.get("actual_recorded_water_liters"))),
            (loc["sus_estimated_req"], _fmt_liters(sus_data.get("estimated_requirement_liters"))),
            (loc["sus_ml_predicted"], _fmt_liters(sus_data.get("ml_predicted_volume_liters"))),
            (loc["sus_potential_opp"], _fmt_liters(sus_data.get("potential_savings_opportunity_liters"))),
            (loc["sus_completeness"], f"{comp_txt} ({sus_data.get('metered_cycles_count', 0)}/{sus_data.get('total_irrigation_cycles', 0)})"),
            (loc["fields_count"], f"{sus_data.get('fresh_telemetry_fields_count', 0)} / {sus_data.get('total_fields_count', 0)}"),
        ])

        pdf.set_fill_color(240, 253, 250)
        pdf.set_draw_color(13, 148, 136)
        pdf.use_font("", 8)
        pdf.set_text_color(15, 23, 42)
        pdf.multi_cell(186, 5.0, pdf.safe_text(loc["sus_unverified_disclaimer"]), border=1, fill=True)
        pdf.ln(2)

        sus_chart = _build_sustainability_chart_png(sus_data.get("field_comparisons", []))
        if sus_chart is not None:
            if pdf.get_y() > 215:
                pdf.add_page()
            pdf.image(sus_chart, w=182)
            pdf.ln(3)

        field_comps = sus_data.get("field_comparisons", [])
        if field_comps:
            fc_rows: List[List[str]] = []
            for fc in field_comps[:MAX_PDF_TABLE_ROWS]:
                fc_rows.append([
                    fc.get("field_name") or loc["unavailable"],
                    fc.get("crop_type") or loc["unavailable"],
                    _fmt_liters(fc.get("actual_recorded_water_liters")),
                    _fmt_liters(fc.get("estimated_requirement_liters")),
                    _fmt_liters(fc.get("ml_predicted_volume_liters")),
                    _fmt_liters(fc.get("potential_savings_opportunity_liters")),
                    str(fc.get("irrigation_frequency", 0)),
                ])
            pdf.draw_table(
                [cols["field"], cols["crop"], loc["sus_col_actual"], loc["sus_col_est"], loc["sus_col_ml"], loc["sus_col_opp"], loc["sus_col_freq"]],
                [36, 22, 28, 28, 28, 28, 16],
                fc_rows,
            )

        crop_rows_data = sus_data.get("crop_breakdown", [])
        if crop_rows_data:
            pdf.section_heading(loc["sustainability_crop_section"])
            c_rows: List[List[str]] = []
            for cs in crop_rows_data[:MAX_PDF_TABLE_ROWS]:
                c_rows.append([
                    cs.get("crop_type") or loc["unavailable"],
                    str(cs.get("fields_count", 0)),
                    _fmt_liters(cs.get("actual_water_liters")),
                    _fmt_liters(cs.get("estimated_requirement_liters")),
                    _fmt_liters(cs.get("seasonal_requirement_liters")),
                    str(cs.get("irrigation_frequency", 0)),
                ])
            pdf.draw_table(
                [cols["crop"], loc["fields_count"], loc["sus_col_actual"], loc["sus_col_est"], loc["sus_col_seasonal"], loc["sus_col_freq"]],
                [34, 24, 34, 34, 38, 22],
                c_rows,
            )

        recs = sus_data.get("recommendations", [])
        if recs:
            pdf.section_heading(loc["sustainability_recommendations"])
            r_rows: List[List[str]] = []
            for rec in recs[:25]:
                title_t = rec.get("title_i18n", {}).get(lang_code) or rec.get("title_i18n", {}).get("en") or rec.get("key", "")
                desc_t = rec.get("description_i18n", {}).get(lang_code) or rec.get("description_i18n", {}).get("en") or ""
                r_rows.append([
                    rec.get("field_name") or loc["all_fields"],
                    title_t,
                    desc_t,
                ])
            pdf.draw_table(
                [cols["field"], cols["title"], cols["action"]],
                [34, 52, 100],
                r_rows,
            )

        lims = sus_data.get("limitations", [])
        if lims:
            pdf.section_heading(loc["sustainability_limitations"])
            pdf.use_font("", 8)
            pdf.set_text_color(71, 85, 105)
            for lim in lims[:8]:
                lim_txt = lim.get(lang_code) or lim.get("en") or ""
                if lim_txt:
                    pdf.multi_cell(186, 4.8, pdf.safe_text(f"- {lim_txt}"))
            pdf.ln(2)

    raw_bytes = bytes(pdf.output())
    safe_scope = _SAFE_FILENAME_RE.sub("_", selected_field.field_name if selected_field else "all_fields").strip("_") or "farm"
    filename = f"KrishiJal_{rtype}_{safe_scope}_{now_utc.strftime('%Y%m%d_%H%M')}.pdf"
    return raw_bytes, filename
