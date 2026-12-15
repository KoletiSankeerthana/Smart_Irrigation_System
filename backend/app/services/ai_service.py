import json
import logging
import re
from datetime import datetime, timezone, timedelta
from typing import Optional, Tuple, Dict, Any, List
import urllib.request
import urllib.error

from sqlalchemy.orm import Session
from sqlalchemy import func

from app.config import settings
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.sensor import SensorReading, Sensor
from app.models.weather import WeatherData
from app.models.irrigation import IrrigationHistory
from app.models.chat import ChatMessage, generate_message_id
from app.schemas.ai import AgronomicContextGrounding, MLPredictionSummary
from app.services.agronomy_knowledge import (
    detect_mentioned_crop,
    detect_mentioned_crops,
    normalize_crop_name,
    clean_field_name_for_matching,
    find_matching_crop_profile,
    get_stage_thresholds,
    CROP_ALIASES,
)

from app.services.agronomic_multilingual import (
    detect_message_language,
    clean_markdown_for_speech,
    format_multilingual_list_fields,
    format_multilingual_irrigation_recommendation,
    format_multilingual_field_comparison,
    format_multilingual_weather_query,
    format_multilingual_schedule,
    format_multilingual_alerts_explanation,
    format_multilingual_irrigation_history,
    translate_crop_name,
)

logger = logging.getLogger("krishijal.ai")


# ============================================================================
# Intent Classification (Requirement 3 & Multilingual Support)
# ============================================================================

def classify_question_intent(message: str) -> str:
    """Classify the user's agricultural question into an actionable intent category.
    Supports English, Kannada, Hindi, and Telugu agricultural phrasing.
    """
    lower = message.lower().strip()

    # 0. Alerts / Drought / Overwatering warning explanation
    if any(q in lower for q in [
        "drought alert", "why did i receive", "overwatering alert", "active alerts", "what alerts",
        "show alerts", "my alerts", "warning alert", "critical alert",
        # Kannada
        "ಎಚ್ಚರಿಕೆ", "ಬರ ಎಚ್ಚರಿಕೆ", "ಅಲರ್ಟ್", "ಏಕೆ ಎಚ್ಚರಿಕೆ",
        # Hindi
        "सूखा अलर्ट", "अलर्ट क्यों", "सक्रिय अलर्ट", "चेतावनी",
        # Telugu
        "అలర్ట్", "హెచ్చరిక", "కరువు హెచ్చరిక",
    ]):
        return "ALERTS_QUERY"

    # 0b. Irrigation History logs
    if any(q in lower for q in [
        "irrigation history", "past irrigation", "valve history", "last irrigated", "recent irrigation",
        # Kannada
        "ನೀರಾವರಿ ಇತಿಹಾಸ", "ಹಿಂದಿನ ನೀರಾವರಿ",
        # Hindi
        "सिंचाई इतिहास", "पिछली सिंचाई",
        # Telugu
        "నీటిపారుదల చరిత్ర",
    ]):
        return "IRRIGATION_HISTORY"

    # 1. Listing fields / Show registered farm fields
    if any(q in lower for q in [
        "list out all the fields", "list all the fields", "list all fields", "list my fields",
        "list fields", "show my fields", "show all fields", "what are my fields", "what fields",
        "how many fields", "fields in my dashboard", "all the fields", "all my fields",
        "display my fields", "display fields", "registered fields", "view my fields",
        "my registered fields", "what fields do i have", "my fields",
        # Kannada
        "ನನ್ನ ಜಮೀನು", "ಜಮೀನುಗಳ ಪಟ್ಟಿ", "ಎಲ್ಲಾ ಜಮೀನು", "ಎಷ್ಟು ಜಮೀನು",
        # Telugu
        "పొలాలు", "పొలాల", "జాబితా", "చూపించు", "నా పొలాలు", "ఎన్ని పొలాలు", "పొలాల వివరాలు",
        # Hindi
        "खेतों की सूची", "सभी खेत", "खेत दिखाओ", "खेतों की लिस्ट", "कितने खेत", "खेत की जानकारी", "मेरे सभी खेत", "खेतों के बारे में"
    ]) and not any(q in lower for q in [
        "need irrigation", "irrigate", "water today", "ನೀರು", "ನೀರಾವರಿ", "నీరు", "నీళ్లు", "నీటిపారుదల", "సిరి", "सिंचाई", "पानी देना", "पानी चाहिए", "पानी की"
    ]):
        return "LIST_FIELDS"

    # 2. Crops grown by the farmer
    if any(q in lower for q in [
        "what crops am i growing", "what crops do i have", "what are my crops",
        "my crops", "list my crops", "crops in my farm", "which crops do i have",
        "crops registered", "what crops are in my fields", "crops grown",
        # Telugu
        "పండిస్తున్న పంటలు", "నా పంటలు", "ఏ పంటలు ఉన్నాయి", "పంటల వివరాలు", "పంటల జాబితా",
        # Hindi
        "मेरी फसलें", "कौन सी फसलें", "फसलों की सूची", "फसलों का विवरण", "फसलें कौन सी हैं"
    ]):
        return "MY_CROPS"

    # 3. Overall farm status / health overview
    if any(q in lower for q in [
        "status of my farm", "how are my fields", "farm overview", "farm status",
        "overall status", "how is my farm doing", "farm summary", "dashboard summary",
        "farm health", "overall farm",
        # Telugu
        "పొలం పరిస్థితి", "పొలం ఆరోగ్యం", "మొత్తం పొలం సమాచారం", "డ్యాష్‌బోర్డ్ సారాంశం",
        # Hindi
        "खेत की स्थिति", "खेत का हाल", "फार्म का स्टेटस", "पूरे खेत की रिपोर्ट", "फार्म समरी"
    ]):
        return "FARM_OVERVIEW"

    # 4. Multi-field comparison & prioritizing
    if any(q in lower for q in [
        "which of my fields", "needs water the most", "needs the most attention",
        "lowest soil moisture", "which field needs water", "compare my fields",
        "which field needs irrigation", "compare my", "compare rice and wheat",
        "compare", "versus", "vs", "which field needs", "attention first", "needs attention first",
        # Kannada
        "ಯಾವ ಜಮೀನಿಗೆ ಮೊದಲು", "ಮೊದಲು ಗಮನ", "ಹೆಚ್ಚು ನೀರು ಬೇಕು", "ಜಮೀನುಗಳನ್ನು ಹೋಲಿಸಿ",
        # Telugu
        "ఏ పొలానికి నీరు ఎక్కువ", "ఎక్కువ నీరు అవసరం", "శ్రద్ధ పెట్టాలి", "పొలాలను పోల్చండి", "పోల్చండి",
        # Hindi
        "किस खेत को सबसे ज्यादा पानी", "सबसे ज्यादा पानी की जरूरत", "खेतों की तुलना करो", "तुलना करो", "किस खेत को पानी चाहिए", "पहले ध्यान"
    ]):
        return "FIELD_COMPARISON"

    # 5. Weather impact on irrigation
    if any(q in lower for q in [
        "rainfall affect", "rain affect", "weather affect",
        "upcoming rain", "rain forecast", "how will rainfall", "upcoming rainfall",
        # Kannada
        "ಮಳೆ ಪರಿಣಾಮ", "ಮುಂಬರುವ ಮಳೆ", "ಮಳೆ ನೀರಾವರಿ",
        # Telugu
        "వర్ష ప్రభావం", "వర్షం పడితే నీరు", "వాతావరణ ప్రభావం",
        # Hindi
        "बारिश का असर", "मौसम का असर", "बारिश का प्रभाव", "आने वाली बारिश"
    ]):
        return "WEATHER_IMPACT"

    # 6. General Weather query
    if any(q in lower for q in [
        "what is the weather", "current weather", "weather today", "weather forecast",
        "is it going to rain", "temperature today", "rain today", "humidity today",
        "weather report", "forecast today", "how is the weather", "will it rain",
        # Kannada
        "ಹವಾಮಾನ ಹೇಗಿದೆ", "ಇಂದು ಮಳೆ", "ತಾಪಮಾನ ಎಷ್ಟು", "ಹವಾಮಾನ ವರದಿ",
        # Telugu
        "వాతావరణం ఎలా ఉంది", "వర్షం పడుతుందా", "రేపు వర్షం", "ఉష్ణోగ్రత ఎంత", "వాతావరణ నివేదిక", "వర్షం సూచన",
        # Hindi
        "मौसम कैसा है", "क्या बारिश होगी", "कल बारिश होगी क्या", "तापमान कितना है", "मौसम रिपोर्ट", "बारिश होगी"
    ]):
        return "WEATHER_QUERY"

    # 7. Irrigation Schedule
    if any(q in lower for q in [
        "irrigation schedule", "watering schedule", "schedule today", "when should i irrigate",
        "next irrigation", "today's schedule", "irrigation plan", "scheduled irrigation",
        "when to irrigate", "when to water", "explain my irrigation schedule",
        # Kannada
        "ನೀರಾವರಿ ವೇಳಾಪಟ್ಟಿ", "ಯಾವಾಗ ನೀರು", "ಇಂದಿನ ವೇಳಾಪಟ್ಟಿ",
        # Telugu
        "నీటిపారుదల షెడ్యూల్", "ఎప్పుడు నీరు పెట్టాలి", "తదుపరి నీటిపారుదల", "నీరు పెట్టే సమయం", "షెడ్యూల్ వివరించండి",
        # Hindi
        "सिंचाई का समय", "सिंचाई का शेड्यूल", "कब पानी देना है", "अगली सिंचाई कब है", "शेड्यूल बताओ"
    ]) and not any(q in lower for q in ["does my", "do i need to irrigate", "should i irrigate today"]):
        return "IRRIGATION_SCHEDULE"

    # 8. Water consumption
    if any(q in lower for q in [
        "how much water", "water consumption", "water usage", "water quantity today",
        "liters of water", "water consumed", "total water used", "water used today",
        "water does my crop need",
        # Kannada
        "ಎಷ್ಟು ನೀರು", "ನೀರಿನ ಬಳಕೆ", "ಎಷ್ಟು ಲೀಟರ್ ನೀರು",
        # Telugu
        "ఎంత నీరు వాడాము", "నీటి వినియోగం", "ఎన్ని లీటర్ల నీరు",
        # Hindi
        "कितना पानी इस्तेमाल हुआ", "पानी की खपत", "कितने लीटर पानी", "कितना पानी चाहिए"
    ]):
        return "WATER_CONSUMPTION"

    # 9. Historical readings (last 7 days)
    if any(q in lower for q in [
        "last seven days", "7 days", "last 7 days", "past week",
        "soil moisture changed", "history of readings", "last seven", "historical readings",
        # Telugu
        "గత వారం", "గత 7 రోజులు", "7 రోజుల చరిత్ర",
        # Hindi
        "पिछले 7 दिन", "पिछले सात दिन", "7 दिनों का इतिहास"
    ]):
        return "HISTORICAL_ANALYSIS"

    # 10. Sensor troubleshooting
    if any(q in lower for q in [
        "sensor is disconnected", "sensor offline", "disconnected sensor",
        "sensor not working", "probe disconnected", "sensor disconnected", "sensor problem", "faulty sensor",
        # Telugu
        "సెన్సార్ పని చేయడం లేదు", "సెన్సార్ డిస్‌కనెక్ట్", "సెన్సార్ సమస్య",
        # Hindi
        "सेंसर काम नहीं कर रहा", "सेंसर डिस्कनेक्ट", "सेंसर की समस्या"
    ]):
        return "SENSOR_TROUBLESHOOTING"

    # 11. Water conservation
    if any(q in lower for q in [
        "reduce water wastage", "water wastage", "save water",
        "water conservation", "conserve water", "how can i reduce water",
        # Telugu
        "నీటిని ఎలా ఆదా చేయాలి", "నీరు ఆదా", "నీటి వృధా అరికట్టడం",
        # Hindi
        "पानी की बचत कैसे करें", "पानी बचाना", "पानी की बर्बादी रोकना"
    ]):
        return "WATER_CONSERVATION"

    # 12. Flowering stage / crop physiology
    if any(q in lower for q in [
        "during flowering", "flowering stage", "manage wheat during",
        "manage crop during", "importance of soil moisture during flowering",
        # Telugu
        "పూత దశలో తేమ", "పూత దశ",
        # Hindi
        "फूल आने के समय", "फूल आने की अवस्था"
    ]):
        return "FLOWERING_STAGE_OR_CROP_MGMT"

    # 13. Specific Field details
    if any(q in lower for q in [
        "tell me about my", "details of", "information about my", "status of my rice",
        "status of my wheat", "status of my cotton", "status of my maize", "status of my sugarcane",
        "area of my", "soil type of"
    ]) and not any(q in lower for q in ["need irrigation", "should i irrigate", "water today", "need water"]):
        return "FIELD_DETAILS"

    # 14. Soil moisture explanation
    if any(q in lower for q in [
        "explain my soil moisture", "explain soil moisture",
        "soil moisture reading", "live soil moisture", "exact live soil moisture",
        "soil moisture readings", "what does moisture mean", "soil moisture in my",
        "moisture readings", "current moisture level", "what is my soil moisture level",
        "soil moisture too low", "moisture too low",
        # Kannada
        "ಮಣ್ಣಿನ ತೇವಾಂಶ ಎಷ್ಟು", "ತೇವಾಂಶ ಕಡಿಮೆ", "ತೇವಾಂಶ ಮಟ್ಟ",
        # Telugu
        "నేల తేమ ఎంత", "తేమ శాతం", "తేమ స్థాయి", "నేలలో తేమ",
        # Hindi
        "मिट्टी में नमी कितनी है", "नमी का स्तर", "मिट्टी की नमी", "नमी कितनी है", "नमी बहुत कम"
    ]):
        return "SOIL_MOISTURE_EXPLANATION"

    # 15. Irrigation recommendation
    if any(q in lower for q in [
        "need irrigation today", "need irrigation", "should i irrigate",
        "water today", "irrigate my", "irrigate today", "schedule irrigation",
        "need water today", "require irrigation", "should i water", "do i need to irrigate",
        # Kannada
        "ನೀರು ಹರಿಸಬೇಕೇ", "ನೀರಾವರಿ ಅಗತ್ಯವಿದೆಯೇ", "ನೀರು ಬೇಕೇ", "ಇಂದು ನೀರು",
        # Telugu
        "నీరు పెట్టాలా", "నీరు అవసరమా", "నీరు వేయాలా", "నీటిపారుదల అవసరమా", "నీరు కావాలా", "నీళ్లు పెట్టాలా", "నీరు ఇవ్వాలా", "నీరు పోయాలా", "నీటిపారుదల", "నీళ్లు కావాలా", "నీటి అవసరం",
        # Hindi
        "क्या पानी देना चाहिए", "क्या सिंचाई की जरूरत है", "सिंचाई की आवश्यकता", "सिंचाई की जरूरत", "सिंचाई की ज़रूरत", "पानी की आवश्यकता", "सिंचाई चाहिए", "पानी लगाना है", "पानी डालना चाहिए क्या", "सिंचाई करनी चाहिए", "पानी चाहिए क्या", "पानी देना है", "पानी देना", "पानी चाहिए"
    ]):
        return "IRRIGATION_RECOMMENDATION"

    # 16. General agronomy / farming question (fertilizer, pests, soil, crops, etc.)
    return "GENERAL_AGRONOMY"


# ============================================================================
# Intelligent Crop & Field Resolution (Requirements 1, 2, 3, 4)
# ============================================================================

def resolve_target_field(
    farmer: Farmer,
    user_message: str,
    requested_field_id: Optional[str],
    db: Session,
) -> Tuple[Optional[Field], Optional[str], List[Field]]:
    """Resolves the exact field or fields requested by the farmer.
    
    Strictly isolated to the authenticated farmer's registered fields:
    1. Retrieve ONLY authenticated farmer's registered fields from PostgreSQL.
    2. Normalize question.
    3. Multi-field comparison detection.
    4. Explicit / partial field name matching.
    5. Crop and variety extraction via controlled alias dictionary.
    6. Structured database columns (crop_type, crop_variety) matching.
    7. Multi-field tie-breaking and ranking.
    8. Disambiguation and clear unregistered-crop messages.

    Returns:
        (target_field, error_or_clarification_note, comparison_fields)
    """
    # STRICT FARMER ISOLATION: Query ONLY this farmer's registered fields
    farmer_fields = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).all()
    if not farmer_fields:
        return (
            None,
            "You do not currently have any fields registered under your farmer account. Please register your fields in the Farm Registration tab.",
            [],
        )

    # Sanitize requested_field_id: only accept if it actually belongs to this authenticated farmer
    valid_requested_field_id = (
        requested_field_id.strip()
        if requested_field_id and any(f.field_id == requested_field_id.strip() for f in farmer_fields)
        else None
    )

    norm_msg = re.sub(r"[^a-zA-Z0-9\s/]", " ", user_message.lower()).strip()
    words = set(norm_msg.split())

    # Step 3: Check for multi-field whole-farm comparison or listing questions
    is_whole_farm_comparison = any(p in norm_msg for p in [
        "which of my fields", "needs water the most", "needs the most attention",
        "lowest soil moisture", "which field needs water", "compare my fields",
        "which field needs irrigation", "all my fields", "all fields", "which field",
        "list out all the fields", "list all the fields", "list all fields", "list my fields",
        "list fields", "show my fields", "show all fields", "what are my fields", "what fields",
        "how many fields", "fields in my dashboard", "display my fields", "my crops",
        "farm status", "farm overview", "my fields", "all the fields"
    ])
    if is_whole_farm_comparison:
        return None, None, farmer_fields

    # Step 4 & 5: Identify mentioned crops & multi-crop comparisons
    mentioned_crops = detect_mentioned_crops(user_message)

    if len(mentioned_crops) >= 2 and any(p in norm_msg for p in ["compare", "versus", "vs", "difference", "and"]):
        comp_fields = []
        for c in mentioned_crops:
            for f in farmer_fields:
                f_crop = normalize_crop_name(f.crop_type) or normalize_crop_name(f.crop_variety) or normalize_crop_name(f.field_name)
                if f_crop == c and f not in comp_fields:
                    comp_fields.append(f)
                    break
        if len(comp_fields) >= 2:
            return comp_fields[0], None, comp_fields

    # Scoring candidate fields
    scores: Dict[str, int] = {f.field_id: 0 for f in farmer_fields}
    name_matched: Dict[str, bool] = {f.field_id: False for f in farmer_fields}

    for f in farmer_fields:
        fid = f.field_id.lower()
        full_name = (f.field_name or "").lower()
        cleaned_base = clean_field_name_for_matching(f.field_name or "")

        # Exact or partial field name match
        if full_name and (re.search(r"\b" + re.escape(full_name) + r"\b", norm_msg) or fid in norm_msg):
            scores[f.field_id] += 120
            name_matched[f.field_id] = True
        elif len(cleaned_base) >= 4 and re.search(r"\b" + re.escape(cleaned_base) + r"\b", norm_msg):
            scores[f.field_id] += 100
            name_matched[f.field_id] = True
        else:
            tokens = [t for t in cleaned_base.split() if t not in ["field", "plot", "sector", "zone", "farm", "the", "my"]]
            for tok in tokens:
                if len(tok) >= 3 and tok in words:
                    scores[f.field_id] += 50
                    name_matched[f.field_id] = True

        # Structured crop match (crop_type and crop_variety are primary sources of truth)
        f_crop_type = normalize_crop_name(f.crop_type)
        f_crop_var = normalize_crop_name(f.crop_variety)
        f_name_crop = normalize_crop_name(f.field_name)

        effective_crop = f_crop_type or f_crop_var or f_name_crop

        for mc in mentioned_crops:
            if effective_crop == mc:
                scores[f.field_id] += 60
            if f.crop_variety and len(f.crop_variety) >= 3:
                var_clean = f.crop_variety.lower().strip()
                if var_clean in norm_msg:
                    scores[f.field_id] += 40

        # UI selected field fallback score (low weight)
        if valid_requested_field_id and f.field_id == valid_requested_field_id and not mentioned_crops and not any(name_matched.values()):
            scores[f.field_id] += 25

    # If user explicitly asked about a crop, filter candidates for that crop
    if mentioned_crops:
        target_crop = mentioned_crops[0]
        crop_matching_fields = [
            f for f in farmer_fields
            if (normalize_crop_name(f.crop_type) == target_crop
                or normalize_crop_name(f.crop_variety) == target_crop
                or normalize_crop_name(f.field_name) == target_crop)
        ]

        if not crop_matching_fields:
            # Crop not registered under this farmer!
            reg_list = "\n".join([f"- **{f.field_name}** ({f.crop_type})" for f in farmer_fields])
            return None, (
                f"You asked about **{target_crop.title()}**, but you do not currently have a registered {target_crop.title()} field in KrishiJal.\n\n"
                f"Your registered fields are:\n"
                f"{reg_list}\n\n"
                f"Please ask about one of your registered fields or add a new field under Farm Registration."
            ), []

        # If multiple fields match the crop:
        if len(crop_matching_fields) > 1:
            name_matches = [f for f in crop_matching_fields if name_matched[f.field_id]]
            if len(name_matches) == 1:
                return name_matches[0], None, []
            elif len(name_matches) > 1:
                sorted_nm = sorted(name_matches, key=lambda f: scores[f.field_id], reverse=True)
                if scores[sorted_nm[0].field_id] > scores[sorted_nm[1].field_id]:
                    return sorted_nm[0], None, []
                flist = ", ".join([f"**{f.field_name}**" for f in sorted_nm])
                return None, f"You have multiple {target_crop.title()} fields registered: {flist}. Which specific field would you like an irrigation recommendation for?", []
            else:
                if valid_requested_field_id:
                    matched_req = next((f for f in crop_matching_fields if f.field_id == valid_requested_field_id), None)
                    if matched_req:
                        return matched_req, None, []
                crop_matching_fields.sort(key=lambda f: f.created_at or datetime.min, reverse=True)
                return crop_matching_fields[0], None, []

        # Exactly 1 field matched the crop
        return crop_matching_fields[0], None, []

    # If no crop was explicitly mentioned, check highest scoring field by name
    sorted_fields = sorted(farmer_fields, key=lambda f: scores[f.field_id], reverse=True)
    if scores[sorted_fields[0].field_id] > 0:
        return sorted_fields[0], None, []

    # If general inquiry or multi-field intent, do NOT arbitrarily default to Field 1!
    q_intent = classify_question_intent(user_message)
    if q_intent in (
        "LIST_FIELDS", "MY_CROPS", "FARM_OVERVIEW", "WEATHER_QUERY",
        "IRRIGATION_SCHEDULE", "WATER_CONSUMPTION", "GENERAL_AGRONOMY",
        "WATER_CONSERVATION", "SENSOR_TROUBLESHOOTING", "WEATHER_IMPACT"
    ):
        return None, None, farmer_fields

    # Fallback to UI requested field or first field ONLY for field-specific recommendations
    if valid_requested_field_id:
        req = next((f for f in farmer_fields if f.field_id == valid_requested_field_id), None)
        if req:
            return req, None, []

    return farmer_fields[0], None, []


# ============================================================================
# Telemetry & Context Retrieval (Requirement 5)
# ============================================================================

def retrieve_telemetry_and_history(db: Session, field: Field) -> Dict[str, Any]:
    """Queries actual PostgreSQL database tables for latest sensor readings, historical readings, and weather."""
    # 1. Latest Sensor Reading
    latest_reading = (
        db.query(SensorReading)
        .filter(SensorReading.field_id == field.field_id)
        .order_by(SensorReading.reading_timestamp.desc())
        .first()
    )

    # 2. Historical Sensor Readings (Last 7 Days)
    now = datetime.now(timezone.utc)

    recent_readings = (
        db.query(SensorReading)
        .filter(SensorReading.field_id == field.field_id)
        .order_by(SensorReading.reading_timestamp.desc())
        .limit(50)
        .all()
    )

    readings_7d = [
        r for r in recent_readings
        if r.reading_timestamp and (
            r.reading_timestamp.replace(tzinfo=timezone.utc)
            if r.reading_timestamp.tzinfo is None
            else r.reading_timestamp
        ) >= (now - timedelta(days=7))
    ]
    if not readings_7d and recent_readings:
        readings_7d = recent_readings[:14]

    history_stats = {
        "count": len(readings_7d),
        "avg_moisture": round(sum(r.soil_moisture for r in readings_7d) / len(readings_7d), 1) if readings_7d else None,
        "min_moisture": min(r.soil_moisture for r in readings_7d) if readings_7d else None,
        "max_moisture": max(r.soil_moisture for r in readings_7d) if readings_7d else None,
        "trend_summary": "Stable" if readings_7d and abs(readings_7d[0].soil_moisture - readings_7d[-1].soil_moisture) < 4 else "Declining" if readings_7d and readings_7d[0].soil_moisture < readings_7d[-1].soil_moisture else "Fluctuating"
    }

    # 3. Latest Weather Forecast (strictly scoped to this field's records; never invent missing feed)
    latest_weather = (
        db.query(WeatherData)
        .filter(WeatherData.field_id == field.field_id)
        .order_by(WeatherData.is_live.desc(), WeatherData.created_at.desc(), WeatherData.forecast_timestamp.desc())
        .first()
    )

    # 4. Connected Sensor
    sensor = db.query(Sensor).filter(Sensor.field_id == field.field_id).first()

    # 5. Recent Irrigation History
    recent_irrigations = (
        db.query(IrrigationHistory)
        .filter(IrrigationHistory.field_id == field.field_id)
        .order_by(IrrigationHistory.started_at.desc())
        .limit(5)
        .all()
    )

    # Check Staleness of Sensor Data
    staleness_note = "No sensor reading recorded yet"
    is_stale = latest_reading is None
    sensor_status = sensor.sensor_status if sensor and sensor.sensor_status else ("Offline" if not latest_reading else "Online")

    if latest_reading and latest_reading.reading_timestamp:
        reading_dt = latest_reading.reading_timestamp
        if reading_dt.tzinfo is None:
            reading_dt = reading_dt.replace(tzinfo=timezone.utc)
        diff = now - reading_dt
        freshness_hours = diff.total_seconds() / 3600.0
        if freshness_hours > 24:
            is_stale = True
            days = int(freshness_hours // 24)
            staleness_note = f"Stale Historical Reading ({days} day{'s' if days > 1 else ''} ago on {reading_dt.strftime('%d %b %Y, %H:%M UTC')})"
        else:
            is_stale = False
            staleness_note = f"Live Reading ({int(freshness_hours)}h ago at {reading_dt.strftime('%H:%M UTC')})"

    return {
        "field": field,
        "latest_reading": latest_reading,
        "sensor": sensor,
        "sensor_status": sensor_status,
        "recent_irrigations": recent_irrigations,
        "history_stats": history_stats,
        "recent_readings": readings_7d,
        "latest_weather": latest_weather,
        "staleness_note": staleness_note,
        "is_stale": is_stale,
    }


# ============================================================================
# Agronomic Knowledge Base (Fertilizers, Pests, Irrigation, Soil, Crops)
# ============================================================================

def get_agronomic_knowledge_answer(message: str, farmer: Farmer, db: Session) -> str:
    """Answers agricultural and agronomic questions using scientific best practices."""
    lower = message.lower()

    # Greetings & Identity
    if any(q in lower for q in ["hello", "hi", "hey", "namaste", "good morning", "good evening"]):
        return (
            f"Hello {farmer.farmer_name}! I am **KrishiJal AI Assistant**, connected to your farm's IoT telemetry and weather forecasts.\n\n"
            f"You can ask me about:\n"
            f"- 🌾 **Fields & Crops:** *'List out all the fields in my dashboard'* or *'What crops am I growing?'*\n"
            f"- 💧 **Irrigation Guidance:** *'Does my rice field need irrigation today?'* or *'Which field needs water the most?'*\n"
            f"- 📊 **Soil Moisture Telemetry:** *'Explain my soil moisture readings'* or *'Show my 7-day moisture history'*\n"
            f"- 🌤️ **Weather & Scheduling:** *'What is the weather today?'* or *'Today's irrigation schedule'*\n"
            f"- 🧪 **Agronomic Practices:** Crop nutrition, pest & weed control, soil types, and water conservation.\n\n"
            f"How can I assist your farm today?"
        )

    if any(q in lower for q in ["who are you", "what can you do", "what is krishijal", "help"]):
        return (
            "I am **KrishiJal AI**, an intelligent agricultural assistant designed for predictive water management and crop optimization.\n\n"
            "I monitor your **soil moisture IoT sensors**, analyze **crop growth stages**, integrate **local micro-weather forecasts**, and run **machine learning models** to predict exact irrigation requirements with zero water wastage.\n\n"
            "Try asking: *'List out all the fields in my dashboard'*, *'Which field needs water the most?'*, or *'What is today's irrigation schedule?'*."
        )

    # Irrigation Methods
    if "drip" in lower:
        return (
            "### 💧 Drip Irrigation System Guide\n\n"
            "**Drip Irrigation** is a localized micro-irrigation system that delivers water slowly and directly to plant root zones through a network of pipes, tubing, and emitters.\n\n"
            "- **Water Efficiency:** Achieves **90%–95% water application efficiency**, saving 40%–60% water compared to flood irrigation.\n"
            "- **Key Benefits:** Reduces weed growth between rows, prevents fungal foliar diseases by keeping leaves dry, and enables precise **fertigation**.\n"
            "- **Optimal Operating Pressure:** 1.0 to 1.5 kg/cm² (15–22 psi).\n"
            "- **Best Suited For:** Cotton, Sugarcane, Vegetables, Orchards, and Maize."
        )
    if "sprinkler" in lower:
        return (
            "### 🚿 Sprinkler Irrigation System Guide\n\n"
            "**Sprinkler Irrigation** applies pressurized water through overhead spray nozzles to simulate natural rainfall across the crop canopy.\n\n"
            "- **Water Efficiency:** Delivers **75%–85% water application efficiency**.\n"
            "- **Key Benefits:** Well suited for undulating terrain and light sandy soils with high infiltration.\n"
            "- **Best Suited For:** Wheat, Pulses, Oilseeds, and Groundnut."
        )
    if any(q in lower for q in ["awd", "alternate wetting", "wetting and drying"]):
        return (
            "### 🌾 Alternate Wetting and Drying (AWD) in Paddy Rice\n\n"
            "**AWD** is an internationally proven water-saving technology developed by IRRI for flooded rice cultivation:\n\n"
            "- **How It Works:** The paddy basin is allowed to dry until water drops to 15 cm below soil surface before re-flooding to 5 cm depth.\n"
            "- **Water Savings:** Saves **25%–35% water** without any yield loss.\n"
            "- **Environmental Benefit:** Reduces greenhouse methane ($CH_4$) emissions by up to 50% by promoting intermittent aerobic soil respiration.\n"
            "- **Critical Caution:** Maintain continuous standing water during **panicle initiation and flowering** (Days 45 to 65) to prevent spikelet sterility."
        )

    # Fertilizers & Plant Nutrition
    if any(q in lower for q in ["fertilizer", "urea", "dap", "npk", "potash", "nitrogen", "phosphorus", "potassium"]):
        return (
            "### 🧪 Agricultural Fertilizer & Nutrient Management Guide\n\n"
            "Balanced crop nutrition requires supplying primary, secondary, and micronutrients tailored to soil test reports:\n\n"
            "1. **Nitrogen (N - Urea 46%):** Promotes rapid vegetative growth, tillering, and canopy development. Split application is essential (1/3 basal, 1/3 active tillering, 1/3 panicle initiation).\n"
            "2. **Phosphorus (P - DAP 18:46:0 or SSP 16%):** Essential for root establishment and early grain formation. Apply 100% as a **basal dose** during sowing.\n"
            "3. **Potassium (K - MOP 60%):** Enhances disease resistance, stem strength against lodging, drought resilience, and grain weight.\n"
            "4. **Micronutrients (Zinc & Boron):** Apply Zinc Sulphate ($ZnSO_4$ 21% @ 25 kg/ha) at planting to prevent Khaira disease in rice and stunted chlorosis in wheat."
        )

    # Pest & Disease Management
    if any(q in lower for q in ["pest", "disease", "insect", "fungus", "blight", "stem borer", "bollworm", "rust", "neem"]):
        return (
            "### 🐛 Integrated Pest & Disease Management (IPM)\n\n"
            "Protect your crops using sustainable, cost-effective agronomic practices:\n\n"
            "1. **Neem-Based Bio-Pesticide:** Spray **Neem Seed Kernel Extract (NSKE 5%)** or Azadirachtin (1500 ppm @ 3 ml/L) during early vegetative stages as a deterrent against sucking pests (whiteflies, jassids).\n"
            "2. **Pheromone Traps:** Install 5 traps per acre for early monitoring of Yellow Stem Borer in rice and Pink Bollworm in cotton.\n"
            "3. **Biological Control:** Apply *Trichoderma viride* or *Pseudomonas fluorescens* (@ 5 g/kg seed) for root rot and sheath blight suppression.\n"
            "4. **Chemical Threshold (ETL):** Apply chemical pesticides only when pest population crosses Economic Threshold Levels to protect beneficial natural predators."
        )

    # Soil Health & Physics
    if "field capacity" in lower:
        return (
            "**Field Capacity** is the amount of moisture retained in the soil pore spaces after excess gravitational water has completely drained away, usually 24 to 48 hours after thorough irrigation or rain. It represents the ideal balance between soil water and soil aeration for roots."
        )
    if "wilting point" in lower:
        return (
            "**Permanent Wilting Point** is the lower moisture limit where soil holds water so tightly (-15 bar suction) that plant roots can no longer extract it, causing irreversible wilting and permanent plant death."
        )
    if any(q in lower for q in ["soil", "clay", "sandy", "black cotton", "soil ph", "saline", "soil test"]):
        return (
            "### 🌍 Soil Health & Agronomic Management\n\n"
            "Soil characteristics govern water infiltration rate, nutrient retention, and irrigation frequency:\n\n"
            "- **Clay Soil:** High water retention capacity (40%–55%), but slow infiltration. Needs longer irrigation intervals to prevent root hypoxia.\n"
            "- **Black Cotton Soil (Vertisol):** High swelling and shrinking characteristics. Forms deep cracks upon drying. Apply light, frequent irrigations to maintain root moisture.\n"
            "- **Sandy Loam Soil:** Rapid infiltration and low water-holding capacity. Requires frequent, low-volume drip irrigation.\n"
            "- **Soil pH Management:** Optimum pH for field crops is **6.5 to 7.5**. For sodic/alkali soils (pH > 8.5), apply agricultural gypsum ($CaSO_4$). For acidic soils (pH < 6.0), apply agricultural lime ($CaCO_3$)."
        )

    # Specific Crops
    if any(q in lower for q in ["rice", "paddy"]):
        return (
            "### 🌾 Rice (Paddy) Agronomic Best Practices\n\n"
            "- **Optimal Soil Moisture:** 60%–80% during vegetative stage; keep submerged during panicle initiation & flowering.\n"
            "- **Critical Irrigation Stages:** Crown root initiation (CRI), Panicle initiation, and Flowering (Anthesis).\n"
            "- **Weed Control:** Apply Pre-emergence herbicide (Pretilachlor 50% EC @ 1.0 kg a.i./ha) within 3 days of transplanting.\n"
            "- **Water Management:** Implement Alternate Wetting and Drying (AWD) after tillering to conserve 30% irrigation water."
        )
    if "wheat" in lower:
        return (
            "### 🌾 Wheat Agronomic Best Practices\n\n"
            "- **Critical Irrigation Stages:** 1. Crown Root Initiation (CRI at 21 days), 2. Tillering (40-45 days), 3. Jointing (60-65 days), 4. Flowering (80-85 days), 5. Milking (100-105 days).\n"
            "- **Most Critical Watering:** The **CRI stage** (20–25 days after sowing) is the single most vital irrigation—delaying CRI irrigation by just 10 days can reduce yield by up to 20%.\n"
            "- **Moisture Threshold:** Keep soil moisture above 40% available water capacity."
        )
    if "cotton" in lower:
        return (
            "### 🌿 Cotton Agronomic Best Practices\n\n"
            "- **Critical Water Stages:** Square formation and Boll development (flowering to boll enlargement).\n"
            "- **Irrigation System:** Highly responsive to inline drip irrigation. Avoid excess water during early vegetative stage to prevent vegetative lankiness.\n"
            "- **Pest Monitoring:** Inspect squares regularly for Pink Bollworm flare-ups; install delta pheromone traps."
        )

    # Fallback general response grounded in the farmer's registered crops
    farmer_fields = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).all()
    crops_str = ", ".join(set([f.crop_type for f in farmer_fields])) if farmer_fields else "your crops"
    return (
        f"KrishiJal AI supports precision irrigation, soil moisture tracking, and agronomic management for **{crops_str}**.\n\n"
        f"You can ask me questions about:\n"
        f"- **Your Farm Data:** 'List out all the fields in my dashboard', 'Which field needs water the most?'\n"
        f"- **Sensors & Weather:** 'What is my current soil moisture?', 'What is the weather today?'\n"
        f"- **Crop Guidance:** Best practices for irrigation, fertilizers, pests, and growth stages.\n\n"
        f"Please let me know how I can help with your specific field or crop!"
    )


def get_field_thresholds(field: Field) -> Tuple[float, float]:
    """Helper to safely retrieve min and max moisture thresholds for any Field model instance."""
    crop = getattr(field, "crop_type", "Crop") or "Crop"
    stage = getattr(field, "growth_stage", "Vegetative") or "Vegetative"
    t = get_stage_thresholds(crop, stage)
    min_thresh = getattr(field, "moisture_threshold_min", None)
    if min_thresh is None:
        min_thresh = t.get("min", 35.0)
    max_thresh = getattr(field, "moisture_threshold_max", None)
    if max_thresh is None:
        max_thresh = t.get("opt_max", 65.0)
    return float(min_thresh), float(max_thresh)


def get_field_irrigation_method(field: Field) -> str:
    """Helper to safely retrieve irrigation system method for any Field model instance."""
    method = getattr(field, "irrigation_type", None)
    if method:
        return str(method)
    crop = (getattr(field, "crop_type", "") or "").lower()
    if "rice" in crop or "paddy" in crop:
        return "Alternate Wetting & Drying / Furrow"
    elif "wheat" in crop or "maize" in crop:
        return "Micro-Sprinkler"
    elif "cotton" in crop or "sugarcane" in crop or "tomato" in crop:
        return "Inline Drip Irrigation"
    return "Micro-Sprinkler"


# ============================================================================
# Response Generator (Expert Agronomic Rule Engine)
# ============================================================================

def generate_expert_agronomic_response(
    intent: str,
    farmer: Farmer,
    field: Optional[Field],
    telemetry: Optional[Dict[str, Any]],
    user_message: str,
    db: Session,
    comparison_fields: Optional[List[Field]] = None,
    language: str = "en",
) -> str:
    """Generates scientifically accurate, structured, and truthful agricultural answers in English, Telugu, or Hindi."""

    # -------------------------------------------------------------------------
    # Intent: ALERTS_QUERY
    # -------------------------------------------------------------------------
    if intent == "ALERTS_QUERY":
        from app.routes.alert_routes import evaluate_farmer_alerts
        alert_res = evaluate_farmer_alerts(db=db, farmer_id=farmer.farmer_id, field_id=field.field_id if field else None)
        fields_cnt = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).count()
        return format_multilingual_alerts_explanation(alert_res.get("alerts", []), fields_cnt, language)

    # -------------------------------------------------------------------------
    # Intent: IRRIGATION_HISTORY
    # -------------------------------------------------------------------------
    if intent == "IRRIGATION_HISTORY":
        q = db.query(IrrigationHistory).filter(IrrigationHistory.farmer_id == farmer.farmer_id)
        if field:
            q = q.filter(IrrigationHistory.field_id == field.field_id)
        rows = q.order_by(IrrigationHistory.started_at.desc()).limit(6).all()
        events = [
            {
                "field_name": r.field_name or r.field_id,
                "crop_name": r.crop_name or "Crop",
                "status": r.status,
                "water_volume_liters": float(r.water_volume_liters or 0.0),
                "duration_minutes": int(r.duration_minutes or 0),
                "started_at": r.started_at.strftime("%d %b %Y %H:%M") if r.started_at else "Unknown",
            }
            for r in rows
        ]
        return format_multilingual_irrigation_history(events, language)

    # -------------------------------------------------------------------------
    # Intent: LIST_FIELDS
    # -------------------------------------------------------------------------
    if intent == "LIST_FIELDS":
        farmer_fields = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).all()
        if not farmer_fields:
            if language == "kn":
                return "ನಿಮ್ಮ ಖಾತೆಯಲ್ಲಿ ಪ್ರಸ್ತುತ ಯಾವುದೇ ನೋಂದಾಯಿತ ಜಮೀನುಗಳಿಲ್ಲ. **ಜಮೀನು ನೋಂದಣಿ** ಟ್ಯಾಬ್‌ನಲ್ಲಿ ನಿಮ್ಮ ಜಮೀನುಗಳನ್ನು ಸೇರಿಸಿ."
            elif language == "te":
                return "మీ ఖాతాలో ప్రస్తుతం ఎటువంటి నమోదైన పొలాలు లేవు. మీరు **పొలం నమోదు (Field Registration)** ట్యాబ్‌లో మీ పొలాలను నమోదు చేసుకోవచ్చు."
            elif language == "hi":
                return "आपके खाते में वर्तमान में कोई पंजीकृत खेत नहीं है। आप **खेत पंजीकरण (Field Registration)** टैब में अपने खेतों को पंजीकृत कर सकते हैं।"
            return "You do not currently have any registered agricultural fields. You can register your fields in the **Field Registration** tab."

        total_acres = sum(float(f.area_acres or 0.0) for f in farmer_fields)
        fields_data = []
        for f in farmer_fields:
            lr = db.query(SensorReading).filter(SensorReading.field_id == f.field_id).order_by(SensorReading.reading_timestamp.desc()).first()
            sm_str = f"{lr.soil_moisture:.1f}%" if lr else "No sensor data"
            min_thresh, max_thresh = get_field_thresholds(f)
            status_key = "needs_water" if lr and lr.soil_moisture < min_thresh else "optimal" if lr and lr.soil_moisture <= max_thresh else "saturated" if lr else "pending"
            fields_data.append({
                "field_name": f.field_name,
                "field_id": f.field_id,
                "crop_type": f.crop_type,
                "crop_variety": f.crop_variety or "Standard",
                "growth_stage": f.growth_stage or "Vegetative",
                "area_acres": f.area_acres or 2.0,
                "soil_type": f.soil_type or "Loam",
                "soil_moisture_str": sm_str,
                "min_thresh": min_thresh,
                "max_thresh": max_thresh,
                "status_key": status_key,
                "irrigation": get_field_irrigation_method(f),
            })

        return format_multilingual_list_fields(
            farmer_name=farmer.farmer_name,
            fields_data=fields_data,
            total_acres=total_acres,
            lang=language,
        )

    # -------------------------------------------------------------------------
    # Intent: MY_CROPS
    # -------------------------------------------------------------------------
    if intent == "MY_CROPS":
        farmer_fields = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).all()
        if not farmer_fields:
            return "You do not have any registered crops yet. Register your fields and crops in the **Field Registration** tab."

        crop_items = []
        for f in farmer_fields:
            lr = db.query(SensorReading).filter(SensorReading.field_id == f.field_id).order_by(SensorReading.reading_timestamp.desc()).first()
            sm_str = f"{lr.soil_moisture:.1f}%" if lr else "N/A"
            min_thresh, max_thresh = get_field_thresholds(f)
            irrigation = get_field_irrigation_method(f)
            crop_items.append(
                f"- **{f.crop_type}** ({f.crop_variety or 'High-Yielding Variety'})\n"
                f"  - **Field Location:** {f.field_name} ({f.area_acres or 2.0} Acres)\n"
                f"  - **Current Stage:** {f.growth_stage or 'Vegetative'}\n"
                f"  - **Soil Moisture:** {sm_str} (Optimal: {min_thresh:.1f}%–{max_thresh:.1f}%)\n"
                f"  - **Water Application:** {irrigation}"
            )

        crops_text = "\n".join(crop_items)
        return (
            f"### 🌱 Crops Currently Registered on Your Farm\n\n"
            f"You are currently cultivating **{len(farmer_fields)} crop plots**:\n\n"
            f"{crops_text}\n\n"
            f"KrishiJal continuously evaluates soil moisture and crop evapotranspiration ($ET_c$) to optimize yield across all your crops."
        )

    # -------------------------------------------------------------------------
    # Intent: FARM_OVERVIEW
    # -------------------------------------------------------------------------
    if intent == "FARM_OVERVIEW":
        farmer_fields = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).all()
        if not farmer_fields:
            return "No fields currently registered in your KrishiJal dashboard."

        total_acres = sum(float(f.area_acres or 0.0) for f in farmer_fields)
        low_moisture_fields = []
        for f in farmer_fields:
            lr = db.query(SensorReading).filter(SensorReading.field_id == f.field_id).order_by(SensorReading.reading_timestamp.desc()).first()
            min_thresh, _ = get_field_thresholds(f)
            if lr and lr.soil_moisture < min_thresh:
                low_moisture_fields.append((f.field_name, lr.soil_moisture, min_thresh))

        if low_moisture_fields:
            urgent_items = ", ".join([f"**{name}** ({m:.1f}%)" for name, m, _ in low_moisture_fields])
            health_summary = f"⚠️ **Attention Required:** {urgent_items} is below the critical threshold and requires irrigation."
        else:
            health_summary = "✅ **All fields have optimal soil moisture.** No emergency irrigation required today."

        return (
            f"### 🚜 KrishiJal Farm Overview & Health Status\n\n"
            f"- **Farmer Account:** {farmer.farmer_name} ({farmer.district or 'Dharwad'}, {farmer.state or 'Karnataka'})\n"
            f"- **Total Registered Fields:** {len(farmer_fields)} fields ({total_acres:.1f} total acres)\n"
            f"- **Telemetry Monitoring:** Live IoT Soil Moisture & Weather APIs connected\n\n"
            f"{health_summary}\n\n"
            f"Ask me about any specific field or check today's recommended irrigation schedule!"
        )

    # -------------------------------------------------------------------------
    # Intent: WEATHER_QUERY
    # -------------------------------------------------------------------------
    if intent == "WEATHER_QUERY":
        w = None
        if field:
            w = (
                db.query(WeatherData)
                .filter(WeatherData.field_id == field.field_id)
                .order_by(WeatherData.is_live.desc(), WeatherData.created_at.desc(), WeatherData.forecast_timestamp.desc())
                .first()
            )
        if not w:
            w = (
                db.query(WeatherData)
                .order_by(WeatherData.is_live.desc(), WeatherData.created_at.desc(), WeatherData.forecast_timestamp.desc())
                .first()
            )

        if not w:
            return "Live weather data has not been fetched for your field yet. Please open the Weather section or refresh weather for your field to retrieve live meteorological conditions."

        loc = w.location_name or (f"{field.district}, {field.state}" if field else None) or f"{farmer.district or 'Field'}, {farmer.state or ''}".strip(", ")
        temp = round(float(w.temperature), 1)
        humidity = round(float(w.humidity), 1)
        rain_prob = round(float(w.rainfall_probability), 1)
        wind = round(float(w.wind_speed), 1)
        cond = w.weather_condition

        return format_multilingual_weather_query(
            loc=loc,
            temp=temp,
            humidity=humidity,
            rain_prob=rain_prob,
            wind=wind,
            cond=cond,
            lang=language,
        )

    # -------------------------------------------------------------------------
    # Intent: IRRIGATION_SCHEDULE
    # -------------------------------------------------------------------------
    if intent == "IRRIGATION_SCHEDULE":
        farmer_fields = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).all()
        if not farmer_fields:
            if language == "kn":
                return "ವೇಳಾಪಟ್ಟಿ ರಚಿಸಲು ನಿಮ್ಮ ಖಾತೆಯಲ್ಲಿ ಜಮೀನುಗಳು ನೋಂದಾಯಿತವಾಗಿಲ್ಲ."
            elif language == "te":
                return "షెడ్యూల్ చేయడానికి మీ ఖాతాలో పొలాలు ఏవీ నమోదు కాలేదు."
            elif language == "hi":
                return "शेड्यूल तैयार करने के लिए कोई खेत पंजीकृत नहीं है।"
            return "No fields registered to create an irrigation schedule."

        schedule_items = []
        for f in farmer_fields:
            lr = db.query(SensorReading).filter(SensorReading.field_id == f.field_id).order_by(SensorReading.reading_timestamp.desc()).first()
            min_thresh, _ = get_field_thresholds(f)
            if not lr:
                continue
            cur_sm = float(lr.soil_moisture)
            crop = f.crop_type or "Crop"
            stage = f.growth_stage or "Vegetative"
            method = get_field_irrigation_method(f)
            needs_action = cur_sm < min_thresh
            vol = int((float(f.area_acres or 2.0) * 1200)) if needs_action else 0
            try:
                from app.ml.predict import predict_for_field
                ml_res = predict_for_field(db, f.field_id, current_farmer=farmer, include_schedule=True)
                if ml_res:
                    needs_action = bool(ml_res.get("prediction") == 1)
                    vol = int(ml_res.get("recommended_volume_liters") or vol)
            except Exception:
                pass

            schedule_items.append({
                "field_name": f.field_name,
                "crop": crop,
                "stage": stage,
                "moisture": cur_sm,
                "threshold": min_thresh,
                "method": method,
                "action_needed": needs_action,
                "volume": vol,
            })

        if not schedule_items:
            if language == "kn":
                return "ನೋಂದಾಯಿತ ಜಮೀನುಗಳಿಗೆ ಇನ್ನೂ ಸೆನ್ಸರ್ ತೇವಾಂಶ ರೀಡಿಂಗ್‌ಗಳು ದಾಖಲಾಗಿಲ್ಲ; ವೇಳಾಪಟ್ಟಿ ಲೆಕ್ಕಹಾಕಲು ಮೊದಲು ಸೆನ್ಸರ್ ಡೇಟಾ ಸೇರಿಸಿ."
            if language == "hi":
                return "पंजीकृत खेतों के लिए अभी तक सेंसर नमी रीडिंग दर्ज नहीं है; शेड्यूल तैयार करने के लिए पहले सेंसर डेटा जोड़ें।"
            return "Registered fields do not have recorded soil moisture readings yet. Log or sync sensor telemetry to compute today's schedule."

        return format_multilingual_schedule(schedule_items, language)

    # -------------------------------------------------------------------------
    # Intent: WATER_CONSUMPTION
    # -------------------------------------------------------------------------
    if intent == "WATER_CONSUMPTION":
        farmer_fields = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).all()
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_start = now - timedelta(days=7)

        all_events = (
            db.query(IrrigationHistory)
            .filter(IrrigationHistory.farmer_id == farmer.farmer_id)
            .order_by(IrrigationHistory.started_at.desc())
            .all()
        )
        total_today = sum(
            float(ev.water_volume_liters or 0.0)
            for ev in all_events
            if ev.started_at and (ev.started_at.replace(tzinfo=timezone.utc) if ev.started_at.tzinfo is None else ev.started_at) >= today_start
        )
        total_7d = sum(
            float(ev.water_volume_liters or 0.0)
            for ev in all_events
            if ev.started_at and (ev.started_at.replace(tzinfo=timezone.utc) if ev.started_at.tzinfo is None else ev.started_at) >= week_start
        )

        if language == "kn":
            return (
                f"### 💧 ಜಮೀನಿನ ನೀರಿನ ಬಳಕೆ ವರದಿ ({len(farmer_fields)} ಜಮೀನುಗಳು)\n\n"
                f"- **ಇಂದು ಬಳಸಿದ ನೀರು:** **{total_today:,.0f} ಲೀಟರ್**\n"
                f"- **ಕಳೆದ 7 ದಿನಗಳ ಒಟ್ಟು ಬಳಕೆ:** **{total_7d:,.0f} ಲೀಟರ್** ({len(all_events)} ದಾಖಲಿತ ಚಕ್ರಗಳು)\n\n"
                + ("ಪ್ರಸ್ತುತ ಯಾವುದೇ ನೀರಾವರಿ ಪಂಪ್ ಚಕ್ರಗಳು ದಾಖಲಾಗಿಲ್ಲ." if not all_events else "ಎಲ್ಲಾ ಅಂಕಿಅಂಶಗಳು ನಿಮ್ಮ ನಿಜವಾದ ನೀರಾವರಿ ಇತಿಹಾಸದಿಂದ ಪಡೆಯಲಾಗಿದೆ.")
            )
        if language == "hi":
            return (
                f"### 💧 खेत की जल खपत रिपोर्ट ({len(farmer_fields)} खेत)\n\n"
                f"- **आज उपयोग किया गया पानी:** **{total_today:,.0f} लीटर**\n"
                f"- **पिछले 7 दिनों की कुल खपत:** **{total_7d:,.0f} लीटर** ({len(all_events)} दर्ज सिंचाई चक्र)\n\n"
                + ("अभी तक कोई सिंचाई चक्र दर्ज नहीं हुआ है।" if not all_events else "यह विवरण आपके वास्तविक सिंचाई लॉग पर आधारित है।")
            )
        return (
            f"### 💧 Farm Water Consumption Summary ({len(farmer_fields)} field(s))\n\n"
            f"- **Today's Logged Water Applied:** **{total_today:,.0f} Liters**\n"
            f"- **7-Day Logged Consumption:** **{total_7d:,.0f} Liters** across {len(all_events)} logged irrigation cycle(s)\n\n"
            + ("No irrigation valve runs have been logged yet in your history." if not all_events else "All totals above come directly from your authenticated PostgreSQL irrigation history.")
        )

    # -------------------------------------------------------------------------
    # Intent: FIELD_DETAILS
    # -------------------------------------------------------------------------
    if intent == "FIELD_DETAILS":
        if not field:
            farmer_fields = db.query(Field).filter(Field.farmer_id == farmer.farmer_id).all()
            field_names = ", ".join([f"**{f.field_name}**" for f in farmer_fields]) if farmer_fields else "your fields"
            return f"Please specify which field you would like details for. Available fields: {field_names}."

        lr = db.query(SensorReading).filter(SensorReading.field_id == field.field_id).order_by(SensorReading.reading_timestamp.desc()).first()
        sm_str = f"**{lr.soil_moisture:.1f}%**" if lr else "No reading on record"
        temp_str = f"{lr.soil_temperature:.1f}°C" if lr and lr.soil_temperature else "26.5°C"
        ph_str = f"{lr.soil_ph:.1f}" if lr and lr.soil_ph else "6.8"
        min_m, max_m = get_field_thresholds(field)
        irrigation = get_field_irrigation_method(field)

        return (
            f"### 📋 Field Profile: {field.field_name} (`{field.field_id}`)\n\n"
            f"- **Crop Cultivated:** {field.crop_type} (Variety: {field.crop_variety or 'High-Yielding'})\n"
            f"- **Current Growth Stage:** {field.growth_stage or 'Vegetative'}\n"
            f"- **Field Area:** {field.area_acres or 2.5} Acres\n"
            f"- **Soil Characteristics:** {field.soil_type or 'Clay'} (pH: {ph_str})\n"
            f"- **Latest Sensor Readings:** Soil Moisture: {sm_str} • Soil Temp: {temp_str}\n"
            f"- **Moisture Thresholds:** Min: **{min_m:.1f}%** • Max: **{max_m:.1f}%**\n"
            f"- **Irrigation System:** {irrigation}\n\n"
            f"Ask 'Does this field need irrigation today?' to get a real-time irrigation recommendation."
        )

    # -------------------------------------------------------------------------
    # Intent: FIELD_COMPARISON
    # -------------------------------------------------------------------------
    if intent == "FIELD_COMPARISON":
        fields_to_compare = comparison_fields if comparison_fields and len(comparison_fields) >= 2 else db.query(Field).filter(Field.farmer_id == farmer.farmer_id).all()
        if not fields_to_compare:
            if language == "kn":
                return "ಹೋಲಿಕೆ ಮಾಡಲು ನಿಮ್ಮ ಖಾತೆಯಲ್ಲಿ ಯಾವುದೇ ಜಮೀನುಗಳಿಲ್ಲ."
            elif language == "te":
                return "పోల్చడానికి మీ ఖాతాలో పొలాలు ఏవీ నమోదు కాలేదు."
            elif language == "hi":
                return "तुलना करने के लिए कोई खेत पंजीकृत नहीं है।"
            return "You do not have any registered agricultural fields under your farmer account to compare."

        field_summaries = []
        for f in fields_to_compare:
            lr = db.query(SensorReading).filter(SensorReading.field_id == f.field_id).order_by(SensorReading.reading_timestamp.desc()).first()
            sm = lr.soil_moisture if lr else None
            min_t, max_t = get_field_thresholds(f)
            field_summaries.append({
                "field_name": f.field_name,
                "crop": f.crop_type,
                "stage": f.growth_stage or "Vegetative",
                "moisture": sm,
                "min_thresh": min_t,
                "max_thresh": max_t,
                "soil": f.soil_type or "Loam",
            })

        return format_multilingual_field_comparison(field_summaries, language)

    # -------------------------------------------------------------------------
    # Intent: HISTORICAL_ANALYSIS
    # -------------------------------------------------------------------------
    if intent == "HISTORICAL_ANALYSIS":
        if not field or not telemetry:
            return "Please select or mention a registered field to view its 7-day soil moisture history."

        stats = telemetry["history_stats"]
        lr = telemetry["latest_reading"]

        if stats["count"] == 0:
            return (
                f"**Field:** {field.field_name} ({field.crop_type})\n\n"
                f"There are currently no historical sensor readings recorded for **{field.field_name}** in the database. "
                f"Once sensor readings are recorded, 7-day trend analysis and moisture statistics will appear here."
            )

        cur_str = f"**{lr.soil_moisture}%**" if lr else "N/A"
        return (
            f"**Field:** {field.field_name} ({field.crop_type})\n\n"
            f"**7-Day Summary:** Average moisture: **{stats['avg_moisture']}%**, Minimum: **{stats['min_moisture']}%**, Maximum: **{stats['max_moisture']}%** across {stats['count']} recorded readings.\n\n"
            f"**Trend:** {stats['trend_summary']}\n\n"
            f"**Agronomic assessment:** Over the past 7 days, soil moisture in {field.field_name} maintained an average of {stats['avg_moisture']}%. "
            f"The current reading is {cur_str}, indicating that root zone moisture is {stats['trend_summary'].lower()} relative to crop uptake and weather conditions."
        )

    # -------------------------------------------------------------------------
    # Intent: SENSOR_TROUBLESHOOTING
    # -------------------------------------------------------------------------
    if intent == "SENSOR_TROUBLESHOOTING":
        sensor = telemetry["sensor"] if telemetry else None
        sensor_id = sensor.sensor_id if sensor else "Assigned Node"
        return (
            f"If your IoT soil moisture sensor (**{sensor_id}**) is showing disconnected or offline status, perform these diagnostic steps:\n\n"
            f"1. **Power Supply & Battery Check:** Check solar panel surface for dust/debris and measure battery voltage (healthy: 3.7V–4.2V).\n\n"
            f"2. **Gateway & Wireless Connectivity:** Verify line-of-sight distance between sensor node and local LoRa/GSM receiver gateway (within 1.2 km).\n\n"
            f"3. **Probe Soil Contact & Cables:** Inspect probe prongs for root compaction or corrosion; re-insert vertically into undisturbed soil at 15 cm depth.\n\n"
            f"4. **Re-synchronize with KrishiJal:** Power cycle the sensor node by pressing the reboot pin for 3 seconds, wait 60 seconds, and refresh the KrishiJal dashboard."
        )

    # -------------------------------------------------------------------------
    # Intent: WATER_CONSERVATION
    # -------------------------------------------------------------------------
    if intent == "WATER_CONSERVATION":
        crop_name = field.crop_type if field else "Crops"
        return (
            f"Practical water conservation techniques for your farm:\n\n"
            f"1. **Drip & Micro-Irrigation:** Shift from flood irrigation to inline drip irrigation to reduce water losses by 40%–60%.\n\n"
            f"2. **Soil Mulching:** Apply 5–7 cm of organic straw or plastic mulch across planting beds to conserve up to 35% of soil surface moisture.\n\n"
            f"3. **Moisture-Based Scheduling:** Irrigate only when sensor readings drop below allowable depletion (e.g., 35%–40%), avoiding fixed calendar intervals.\n\n"
            f"4. **Weather Forecast Synchronization:** Postpone irrigation pulses whenever rain probability exceeds 50% in the 24-hour forecast."
        )

    # -------------------------------------------------------------------------
    # Intent: WEATHER_IMPACT
    # -------------------------------------------------------------------------
    if intent == "WEATHER_IMPACT":
        w = telemetry["latest_weather"] if telemetry else None
        crop = field.crop_type if field else "your crop"
        if not w:
            return (
                f"**Weather:** Telemetry forecast currently unavailable.\n\n"
                f"**Impact:** Rainfall directly reduces irrigation requirements for **{crop}**. A rain event of 15–20 mm typically satisfies crop water needs for 3 to 5 days.\n\n"
                f"**Recommendation:** Monitor soil moisture sensor readings before applying water."
            )

        rain_prob = round(w.rainfall_probability, 1)
        temp = round(w.temperature, 1)
        humidity = round(w.humidity, 1)
        cond = w.weather_condition

        if rain_prob >= 50:
            impact_text = f"Significant rainfall probability (**{rain_prob}%** with {cond}) will naturally recharge the root zone and replenish soil moisture."
            rec_text = "Postpone planned irrigation to prevent waterlogging, soil compaction, and fertilizer leaching. Re-evaluate moisture after the storm passes."
        elif rain_prob >= 25:
            impact_text = f"Moderate rain probability (**{rain_prob}%**) with ambient temperature of {temp}°C. Evaporative demand will be moderate."
            rec_text = "Hold off on full irrigation; apply only a minimal maintenance pulse if soil moisture is critically depleted."
        else:
            impact_text = f"Low rain probability (**{rain_prob}%**) with temperature of {temp}°C and {humidity}% humidity. Normal crop evapotranspiration will continue."
            rec_text = "Proceed with standard sensor-based irrigation scheduling according to current soil moisture levels."

        return (
            f"**Weather:** {cond}, **{temp}°C**, **{humidity}%** relative humidity, and **{rain_prob}%** rainfall probability.\n\n"
            f"**Impact:** {impact_text}\n\n"
            f"**Recommendation:** {rec_text}"
        )

    # -------------------------------------------------------------------------
    # Intent: FLOWERING_STAGE_OR_CROP_MGMT
    # -------------------------------------------------------------------------
    if intent == "FLOWERING_STAGE_OR_CROP_MGMT":
        crop_name = field.crop_type if field else "Field Crops"
        return (
            f"### Importance of Soil Moisture During Flowering / Anthesis: {crop_name}\n\n"
            f"Flowering (anthesis and heading) is universally the **most moisture-sensitive phenological stage** in crop physiology:\n\n"
            f"1. **Pollen Viability & Fertilization:** Moisture stress during flowering causes pollen sterility and flower abortion, drastically reducing grain yield.\n"
            f"2. **Photosynthate Translocation:** Adequate root zone moisture is vital to transport carbohydrates to newly forming grain sinks.\n"
            f"3. **Moisture Thresholds:** Maintain soil moisture strictly within **55%–75% Field Capacity**. Never allow moisture to fall below 38% during this critical window.\n"
            f"4. **Irrigation Strategy:** Apply light, frequent irrigations rather than heavy inundations to avoid lodging and root hypoxia."
        )

    # -------------------------------------------------------------------------
    # Intent: GENERAL_AGRONOMY
    # -------------------------------------------------------------------------
    if intent == "GENERAL_AGRONOMY":
        return get_agronomic_knowledge_answer(user_message, farmer, db)

    # -------------------------------------------------------------------------
    # Intent: SOIL_MOISTURE_EXPLANATION
    # -------------------------------------------------------------------------
    if intent == "SOIL_MOISTURE_EXPLANATION":
        if not field or not telemetry:
            return "Please select or register a field to explain its soil moisture readings."
        lr = telemetry.get("latest_reading")
        crop_name = field.crop_type or "Crop"
        stage = field.growth_stage or "Vegetative"
        soil = field.soil_type or "Soil"
        staleness = telemetry.get("staleness_note", "Recorded recently")
        sm = lr.soil_moisture if lr else None
        thresholds = get_stage_thresholds(crop_name, stage)
        opt_min = thresholds.get("opt_min", 45.0)
        opt_max = thresholds.get("opt_max", 65.0)
        crit_min = thresholds.get("min", 35.0)

        if sm is None:
            return (
                f"**Field:** {field.field_name} ({crop_name}, {stage})\n\n"
                f"**Current moisture:** No sensor readings recorded yet.\n\n"
                f"**Optimal range:** **{opt_min}%–{opt_max}%** for {crop_name} in {stage} stage ({soil}).\n\n"
                f"**Interpretation:** Without active telemetry readings, root zone moisture status cannot be evaluated.\n\n"
                f"**Recommendation:** Connect the IoT probe or enter a manual reading in the Sensor Data tab."
            )

        if sm < crit_min:
            interp = f"Soil moisture ({sm}%) has dropped below the critical threshold of {crit_min}%. Plant roots are experiencing moisture stress, which impairs transpiration and nutrient uptake."
            action = f"Apply 20–25 mm of irrigation to {field.field_name} as soon as possible."
        elif sm < opt_min:
            interp = f"Soil moisture ({sm}%) is below the optimal range ({opt_min}%–{opt_max}%). Available water capacity is depleting."
            action = "Plan an irrigation pulse within the next 24 to 48 hours."
        elif sm <= opt_max:
            interp = f"Soil moisture ({sm}%) is in the optimal target zone ({opt_min}%–{opt_max}%). The crop has sufficient available water for healthy growth without oxygen starvation in the root zone."
            action = "Hold off on irrigation. Soil moisture is optimal."
        else:
            interp = f"Soil moisture ({sm}%) is elevated above the optimal ceiling ({opt_max}%), indicating saturation. Excess moisture displaces pore oxygen."
            action = "Do not irrigate. Verify that field drainage channels are unobstructed."

        return (
            f"**Field:** {field.field_name} ({crop_name}, {stage})\n\n"
            f"**Current moisture:** **{sm}%** ({staleness})\n\n"
            f"**Optimal range:** **{opt_min}%–{opt_max}%** for {crop_name} in {stage} stage ({soil}).\n\n"
            f"**Interpretation:** {interp}\n\n"
            f"**Recommendation:** {action}"
        )

    # -------------------------------------------------------------------------
    # Default Intent: IRRIGATION_RECOMMENDATION
    # -------------------------------------------------------------------------
    if not field or not telemetry:
        if language == "kn":
            return "ನೀರಾವರಿ ಶಿಫಾರಸು ಪಡೆಯಲು ದಯವಿಟ್ಟು ಕೃಷಿಜಲದಲ್ಲಿ ಜಮೀನನ್ನು ನೋಂದಾಯಿಸಿ ಅಥವಾ ಆಯ್ಕೆಮಾಡಿ."
        elif language == "te":
            return "నీటిపారుదల సిఫార్సు కోసం దయచేసి క్రిషిజాల్‌లో పొలాన్ని నమోదు చేసుకోండి లేదా ఎంచుకోండి."
        elif language == "hi":
            return "सिंचाई की सलाह के लिए कृपया कृषि-जल में खेत पंजीकृत करें या चुनें।"
        return "Please register a field in KrishiJal or select an active field to generate an irrigation recommendation."

    lr = telemetry.get("latest_reading")
    w = telemetry.get("latest_weather")
    crop_name = field.crop_type or "Crop"
    stage = field.growth_stage or "Vegetative"
    soil = field.soil_type or "Loam"

    sm = lr.soil_moisture if lr else None
    min_thresh, max_thresh = get_field_thresholds(field)

    weather_cond = w.weather_condition if w else None
    temp = float(w.temperature) if w else None
    humidity = float(w.humidity) if w else None
    rain_prob = float(w.rainfall_probability) if w else None

    base_rec = format_multilingual_irrigation_recommendation(
        field_name=field.field_name,
        crop_type=crop_name,
        growth_stage=stage,
        soil_type=soil,
        current_moisture=sm,
        min_thresh=min_thresh,
        max_thresh=max_thresh,
        weather_cond=weather_cond,
        temperature=temp,
        humidity=humidity,
        rain_probability=rain_prob,
        lang=language,
        is_stale=bool(telemetry.get("is_stale")),
        staleness_note=str(telemetry.get("staleness_note") or ""),
    )

    # Attach live ML Engine inference if model is available
    try:
        from app.ml.predict import predict_for_field
        ml_res = predict_for_field(db, field.field_id, current_farmer=farmer, include_schedule=True)
        if ml_res:
            pred_req = (ml_res.get("prediction") == 1)
            conf = ml_res.get("confidence_pct", 98.0)
            model_name = ml_res.get("model_used", "RandomForest")
            vol_liters = ml_res.get("recommended_volume_liters", 0.0)
            sched = ml_res.get("optimized_schedule")

            if language == "kn":
                decision_str = "ನೀರಾವರಿ ಅಗತ್ಯವಿದೆ" if pred_req else "ನೀರಾವರಿ ಅಗತ್ಯವಿಲ್ಲ"
                ml_note = f"\n\n🤖 **ML ಮಾದರಿ ಮುನ್ಸೂಚನೆ ({model_name} • ವಿಶ್ವಾಸ: {conf}%):** {decision_str}."
                if pred_req and vol_liters > 0:
                    ml_note += f" ಶಿಫಾರಸು ನೀರಿನ ಪ್ರಮಾಣ: **~{vol_liters:,.0f} ಲೀಟರ್**."
                if sched and sched.get("time_window"):
                    ml_note += f" ಸೂಕ್ತ ಸಮಯ: **{sched.get('time_window')}**."
            elif language == "te":
                decision_str = "నీటిపారుదల అవసరం" if pred_req else "నీటిపారుదల అవసరం లేదు"
                ml_note = f"\n\n🤖 **క్రిషిజాల్ ML ప్రిడిక్షన్ ({model_name} • ఖచ్చితత్వం: {conf}%):** {decision_str}."
                if pred_req and vol_liters > 0:
                    ml_note += f" సిఫార్సు పరిమాణం: **~{vol_liters:,.0f} లీటర్లు**."
                if sched and sched.get("time_window"):
                    ml_note += f" అనువైన సమయం: **{sched.get('time_window')}**."
            elif language == "hi":
                decision_str = "सिंचाई आवश्यक है" if pred_req else "सिंचाई की आवश्यकता नहीं है"
                ml_note = f"\n\n🤖 **कृषि-जल ML मॉडल भविष्यवाणी ({model_name} • विश्वास: {conf}%):** {decision_str}."
                if pred_req and vol_liters > 0:
                    ml_note += f" अनुमानित जल मात्रा: **~{vol_liters:,.0f} लीटर**."
                if sched and sched.get("time_window"):
                    ml_note += f" अनुशंसित समय: **{sched.get('time_window')}**."
            else:
                decision_str = "Irrigation Required" if pred_req else "No Irrigation Required"
                ml_note = f"\n\n🤖 **ML Model Prediction ({model_name} • Confidence: {conf}%):** {decision_str}."
                if pred_req and vol_liters > 0:
                    ml_note += f" Recommended Water Volume: **~{vol_liters:,.0f} Liters**."
                if sched and sched.get("time_window"):
                    ml_note += f" Low-Evaporation Window: **{sched.get('time_window')}**."

            return base_rec + ml_note
    except Exception as e:
        logger.warning(f"ML grounding in AI Assistant optional fallback: {type(e).__name__}")

    return base_rec


# ============================================================================
# LLM Runtime & Invocation
# ============================================================================

def check_ollama_status() -> bool:
    """Check if the local Ollama server is active and reachable."""
    try:
        url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/tags"
        req = urllib.request.Request(url, headers={"User-Agent": "KrishiJal-Backend"})
        with urllib.request.urlopen(req, timeout=0.4) as response:
            return response.status == 200
    except Exception:
        return False


def _call_ollama_llm(prompt: str, system_prompt: str) -> Optional[str]:
    """Invoke the pretrained local Ollama LLM (e.g. llama3.2:3b) via REST API with fast capped timeout."""
    try:
        url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/generate"
        payload = {
            "model": settings.OLLAMA_MODEL,
            "prompt": prompt,
            "system": system_prompt,
            "stream": False,
            "options": {
                "temperature": 0.2,
                "top_p": 0.85,
                "num_predict": 75,
                "num_ctx": 1024,
            },
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json", "User-Agent": "KrishiJal-Backend"},
            method="POST",
        )
        timeout_sec = getattr(settings, "OLLAMA_TIMEOUT_SECONDS", 2.0)
        with urllib.request.urlopen(req, timeout=timeout_sec) as response:
            if response.status == 200:
                result = json.loads(response.read().decode("utf-8"))
                return result.get("response", "").strip()
    except Exception as e:
        logger.warning(f"Ollama fast generation fallback triggered: {e}")
    return None


def _ensure_deterministic_telemetry_warnings(
    response_content: str,
    target_field: Optional[Field],
    telemetry: Optional[Dict[str, Any]],
    ml_summary: Optional[MLPredictionSummary],
    intent: str,
    lang: str,
    active_alerts_summary: Optional[List[str]] = None,
    user_message: str = "",
) -> str:
    """Deterministically enforce field-scoped stale/missing sensor warnings and ML separation
    regardless of which LLM backend (Sarvam AI, Ollama, or deterministic engine) generated prose.
    Never invents sensor readings or timestamps.
    """
    if not target_field or not telemetry:
        return response_content

    text = (response_content or "").strip()
    is_stale = bool(telemetry.get("is_stale"))
    latest_reading = telemetry.get("latest_reading")
    staleness_note = str(telemetry.get("staleness_note") or "").strip()

    if is_stale and latest_reading is not None:
        if "Stale Sensor Warning" not in text:
            if lang == "kn":
                banner = f"⚠️ **ಗಮನಿಸಿ (ಹಳೆಯ ಸೆನ್ಸರ್ ಡೇಟಾ • Stale Sensor Warning):** {target_field.field_name} — {staleness_note}. ಇದು ನೇರ ಮಾಹಿತಿಯಲ್ಲ."
            elif lang == "hi":
                banner = f"⚠️ **सूचना (पुराना सेंसर डेटा • Stale Sensor Warning):** {target_field.field_name} — {staleness_note}। यह लाइव रीडिंग नहीं है।"
            elif lang == "te":
                banner = f"⚠️ **గమనిక (పాత సెన్సార్ డೇటా • Stale Sensor Warning):** {target_field.field_name} — {staleness_note}."
            else:
                banner = f"⚠️ **Stale Sensor Warning:** {target_field.field_name} — {staleness_note}. This is not a live reading."
            text = f"{banner}\n\n{text}"
    elif latest_reading is None:
        has_missing_sensor_notice = any(
            marker in text
            for marker in (
                "No live sensor",
                "Sensor Telemetry Unavailable",
                "Unavailable",
                "कोई लाइव सेंसर",
                "ಸೆನ್ಸರ್ ಮಾಹಿತಿ ಲಭ್ಯವಿಲ್ಲ",
                "లైవ్ సెన్సార్",
            )
        )
        if not has_missing_sensor_notice:
            if lang == "kn":
                banner = f"⚠️ **ಸೆನ್ಸರ್ ಮಾಹಿತಿ ಲಭ್ಯವಿಲ್ಲ (Unavailable):** {target_field.field_name} ಜಮೀನಿಗೆ ಯಾವುದೇ ನೇರ ಸೆನ್ಸರ್ ರೀಡಿಂಗ್ ದಾಖಲಾಗಿಲ್ಲ."
            elif lang == "hi":
                banner = f"⚠️ **सेंसर डेटा उपलब्ध नहीं (Unavailable):** {target_field.field_name} के लिए कोई लाइव सेंसर रीडिंग दर्ज नहीं है।"
            elif lang == "te":
                banner = f"⚠️ **సెన్సార్ సమాచారం అందుబాటులో లేదు (Unavailable):** {target_field.field_name} కోసం లైవ్ సెన్సార్ రీడింగ్ నమోదు కాలేదు."
            else:
                banner = f"⚠️ **Stale Sensor Warning:** No live sensor readings are recorded yet for {target_field.field_name} (telemetry Unavailable)."
            text = f"{banner}\n\n{text}"

    if active_alerts_summary and (
        intent == "ALERTS_QUERY"
        or "alert" in user_message.lower()
        or "drought" in user_message.lower()
    ):
        if lang == "en" and "CRITICAL" not in text and "Threshold" not in text:
            min_t, max_t = get_field_thresholds(target_field)
            alerts_line = "; ".join(active_alerts_summary[:3])
            text = (
                f"{text}\n\n🚨 **Active Field Alerts ({target_field.field_name} • "
                f"Threshold {min_t:.0f}%–{max_t:.0f}%):** {alerts_line}."
            )

    if ml_summary is not None and intent == "IRRIGATION_RECOMMENDATION":
        if lang == "en" and "ML Model Prediction" not in text:
            decision_str = "Irrigation Required" if ml_summary.requires_irrigation else "No Irrigation Required"
            ml_note = (
                f"\n\n🤖 **ML Model Prediction ({ml_summary.model_used} • Confidence: {ml_summary.confidence_pct}%):** "
                f"{decision_str}."
            )
            if ml_summary.requires_irrigation and ml_summary.recommended_volume_liters > 0:
                ml_note += f" Recommended Water Volume: **~{ml_summary.recommended_volume_liters:,.0f} Liters**."
            text = f"{text}{ml_note}"

    return text


# ============================================================================
# Main Entry Point: process_farmer_ai_query
# ============================================================================

def process_farmer_ai_query(
    db: Session,
    farmer: Farmer,
    message: str,
    field_id: Optional[str] = None,
    session_id: str = "default",
    preferred_language: Optional[str] = "auto",
) -> Tuple[ChatMessage, AgronomicContextGrounding, str, str]:
    """Complete intelligent RAG pipeline with multilingual Indian language support (en, hi, kn, te):
    1. Language detection
    2. Intent classification
    3. Explicit crop & field resolution scoped to authenticated farmer
    4. Live PostgreSQL telemetry, staleness, weather, active alerts, irrigation history, and ML predictions
    5. Distinct ML Prediction vs AI Explanation generation (Sarvam AI -> Ollama fallback -> Agronomic Engine)
    6. Database chat persistence
    """
    from app.routes.alert_routes import evaluate_farmer_alerts
    from app.services.sarvam_service import (
        generate_sarvam_chat_completion,
        is_sarvam_configured,
        SarvamServiceError,
    )

    detected_lang = detect_message_language(message, preferred_language)
    intent = classify_question_intent(message)
    target_field, resolution_note, comparison_fields = resolve_target_field(farmer, message, field_id, db)

    grounding = AgronomicContextGrounding()
    telemetry = None
    ml_summary: Optional[MLPredictionSummary] = None
    ml_model_name: Optional[str] = None

    if comparison_fields and intent in ("FIELD_COMPARISON", "IRRIGATION_RECOMMENDATION"):
        intent = "FIELD_COMPARISON"

    NON_FIELD_INTENTS = {
        "LIST_FIELDS",
        "MY_CROPS",
        "FARM_OVERVIEW",
        "WEATHER_QUERY",
        "IRRIGATION_SCHEDULE",
        "WATER_CONSUMPTION",
        "IRRIGATION_HISTORY",
        "ALERTS_QUERY",
        "GENERAL_AGRONOMY",
        "WATER_CONSERVATION",
        "SENSOR_TROUBLESHOOTING",
        "FLOWERING_STAGE_OR_CROP_MGMT",
        "WEATHER_IMPACT",
        "FIELD_COMPARISON",
    }

    # Handle crop/field mismatch or clarification upfront
    if resolution_note and not target_field and not comparison_fields and intent not in NON_FIELD_INTENTS:
        content = resolution_note
        model_label = "KrishiJal Agronomic Expert Engine (Telemetry Grounded)"

        user_msg = ChatMessage(
            farmer_id=farmer.farmer_id,
            session_id=session_id,
            role="user",
            content=message,
            context_summary=f"intent={intent}, error=field_resolution",
        )
        db.add(user_msg)

        assistant_msg = ChatMessage(
            farmer_id=farmer.farmer_id,
            session_id=session_id,
            role="assistant",
            content=content,
            model_used=model_label,
            context_summary="unmatched_crop_or_field",
        )
        db.add(assistant_msg)
        db.commit()
        db.refresh(assistant_msg)
        return assistant_msg, grounding, model_label, detected_lang

    if target_field:
        telemetry = retrieve_telemetry_and_history(db, target_field)
        grounding.field_id = target_field.field_id
        grounding.field_name = target_field.field_name
        grounding.crop_type = target_field.crop_type
        grounding.growth_stage = target_field.growth_stage
        grounding.soil_type = target_field.soil_type
        grounding.sensor_status = telemetry.get("sensor_status")
        grounding.is_stale = bool(telemetry.get("is_stale"))
        grounding.staleness_note = telemetry.get("staleness_note")

        lr = telemetry.get("latest_reading")
        min_thr, max_thr = get_field_thresholds(target_field)
        if lr:
            grounding.latest_soil_moisture = round(float(lr.soil_moisture), 1)
            if lr.reading_timestamp:
                grounding.reading_timestamp = lr.reading_timestamp.isoformat()
            sm = grounding.latest_soil_moisture
            if sm < min_thr:
                grounding.moisture_status = "Critically Low / Below Threshold"
            elif sm < min_thr + 8.0:
                grounding.moisture_status = "Warning / Approaching Threshold"
            elif sm <= max_thr:
                grounding.moisture_status = "Optimal / Healthy"
            else:
                grounding.moisture_status = "Excess / Saturated"

        w = telemetry.get("latest_weather")
        if w:
            grounding.air_temperature = round(float(w.temperature), 1)
            grounding.humidity = round(float(w.humidity), 1)
            grounding.weather_condition = w.weather_condition

        recent_irrs = telemetry.get("recent_irrigations") or []
        grounding.recent_irrigation_count = len(recent_irrs)
        if recent_irrs and recent_irrs[0].started_at:
            grounding.last_irrigation_at = recent_irrs[0].started_at.isoformat()

        # Run real ML prediction service for target field
        try:
            from app.ml.predict import predict_for_field
            ml_res = predict_for_field(db, target_field.field_id, current_farmer=farmer, include_schedule=True)
            if ml_res:
                ml_model_name = ml_res.get("model_used", "RandomForest")
                ml_summary = MLPredictionSummary(
                    field_id=target_field.field_id,
                    field_name=target_field.field_name,
                    crop_type=target_field.crop_type,
                    requires_irrigation=bool(ml_res.get("prediction") == 1),
                    recommended_volume_liters=round(float(ml_res.get("recommended_volume_liters") or 0.0), 1),
                    confidence_pct=round(float(ml_res.get("confidence_pct") or 0.0), 1),
                    model_used=ml_model_name,
                    recommended_start_time=ml_res.get("recommended_start_time"),
                )
                grounding.ml_prediction = ml_summary
        except Exception as e:
            logger.warning(f"ML summary unavailable: {type(e).__name__}")

    # Evaluate active alerts strictly scoped to authenticated farmer
    alert_eval = evaluate_farmer_alerts(
        db=db,
        farmer_id=farmer.farmer_id,
        field_id=target_field.field_id if target_field else None,
    )
    active_alerts = alert_eval.get("alerts", [])
    grounding.active_alerts_count = len(active_alerts)
    grounding.active_alerts_summary = [
        f"[{a.get('severity', 'info').upper()}] {a.get('title', '')}"
        for a in active_alerts[:5]
    ]

    # Persist user message to chat history
    user_msg = ChatMessage(
        farmer_id=farmer.farmer_id,
        session_id=session_id,
        role="user",
        content=message,
        context_summary=f"intent={intent}, field_id={grounding.field_id}, moisture={grounding.latest_soil_moisture}%",
    )
    db.add(user_msg)
    db.flush()

    # System Prompt
    system_prompt = (
        "You are KrishiJal AI, an expert agricultural decision support system for smart irrigation. "
        "CRITICAL INSTRUCTIONS:\n"
        "1. Answer the farmer's exact question first without robotic greetings or filler like 'Namaste'.\n"
        "2. Ground your answer strictly in the provided real-time IoT sensor readings and registered field records.\n"
        "3. NEVER substitute another crop or field for the one the user asked about.\n"
        "4. Keep your answer clear, concise, and direct. Do not blabber, pad with unrelated facts, or repeat information.\n"
        "5. Follow the specified bold label formatting precisely without adding unnecessary sections."
    )

    # Detailed Context Prompt (Strictly grounded in DB, ML predictions, alerts, and history)
    field_info_block = ""
    if intent == "FIELD_COMPARISON" or not target_field:
        fields_to_scan = comparison_fields if (intent == "FIELD_COMPARISON" and comparison_fields and len(comparison_fields) >= 2) else db.query(Field).filter(Field.farmer_id == farmer.farmer_id).all()
        field_lines = []
        for f in fields_to_scan:
            lr = db.query(SensorReading).filter(SensorReading.field_id == f.field_id).order_by(SensorReading.reading_timestamp.desc()).first()
            min_t, max_t = get_field_thresholds(f)
            sm_val = f"{lr.soil_moisture}%" if lr else "No sensor data recorded"
            field_lines.append(f"- Field: {f.field_name} (Crop: {f.crop_type}, Stage: {f.growth_stage}, Moisture: {sm_val}, Thresholds: {min_t:.0f}-{max_t:.0f}%, Soil: {f.soil_type})")
        alerts_txt = "\n".join(grounding.active_alerts_summary) if grounding.active_alerts_summary else "None"
        field_info_block = (
            "REGISTERED FARMER FIELDS:\n" + ("\n".join(field_lines) if field_lines else "- None registered yet")
            + f"\n\nACTIVE ALERTS:\n{alerts_txt}\n\n"
        )
    if target_field and telemetry:
        lr = telemetry.get("latest_reading")
        w = telemetry.get("latest_weather")
        min_t, max_t = get_field_thresholds(target_field)
        sm_text = f"{lr.soil_moisture}% ({telemetry['staleness_note']})" if lr else "No sensor readings available"
        w_text = (
            f"{w.weather_condition}, {w.temperature}°C, {w.humidity}% humidity, {w.rainfall_probability}% rain probability (Live={bool(w.is_live)})"
            if w
            else "Weather forecast currently unavailable"
        )
        alerts_txt = "; ".join(grounding.active_alerts_summary) if grounding.active_alerts_summary else "None"
        hist_irrs = telemetry.get("recent_irrigations") or []
        hist_txt = (
            "; ".join(
                f"{ev.status} {f'{ev.water_volume_liters:.0f}L' if ev.water_volume_liters is not None else 'unmetered volume'} "
                f"({ev.started_at.strftime('%d %b %H:%M') if ev.started_at else ''})"
                for ev in hist_irrs[:3]
            )
            if hist_irrs
            else "No logged irrigation cycles yet"
        )
        ml_txt = (
            f"ML Model ({ml_summary.model_used}): requires_irrigation={ml_summary.requires_irrigation}, "
            f"recommended_volume={ml_summary.recommended_volume_liters}L, confidence={ml_summary.confidence_pct}%, "
            f"recommended_window={ml_summary.recommended_start_time}"
            if ml_summary
            else "ML prediction unavailable"
        )

        field_info_block = (
            f"VERIFIED FARM CONTEXT:\n"
            f"- Farmer Location: {farmer.district or ''}, {farmer.state or ''}\n"
            f"- Target Field: {target_field.field_name} (ID: {target_field.field_id})\n"
            f"- Crop: {target_field.crop_type} (Variety: {target_field.crop_variety or 'Local'}, Stage: {target_field.growth_stage})\n"
            f"- Soil Type: {target_field.soil_type}, Thresholds: {min_t:.0f}%-{max_t:.0f}%\n"
            f"- Sensor Status: {telemetry.get('sensor_status')}\n"
            f"- Latest Soil Moisture: {sm_text}\n"
            f"- Weather Forecast: {w_text}\n"
            f"- Active Alerts: {alerts_txt}\n"
            f"- Recent Irrigation History: {hist_txt}\n"
            f"- {ml_txt}\n"
            f"- 7-Day Readings Count: {telemetry['history_stats']['count']}, Avg Moisture: {telemetry['history_stats']['avg_moisture']}%, Min: {telemetry['history_stats']['min_moisture']}%, Max: {telemetry['history_stats']['max_moisture']}%\n"
            f"STRICT RULE: Never invent missing/stale sensor readings or weather. Explicitly tell the farmer if readings are missing or stale. Clearly separate the 'ML Model Prediction' facts from your 'AI Agronomic Explanation'.\n"
        )

    # Format Instruction by Intent
    if intent == "IRRIGATION_RECOMMENDATION":
        format_instruction = (
            "Format your answer using these exact bold labels:\n"
            "**Recommendation:** [Clear recommendation]\n\n"
            "**Field:** [Actual matched field name]\n\n"
            "**Current condition:** [Relevant soil moisture and weather details]\n\n"
            "**Reason:** [Short explanation]\n\n"
            "**Next step:** [Practical action, if needed]"
        )
    elif intent == "SOIL_MOISTURE_EXPLANATION":
        format_instruction = (
            "Format your answer using these exact bold labels:\n"
            "**Field:** [Field name]\n\n"
            "**Current moisture:** [Current reading & timestamp]\n\n"
            "**Optimal range:** [Target min-max]\n\n"
            "**Interpretation:** [Direct explanation of what it means for root zone and crop]\n\n"
            "**Recommendation:** [Clear next action]"
        )
    elif intent == "WEATHER_IMPACT":
        format_instruction = (
            "Format your answer using these exact bold labels:\n"
            "**Weather:** [Actual forecast]\n\n"
            "**Impact:** [How it affects irrigation]\n\n"
            "**Recommendation:** [What the farmer should consider doing]"
        )
    elif intent == "FIELD_COMPARISON":
        format_instruction = (
            "Provide a markdown comparison table of the farmer's fields with their current moisture levels. "
            "Clearly state which field requires the most urgent attention and explain why. "
            "Do NOT use the single-field irrigation template."
        )
    elif intent == "SENSOR_TROUBLESHOOTING":
        format_instruction = (
            "Provide a concise, numbered diagnostic checklist for troubleshooting disconnected soil sensors "
            "(1. Power & Battery, 2. Wireless Gateway, 3. Probe Contact, 4. KrishiJal Re-sync). "
            "Do NOT use the irrigation recommendation template."
        )
    elif intent == "WATER_CONSERVATION":
        format_instruction = (
            "Provide numbered, practical water-saving techniques tailored for Indian farmers "
            "(Drip systems, mulching, threshold scheduling, weather planning). "
            "Do NOT use the single-field irrigation template."
        )
    elif intent == "HISTORICAL_ANALYSIS":
        format_instruction = (
            "Provide a 7-day historical soil moisture analysis using the provided statistics "
            "(Field, 7-Day Summary, Trend, Agronomic assessment)."
        )
    elif intent == "FLOWERING_STAGE_OR_CROP_MGMT":
        format_instruction = (
            "Explain the physiological importance of moisture during flowering/anthesis "
            "and provide actionable management practices to avoid flower drop and sterility."
        )
    else:
        format_instruction = "Provide a concise, direct, and helpful agricultural explanation without unrelated details."

    context_prompt = (
        f"{field_info_block}\n"
        f"QUESTION INTENT: {intent}\n"
        f"FARMER'S QUESTION:\n\"{message}\"\n\n"
        f"FORMAT REQUIREMENT:\n{format_instruction}\n\n"
        f"Provide an accurate, scientific, and actionable response directly addressing the farmer's question."
    )

    model_label = "KrishiJal Agronomic Expert Engine (Telemetry Grounded)"
    response_content = None

    # 1. Try Sarvam AI Chat Completions (sarvam-105b) when SARVAM_API_KEY is configured
    if is_sarvam_configured():
        try:
            response_content = generate_sarvam_chat_completion(
                system_prompt=system_prompt,
                context_prompt=context_prompt,
                target_lang=detected_lang,
            )
            model_label = f"Sarvam AI {settings.SARVAM_CHAT_MODEL}"
            grounding.explanation_provider = model_label
        except SarvamServiceError as exc:
            logger.warning("Sarvam Chat fallback triggered (%s): falling back cleanly", type(exc).__name__)
            response_content = None

    # 2. Fast deterministic agronomic engine or Ollama Llama 3.2 3B fallback
    use_fast_engine = getattr(settings, "AI_FAST_MODE", True)

    if not response_content and (use_fast_engine or intent not in ("GENERAL_AGRONOMY", "UNKNOWN")):
        response_content = generate_expert_agronomic_response(
            intent=intent,
            farmer=farmer,
            field=target_field,
            telemetry=telemetry,
            user_message=message,
            db=db,
            comparison_fields=comparison_fields,
            language=detected_lang,
        )
        model_label = "KrishiJal Agronomic Expert Engine (Telemetry Grounded)"
        grounding.explanation_provider = model_label

    if not response_content and check_ollama_status():
        lang_note = (
            "Respond entirely in Kannada (ಕನ್ನಡ)."
            if detected_lang == "kn"
            else "Respond entirely in Telugu (తెలుగు)."
            if detected_lang == "te"
            else "Respond entirely in Hindi (हिन्दी)."
            if detected_lang == "hi"
            else "Respond in English."
        )
        sys_p = f"{system_prompt}\nLANGUAGE INSTRUCTION: {lang_note}"
        response_content = _call_ollama_llm(context_prompt, sys_p)
        if response_content:
            model_label = f"Ollama {settings.OLLAMA_MODEL} (Fallback LLM)"
            grounding.explanation_provider = model_label

    # 3. Final guaranteed zero-hallucination fallback
    if not response_content:
        response_content = generate_expert_agronomic_response(
            intent=intent,
            farmer=farmer,
            field=target_field,
            telemetry=telemetry,
            user_message=message,
            db=db,
            comparison_fields=comparison_fields,
            language=detected_lang,
        )
        model_label = "KrishiJal Agronomic Expert Engine (Telemetry Grounded)"
        grounding.explanation_provider = model_label

    # 4. Deterministically enforce field-scoped stale/missing sensor warnings & ML header
    response_content = _ensure_deterministic_telemetry_warnings(
        response_content=response_content,
        target_field=target_field,
        telemetry=telemetry,
        ml_summary=ml_summary,
        intent=intent,
        lang=detected_lang,
        active_alerts_summary=grounding.active_alerts_summary,
        user_message=message,
    )

    # Persist assistant response (log only non-PII summary)
    assistant_msg = ChatMessage(
        farmer_id=farmer.farmer_id,
        session_id=session_id,
        role="assistant",
        content=response_content,
        model_used=model_label,
        context_summary=f"intent={intent}, lang={detected_lang}, field_id={grounding.field_id}, ml={ml_model_name}",
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return assistant_msg, grounding, model_label, detected_lang


def get_farmer_chat_history(
    db: Session,
    farmer_id: str,
    limit: int = 50,
    session_id: Optional[str] = None,
):
    """Retrieve chat history for the farmer ordered chronologically."""
    query = db.query(ChatMessage).filter(ChatMessage.farmer_id == farmer_id)
    if session_id:
        query = query.filter(ChatMessage.session_id == session_id)
    messages = (
        query
        .order_by(ChatMessage.created_at.asc())
        .limit(limit)
        .all()
    )
    return messages
