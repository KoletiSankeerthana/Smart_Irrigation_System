"""KrishiJal Multilingual Agronomic Engine (Telugu, Hindi, English)

Provides authentic agricultural localization for Indian farmers:
- Telugu (తెలుగు)
- Hindi (हिन्दी)
- English (en)

Strictly grounded in real IoT sensor telemetry, micro-weather forecasts, and verified crop science.
"""

import re
from typing import Dict, Any, List, Optional


def detect_message_language(text: str, user_preference: Optional[str] = None) -> str:
    """Detects language of input: 'te' (Telugu), 'hi' (Hindi), or 'en' (English).
    Prefers user_preference if set to 'te', 'hi', or 'en'.
    Otherwise auto-detects from script.
    """
    if user_preference in ("te", "hi", "en"):
        # If user explicitly chose a language and the text doesn't contradict with another Indic script
        if user_preference == "te" or re.search(r"[\u0C00-\u0C7F]", text):
            return "te"
        if user_preference == "hi" or re.search(r"[\u0900-\u097F]", text):
            return "hi"
        return "en"

    # Auto-detection from script
    if re.search(r"[\u0C00-\u0C7F]", text):
        return "te"
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"

    # Romanized / phonetic detection
    lower = text.lower()
    telugu_romanized = ["namaskaram", "polam", "neeru", "varsham", "vari", "panta", "panta polam", "kavali"]
    if any(w in lower for w in telugu_romanized):
        return "te"

    hindi_romanized = ["namaste", "kisan", "khet", "pani", "barish", "fasal", "sichai", "kitna"]
    if any(w in lower for w in hindi_romanized):
        return "hi"

    return "en"


def clean_markdown_for_speech(text: str) -> str:
    """Strips markdown syntax and code formatting to produce clean, natural spoken speech for TTS."""
    if not text:
        return ""
    # Remove markdown links [title](url) -> title
    clean = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", text)
    # Remove markdown table lines
    clean = re.sub(r"\|.*\|", "", clean)
    # Remove bold, italics, code markers, tildes
    clean = re.sub(r"[*_`~#]", "", clean)
    # Remove bullet markers like "- ", "* ", "1. "
    clean = re.sub(r"^\s*[-*•]\s+", "", clean, flags=re.MULTILINE)
    clean = re.sub(r"^\s*\d+\.\s+", "", clean, flags=re.MULTILINE)
    # Remove emojis that shouldn't be read out literally
    clean = re.sub(r"[\U00010000-\U0010ffff]", "", clean)
    # Normalize whitespace
    clean = re.sub(r"\n+", ". ", clean)
    clean = re.sub(r"\s+", " ", clean)
    return clean.strip()


def translate_crop_name(crop: str, lang: str) -> str:
    """Translates common Indian crop names into Telugu or Hindi."""
    c = (crop or "").strip().lower()
    if lang == "te":
        if "rice" in c or "paddy" in c or "basmati" in c:
            return "వరి"
        elif "wheat" in c:
            return "గోధుమ"
        elif "cotton" in c:
            return "పత్తి"
        elif "maize" in c or "corn" in c:
            return "మొక్కజొన్న"
        elif "tomato" in c:
            return "టమోటా"
        elif "sugarcane" in c:
            return "చెరకు"
        elif "chilli" in c or "chili" in c:
            return "మిరప"
        elif "groundnut" in c or "peanut" in c:
            return "వేరుశనగ"
        elif "onion" in c:
            return "ఉల్లిపాయ"
        return crop

    if lang == "hi":
        if "rice" in c or "paddy" in c or "basmati" in c:
            return "धान"
        elif "wheat" in c:
            return "गेहूँ"
        elif "cotton" in c:
            return "कपास"
        elif "maize" in c or "corn" in c:
            return "मक्का"
        elif "tomato" in c:
            return "टमाटर"
        elif "sugarcane" in c:
            return "गन्ना"
        elif "chilli" in c or "chili" in c:
            return "मिर्च"
        elif "groundnut" in c or "peanut" in c:
            return "मूंगफली"
        elif "onion" in c:
            return "प्याज"
        return crop

    return crop


def translate_growth_stage(stage: str, lang: str) -> str:
    """Translates crop growth stages into Telugu or Hindi."""
    s = (stage or "").strip().lower()
    if lang == "te":
        if "vegetative" in s:
            return "శాఖాభివృద్ధి దశ"
        elif "flowering" in s or "anthesis" in s:
            return "పూత దశ"
        elif "tillering" in s:
            return "పిలకల దశ"
        elif "yield" in s or "fruit" in s:
            return "కాత దశ"
        elif "maturity" in s or "ripening" in s:
            return "కోత / పరిపక్వత దశ"
        elif "seedling" in s or "nursery" in s:
            return "మొలక దశ"
        return stage

    if lang == "hi":
        if "vegetative" in s:
            return "वानस्पतिक वृद्धि अवस्था"
        elif "flowering" in s or "anthesis" in s:
            return "फूल आने की अवस्था"
        elif "tillering" in s:
            return "कल्ले निकलने की अवस्था"
        elif "yield" in s or "fruit" in s:
            return "फल विकास अवस्था"
        elif "maturity" in s or "ripening" in s:
            return "परिपक्वता अवस्था"
        elif "seedling" in s or "nursery" in s:
            return "अंकुरण अवस्था"
        return stage

    return stage


def translate_irrigation_method(method: str, lang: str) -> str:
    """Translates irrigation system type into Telugu or Hindi."""
    m = (method or "").strip().lower()
    if lang == "te":
        if "drip" in m:
            return "బిందు సేద్యం (డ్రిప్)"
        elif "sprinkler" in m:
            return "తుంపర సేద్యం (స్ప్రింక్లర్)"
        elif "furrow" in m or "wetting" in m or "flood" in m:
            return "కాలువ / తడి-ఆరి విధానం"
        return method

    if lang == "hi":
        if "drip" in m:
            return "टपक सिंचाई (ड्रिप)"
        elif "sprinkler" in m:
            return "फव्वारा सिंचाई (स्प्रिंकलर)"
        elif "furrow" in m or "wetting" in m or "flood" in m:
            return "नाली / क्यारी सिंचाई"
        return method

    return method


# ============================================================================
# Localized Responses for Key Agricultural Intents
# ============================================================================

def format_multilingual_list_fields(
    farmer_name: str,
    fields_data: List[Dict[str, Any]],
    total_acres: float,
    lang: str,
) -> str:
    """Formats list of registered fields in English, Telugu, or Hindi."""
    if not fields_data:
        if lang == "te":
            return "మీ ఖాతాలో ప్రస్తుతం ఎటువంటి నమోదైన పొలాలు లేవు. మీరు **పొలం నమోదు (Field Registration)** ట్యాబ్‌లో మీ పొలాలను నమోదు చేసుకోవచ్చు."
        elif lang == "hi":
            return "आपके खाते में वर्तमान में कोई पंजीकृत खेत नहीं है। आप **खेत पंजीकरण (Field Registration)** टैब में अपने खेतों को पंजीकृत कर सकते हैं।"
        return "You do not currently have any registered agricultural fields. You can register your fields in the **Field Registration** tab."

    if lang == "te":
        field_rows = []
        for idx, f in enumerate(fields_data, start=1):
            crop_te = translate_crop_name(f["crop_type"], "te")
            stage_te = translate_growth_stage(f["growth_stage"], "te")
            method_te = translate_irrigation_method(f["irrigation"], "te")
            status_te = "నీరు అవసరం" if f["status_key"] == "needs_water" else "అనుకూలమైనది (బాగుంది)" if f["status_key"] == "optimal" else "అధిక తేమ" if f["status_key"] == "saturated" else "సెన్సార్ పెండింగ్‌లో ఉంది"
            field_rows.append(
                f"{idx}. **{f['field_name']}** (`{f['field_id']}`)\n"
                f"   - **పంట:** {crop_te} ({f['crop_variety']}, దశ: {stage_te})\n"
                f"   - **విస్తీర్ణం & నేల:** {f['area_acres']} ఎకరాలు • {f['soil_type']} నేల\n"
                f"   - **ప్రస్తుత తేమ:** **{f['soil_moisture_str']}** (లక్ష్య పరిధి: {f['min_thresh']:.1f}%–{f['max_thresh']:.1f}% • *{status_te}*)\n"
                f"   - **నీటిపారుదల విధానం:** {method_te}"
            )
        return (
            f"### 🌾 నమోదైన పొలాల వివరాలు ({len(fields_data)} పొలాలు • {total_acres:.1f} మొత్తం ఎకరాలు)\n\n"
            f"రైతు **{farmer_name}** గారి ఖాతాలో నమోదైన పొలాలు:\n\n"
            + "\n\n".join(field_rows) + "\n\n"
            f"💡 *సూచన: 'ఏ పొలానికి నీరు ఎక్కువ అవసరం?' అని అడగండి లేదా 'ఈ రోజు నా వరి పొలానికి నీరు పెట్టాలా?' అని అడిగి సిఫార్సు పొందండి.*"
        )

    if lang == "hi":
        field_rows = []
        for idx, f in enumerate(fields_data, start=1):
            crop_hi = translate_crop_name(f["crop_type"], "hi")
            stage_hi = translate_growth_stage(f["growth_stage"], "hi")
            method_hi = translate_irrigation_method(f["irrigation"], "hi")
            status_hi = "सिंचाई आवश्यक" if f["status_key"] == "needs_water" else "अनुकूल (सही है)" if f["status_key"] == "optimal" else "अत्यधिक नमी" if f["status_key"] == "saturated" else "सेंसर प्रतीक्षारत"
            field_rows.append(
                f"{idx}. **{f['field_name']}** (`{f['field_id']}`)\n"
                f"   - **फसल:** {crop_hi} ({f['crop_variety']}, अवस्था: {stage_hi})\n"
                f"   - **क्षेत्रफल व मिट्टी:** {f['area_acres']} एकड़ • {f['soil_type']} मिट्टी\n"
                f"   - **वर्तमान नमी:** **{f['soil_moisture_str']}** (लक्ष्य: {f['min_thresh']:.1f}%–{f['max_thresh']:.1f}% • *{status_hi}*)\n"
                f"   - **सिंचाई प्रणाली:** {method_hi}"
            )
        return (
            f"### 🌾 पंजीकृत खेतों की सूची ({len(fields_data)} खेत • {total_acres:.1f} कुल एकड़)\n\n"
            f"किसान **{farmer_name}** जी के पंजीकृत खेतों की वर्तमान स्थिति:\n\n"
            + "\n\n".join(field_rows) + "\n\n"
            f"💡 *सुझाव: 'किस खेत को सबसे ज्यादा पानी चाहिए?' पूछें या 'क्या आज धान को पानी देना है?' पूछकर सलाह लें।*"
        )

    # Default English
    field_rows = []
    for idx, f in enumerate(fields_data, start=1):
        status_en = "Needs Irrigation" if f["status_key"] == "needs_water" else "Optimal" if f["status_key"] == "optimal" else "Saturated" if f["status_key"] == "saturated" else "Pending Sensor"
        field_rows.append(
            f"{idx}. **{f['field_name']}** (`{f['field_id']}`)\n"
            f"   - **Crop:** {f['crop_type']} ({f['crop_variety']}, Stage: {f['growth_stage']})\n"
            f"   - **Area & Soil:** {f['area_acres']} Acres • {f['soil_type']} soil\n"
            f"   - **Current Moisture:** **{f['soil_moisture_str']}** (Target: {f['min_thresh']:.1f}%–{f['max_thresh']:.1f}% • *{status_en}*)\n"
            f"   - **Irrigation System:** {f['irrigation']}"
        )
    return (
        f"### 🌾 Registered Farm Fields ({len(fields_data)} Fields • {total_acres:.1f} Total Acres)\n\n"
        f"Here are all active fields registered under your farmer account (**{farmer_name}**):\n\n"
        + "\n\n".join(field_rows) + "\n\n"
        f"💡 *Ask 'Which field needs water the most?' to compare deficits, or 'Does my {fields_data[0]['crop_type']} field need irrigation today?' for a recommendation.*"
    )


def format_multilingual_irrigation_recommendation(
    field_name: str,
    crop_type: str,
    growth_stage: str,
    soil_type: str,
    current_moisture: Optional[float],
    min_thresh: float,
    max_thresh: float,
    weather_cond: str,
    temperature: float,
    humidity: float,
    rain_probability: float,
    lang: str,
) -> str:
    """Generates an accurate, localized irrigation recommendation."""
    crop_localized = translate_crop_name(crop_type, lang)
    stage_localized = translate_growth_stage(growth_stage, lang)

    if current_moisture is None:
        if lang == "te":
            return (
                f"**పొలం:** {field_name} ({crop_localized}, {stage_localized})\n\n"
                f"**సిఫార్సు:** సెన్సార్ డేటా అందుబాటులో లేదు.\n\n"
                f"**వివరణ:** ఈ పొలానికి ఐఓటీ సెన్సార్ రీడింగ్‌లు ప్రస్తుతం రికార్డు కాలేదు. {crop_localized} కోసం అనుకూల తేమ పరిధి {min_thresh:.1f}%–{max_thresh:.1f}%.\n\n"
                f"**తదుపరి చర్య:** దయచేసి నేల తేమ సెన్సార్ కనెక్టివిటీని తనిఖీ చేయండి."
            )
        elif lang == "hi":
            return (
                f"**खेत:** {field_name} ({crop_localized}, {stage_localized})\n\n"
                f"**सिफ़ारिश:** सेंसर डेटा उपलब्ध नहीं है।\n\n"
                f"**विवरण:** इस खेत के लिए वर्तमान में सेंसर रीडिंग उपलब्ध नहीं है। {crop_localized} के लिए उपयुक्त नमी सीमा {min_thresh:.1f}%–{max_thresh:.1f}% है।\n\n"
                f"**अगला कदम:** कृपया सॉयल मॉइस्चर सेंसर कनेक्शन की जांच करें।"
            )
        return (
            f"**Field:** {field_name} ({crop_type}, {growth_stage})\n\n"
            f"**Recommendation:** Sensor Telemetry Unavailable.\n\n"
            f"**Explanation:** No live sensor readings recorded for this plot. Target moisture range is {min_thresh:.1f}%–{max_thresh:.1f}%.\n\n"
            f"**Next Step:** Check the IoT soil moisture sensor connectivity."
        )

    # Soil moisture states
    if current_moisture < min_thresh:
        # Water needed
        if rain_probability >= 55.0:
            if lang == "te":
                return (
                    f"**సిఫార్సు:** నీటిపారుదలని తాత్కాలికంగా వాయిదా వేయండి (వర్ష సూచన)\n\n"
                    f"**పొలం:** {field_name} ({crop_localized}, {stage_localized})\n\n"
                    f"**ప్రస్తుత పరిస్థితి:** నేల తేమ **{current_moisture:.1f}%** ఉంది (కనీస లక్ష్యం: {min_thresh:.1f}%). వాతావరణంలో వర్షం పడే అవకాశం **{rain_probability:.0f}%** ఉంది ({temperature:.1f}°C, తేమ: {humidity:.0f}%).\n\n"
                    f"**కారణం:** నేలలో తేమ తక్కువగా ఉన్నప్పటికీ, సమీపంలో వర్షం పడే అవకాశం ఎక్కువగా ఉంది. ఇప్పుడు నీరు పెడితే నీరు నిలిచిపోయి వేరుకు నష్టం కలుగుతుంది.\n\n"
                    f"**తదుపరి చర్య:** రాబోయే 12–24 గంటల వర్షం కోసం వేచి చూడండి. వర్షం పడకపోతేనే నీరు పెట్టండి."
                )
            elif lang == "hi":
                return (
                    f"**सिफ़ारिश:** सिंचाई को अस्थायी रूप से स्थगित करें (बारिश की संभावना)\n\n"
                    f"**खेत:** {field_name} ({crop_localized}, {stage_localized})\n\n"
                    f"**वर्तमान स्थिति:** मिट्टी की नमी **{current_moisture:.1f}%** है (न्यूनतम लक्ष्य: {min_thresh:.1f}%)। बारिश की संभावना **{rain_probability:.0f}%** है ({temperature:.1f}°C, आर्द्रता: {humidity:.0f}%)।\n\n"
                    f"**कारण:** नमी कम है लेकिन भारी बारिश की संभावना है। अभी पानी देने से जलभराव और खाद बहने का खतरा है।\n\n"
                    f"**अगला कदम:** अगले 12–24 घंटे मौसम पर नजर रखें। बारिश न होने पर ही सिंचाई शुरू करें।"
                )
            return (
                f"**Recommendation:** Defer Irrigation Temporarily (Rain Forecast)\n\n"
                f"**Field:** {field_name} ({crop_type}, {growth_stage})\n\n"
                f"**Current condition:** Soil moisture is low at **{current_moisture:.1f}%** (threshold: {min_thresh:.1f}%). Rain probability is **{rain_probability:.0f}%** ({weather_cond}, {temperature:.1f}°C).\n\n"
                f"**Reason:** Rain forecast will naturally recharge root zone hydration. Pre-emptive irrigation risks waterlogging.\n\n"
                f"**Next step:** Monitor weather over the next 12–24 hours before activating pumps."
            )
        else:
            if lang == "te":
                return (
                    f"**సిఫార్సు:** ఈ రోజు నీరు పెట్టడం తప్పనిసరి (నీటిపారుదల అవసరం)\n\n"
                    f"**పొలం:** {field_name} ({crop_localized}, {stage_localized})\n\n"
                    f"**ప్రస్తుత పరిస్థితి:** నేల తేమ **{current_moisture:.1f}%** కు పడిపోయింది (కనీస లక్ష్యం: {min_thresh:.1f}%–{max_thresh:.1f}%). వాతావరణం: {weather_cond}, {temperature:.1f}°C, వర్ష అవకాశం: {rain_probability:.0f}%.\n\n"
                    f"**కారణం:** నేల తేమ అనుమతించదగిన లోతు కంటే తగ్గింది. వేర్లకు నీరు అందకపోతే పంట ఎదుగుదల దెబ్బతింటుంది.\n\n"
                    f"**తదుపరి చర్య:** ఈ రోజు ఉదయం లేదా సాయంత్రం వేళల్లో డ్రిప్ లేదా స్ప్రింక్లర్ ద్వారా నీటిపారుదల ప్రారంభించండి."
                )
            elif lang == "hi":
                return (
                    f"**सिफ़ारिश:** आज सिंचाई की तुरंत आवश्यकता है\n\n"
                    f"**खेत:** {field_name} ({crop_localized}, {stage_localized})\n\n"
                    f"**वर्तमान स्थिति:** मिट्टी की नमी **{current_moisture:.1f}%** पर गिर चुकी है (लक्ष्य: {min_thresh:.1f}%–{max_thresh:.1f}%)। मौसम: {weather_cond}, {temperature:.1f}°C, बारिश की संभावना: {rain_probability:.0f}%।\n\n"
                    f"**कारण:** नमी का स्तर क्रांतिक बिंदु से नीचे है। फसल को जल तनाव (water stress) से बचाने के लिए पानी देना जरूरी है।\n\n"
                    f"**अगला कदम:** आज सुबह या शाम के समय ड्रिप अथवा स्प्रिंकलर से निर्धारित मात्रा में पानी दें।"
                )
            return (
                f"**Recommendation:** Irrigation Required Today\n\n"
                f"**Field:** {field_name} ({crop_type}, {growth_stage})\n\n"
                f"**Current condition:** Soil moisture is depleted at **{current_moisture:.1f}%** (target: {min_thresh:.1f}%–{max_thresh:.1f}%). Weather: {weather_cond}, {temperature:.1f}°C.\n\n"
                f"**Reason:** Available water capacity is below minimum threshold for {crop_type}. Moisture stress is beginning in the root zone.\n\n"
                f"**Next step:** Initiate scheduled irrigation pulse during early morning or evening hours."
            )

    elif current_moisture <= max_thresh:
        # Moisture optimal
        if lang == "te":
            return (
                f"**సిఫార్సు:** ఈ రోజు నీరు పెట్టవలసిన అవసరం లేదు (తేమ అనుకూలంగా ఉంది)\n\n"
                f"**పొలం:** {field_name} ({crop_localized}, {stage_localized})\n\n"
                f"**ప్రస్తుత పరిస్థితి:** నేల తేమ **{current_moisture:.1f}%** వద్ద సంపూర్ణ సమతుల్యతలో ఉంది (లక్ష్య పరిధి: {min_thresh:.1f}%–{max_thresh:.1f}%). వాతావరణం: {temperature:.1f}°C, తేమ: {humidity:.0f}%.\n\n"
                f"**కారణం:** {soil_type} నేలలో {crop_localized} పంట వేరు వ్యవస్థకు తగినంత హైడ్రేషన్ లభిస్తోంది. అదనపు నీరు అవసరం లేదు.\n\n"
                f"**తదుపరి చర్య:** నేటి నీటిపారుదలని నిలిపివేయండి. రాబోయే 24 గంటల తర్వాత సెన్సార్ రీడింగ్‌లను మళ్లీ సమీక్షించండి."
            )
        elif lang == "hi":
            return (
                f"**सिफ़ारिश:** आज सिंचाई की आवश्यकता नहीं है (नमी पर्याप्त है)\n\n"
                f"**खेत:** {field_name} ({crop_localized}, {stage_localized})\n\n"
                f"**वर्तमान स्थिति:** मिट्टी की नमी **{current_moisture:.1f}%** पर अनुकूल सीमा में है (लक्ष्य: {min_thresh:.1f}%–{max_thresh:.1f}%)। मौसम: {temperature:.1f}°C, आर्द्रता: {humidity:.0f}%।\n\n"
                f"**कारण:** {soil_type} मिट्टी में {crop_localized} फसल के लिए जड़ क्षेत्र में पर्याप्त पानी उपलब्ध है।\n\n"
                f"**अगला कदम:** आज पानी न दें। 24 घंटे बाद पुनः सेंसर डेटा की जांच करें।"
            )
        return (
            f"**Recommendation:** No Irrigation Needed Today\n\n"
            f"**Field:** {field_name} ({crop_type}, {growth_stage})\n\n"
            f"**Current condition:** Soil moisture is optimal at **{current_moisture:.1f}%** (target: {min_thresh:.1f}%–{max_thresh:.1f}%). Weather: {weather_cond}, {temperature:.1f}°C.\n\n"
            f"**Reason:** Root zone hydration is fully adequate for {crop_type} ({growth_stage}) in {soil_type} soil.\n\n"
            f"**Next step:** Hold off watering today. Re-evaluate sensor readings in 24 hours."
        )

    else:
        # Moisture saturated
        if lang == "te":
            return (
                f"**సిఫార్సు:** నీటిపారుదలని నివారించండి (నేలలో అధిక తేమ / సంతృప్త స్థితి)\n\n"
                f"**పొలం:** {field_name} ({crop_localized}, {stage_localized})\n\n"
                f"**ప్రస్తుత పరిస్థితి:** నేల తేమ **{current_moisture:.1f}%** ఉంది (గరిష్ట పరిమితి: {max_thresh:.1f}%).\n\n"
                f"**కారణం:** నేలలో అధిక నీరు చేరడం వల్ల వేర్లకు ఆక్సిజన్ అందక వేరు కుళ్ళు లేదా వ్యాధులు వచ్చే ప్రమాదం ఉంది.\n\n"
                f"**తదుపరి చర్య:** అదనపు నీరు బయటకు వెళ్ళేలా డ్రైనేజీ కాలువలను తనిఖీ చేయండి. నేల ఆరేవరకు నీరు పెట్టవద్దు."
            )
        elif lang == "hi":
            return (
                f"**सिफ़ारिश:** सिंचाई बिल्कुल न करें (मिट्टी में अत्यधिक नमी / संतृप्ति)\n\n"
                f"**खेत:** {field_name} ({crop_localized}, {stage_localized})\n\n"
                f"**वर्तमान स्थिति:** मिट्टी की नमी **{current_moisture:.1f}%** है (अधिकतम सीमा: {max_thresh:.1f}%)।\n\n"
                f"**कारण:** खेत में पानी अधिक होने से जड़ों में ऑक्सीजन की कमी हो सकती है।\n\n"
                f"**अगला कदम:** जल निकासी नालियों को साफ रखें और मिट्टी के सूखने तक सिंचाई न करें।"
            )
        return (
            f"**Recommendation:** Do Not Irrigate (Excess Moisture / Saturation)\n\n"
            f"**Field:** {field_name} ({crop_type}, {growth_stage})\n\n"
            f"**Current condition:** Soil moisture is saturated at **{current_moisture:.1f}%** (upper limit: {max_thresh:.1f}%).\n\n"
            f"**Reason:** Saturated conditions displace pore oxygen in the root zone.\n\n"
            f"**Next step:** Ensure drainage channels are clear and avoid all irrigation."
        )


def format_multilingual_field_comparison(
    fields_list: List[Dict[str, Any]],
    lang: str,
) -> str:
    """Formats multi-field priority comparison in Telugu, Hindi, or English."""
    if not fields_list:
        if lang == "te":
            return "పోల్చడానికి మీ ఖాతాలో పొలాలు ఏవీ నమోదు కాలేదు."
        elif lang == "hi":
            return "तुलना करने के लिए कोई खेत पंजीकृत नहीं है।"
        return "No fields registered to compare."

    valid = [f for f in fields_list if f["moisture"] is not None]
    valid.sort(key=lambda x: x["moisture"])
    lowest = valid[0] if valid else None

    if lang == "te":
        rows = ""
        for f in fields_list:
            c_te = translate_crop_name(f["crop"], "te")
            st_te = translate_growth_stage(f["stage"], "te")
            m_str = f"{f['moisture']:.1f}%" if f["moisture"] is not None else "సెన్సార్ లేదు"
            stat = "నీరు అవసరం (తక్కువ)" if f["moisture"] is not None and f["moisture"] < 35.0 else "అనుకూలమైనది" if f["moisture"] is not None and f["moisture"] <= 70.0 else "అధిక తేమ"
            rows += f"| {f['field_name']} | {c_te} ({st_te}) | {m_str} | {stat} |\n"

        urgent = f"**అత్యవసరమైన పొలం:** **{lowest['field_name']}** ({translate_crop_name(lowest['crop'], 'te')}) కు తక్షణ ప్రాధాన్యత ఇవ్వాలి. దీని నేల తేమ ప్రస్తుతం **{lowest['moisture']:.1f}%** గా ఉంది, ఇది మీ పొలాలన్నింటిలో అతి తక్కువ." if lowest else "దయచేసి సెన్సార్ డేటాను తనిఖీ చేయండి."
        return (
            f"### 📊 పొలాల నేల తేమ పోలిక\n\n"
            f"| పొలం పేరు | పంట & దశ | ప్రస్తుత తేమ | పరిస్థితి |\n"
            f"| :--- | :--- | :--- | :--- |\n"
            f"{rows}\n"
            f"{urgent}\n\n"
            f"**చర్య:** **{lowest['field_name'] if lowest else 'తక్కువ తేమ ఉన్న పొలానికి'}** ముందుగా నీరు పెట్టి, తేమ బాగున్న పొలాలను నిలిపివేయండి."
        )

    if lang == "hi":
        rows = ""
        for f in fields_list:
            c_hi = translate_crop_name(f["crop"], "hi")
            st_hi = translate_growth_stage(f["stage"], "hi")
            m_str = f"{f['moisture']:.1f}%" if f["moisture"] is not None else "डेटा नहीं"
            stat = "पानी चाहिए (कम)" if f["moisture"] is not None and f["moisture"] < 35.0 else "अनुकूल" if f["moisture"] is not None and f["moisture"] <= 70.0 else "अत्यधिक नमी"
            rows += f"| {f['field_name']} | {c_hi} ({st_hi}) | {m_str} | {stat} |\n"

        urgent = f"**प्राथमिकता वाला खेत:** **{lowest['field_name']}** ({translate_crop_name(lowest['crop'], 'hi')}) को सबसे पहले पानी चाहिए क्योंकि इसकी नमी **{lowest['moisture']:.1f}%** है, जो सबसे कम है।" if lowest else "सेंसर डेटा उपलब्ध नहीं है।"
        return (
            f"### 📊 खेतों में नमी की तुलना\n\n"
            f"| खेत का नाम | फसल व अवस्था | वर्तमान नमी | स्थिति |\n"
            f"| :--- | :--- | :--- | :--- |\n"
            f"{rows}\n"
            f"{urgent}\n\n"
            f"**कार्रवाई:** **{lowest['field_name'] if lowest else 'कम नमी वाले खेत'}** में पहले सिंचाई करें और बाकी खेतों में पानी बचाएं।"
        )

    # English
    rows = ""
    for f in fields_list:
        m_str = f"{f['moisture']:.1f}%" if f["moisture"] is not None else "No Sensor Data"
        stat = "Low / Deficit" if f["moisture"] is not None and f["moisture"] < 35.0 else "Optimal" if f["moisture"] is not None and f["moisture"] <= 70.0 else "Saturated"
        rows += f"| {f['field_name']} | {f['crop']} ({f['stage']}) | {m_str} | {stat} |\n"

    urgent = f"**Most urgent field:** **{lowest['field_name']}** ({lowest['crop']}) requires the most immediate attention because its soil moisture is currently at **{lowest['moisture']:.1f}%**, which is the lowest among your evaluated fields." if lowest else "Please connect sensors to evaluate moisture."
    return (
        f"### 📊 Field Moisture Comparison\n\n"
        f"| Field Name | Crop & Stage | Current Moisture | Status |\n"
        f"| :--- | :--- | :--- | :--- |\n"
        f"{rows}\n"
        f"{urgent}\n\n"
        f"**Action:** Prioritize irrigation for **{lowest['field_name'] if lowest else 'lowest plot'}** while holding irrigation on fields with adequate moisture."
    )


def format_multilingual_weather_query(
    loc: str,
    temp: float,
    humidity: float,
    rain_prob: float,
    wind: float,
    cond: str,
    lang: str,
) -> str:
    """Formats weather forecast in Telugu, Hindi, or English."""
    if lang == "te":
        rain_advice = (
            "వర్షం పడే అవకాశం చాలా ఎక్కువగా ఉంది (50%+)! నీటి నిల్వను నివారించడానికి నీటిపారుదలని నిలిపివేయండి."
            if rain_prob >= 50
            else "మితమైన వర్ష సూచన ఉంది. నీరు పెట్టే ముందు నేల తేమను పరిశీలించండి."
            if rain_prob >= 25
            else "వర్ష సూచన తక్కువగా ఉంది. నేల తేమ ఆధారంగా సాధారణ నీటిపారుదల కొనసాగించవచ్చు."
        )
        return (
            f"### 🌤️ వాతావరణ సమాచారం & సూచన ({loc})\n\n"
            f"- **వాతావరణ పరిస్థితి:** {cond}\n"
            f"- **ఉష్ణోగ్రత:** **{temp:.1f}°C**\n"
            f"- **గాలిలో తేమ (Humidity):** **{humidity:.0f}%**\n"
            f"- **వర్షం పడే అవకాశం:** **{rain_prob:.0f}%**\n"
            f"- **గాలి వేగం:** {wind:.1f} km/h\n\n"
            f"**వ్యవసాయ సూచన:** {rain_advice}"
        )

    if lang == "hi":
        rain_advice = (
            "भारी बारिश की संभावना है (50%+)! जलभराव से बचने के लिए सिंचाई रोक दें।"
            if rain_prob >= 50
            else "मध्यम बारिश की संभावना है। पानी देने से पहले मिट्टी की नमी देखें।"
            if rain_prob >= 25
            else "बारिश की संभावना कम है। सामान्य सिंचाई चक्र जारी रखें।"
        )
        return (
            f"### 🌤️ मौसम पूर्वानुमान व रिपोर्ट ({loc})\n\n"
            f"- **मौसम की स्थिति:** {cond}\n"
            f"- **तापमान:** **{temp:.1f}°C**\n"
            f"- **हवा में नमी:** **{humidity:.0f}%**\n"
            f"- **बारिश की संभावना:** **{rain_prob:.0f}%**\n"
            f"- **हवा की गति:** {wind:.1f} किमी/घंटा\n\n"
            f"**कृषि सलाह:** {rain_advice}"
        )

    # English
    rain_advice = (
        "High chance of rain! Postpone planned irrigation to prevent waterlogging."
        if rain_prob >= 50
        else "Moderate rain probability. Monitor sensors before starting irrigation cycles."
        if rain_prob >= 25
        else "Low rainfall probability. Normal evapotranspiration demand applies."
    )
    return (
        f"### 🌤️ Weather Forecast & Telemetry ({loc})\n\n"
        f"- **Condition:** {cond}\n"
        f"- **Temperature:** **{temp:.1f}°C**\n"
        f"- **Relative Humidity:** **{humidity:.0f}%**\n"
        f"- **Rainfall Probability:** **{rain_prob:.0f}%**\n"
        f"- **Wind Speed:** {wind:.1f} km/h\n\n"
        f"**Agronomic Impact:** {rain_advice}"
    )


def format_multilingual_schedule(
    schedules: List[Dict[str, Any]],
    lang: str,
) -> str:
    """Formats daily irrigation schedule in Telugu, Hindi, or English."""
    if not schedules:
        if lang == "te":
            return "షెడ్యూల్ చేయడానికి మీ ఖాతాలో పొలాలు లేవు."
        elif lang == "hi":
            return "शेड्यूल तैयार करने के लिए कोई खेत पंजीकृत नहीं है।"
        return "No fields registered to create an irrigation schedule."

    if lang == "te":
        items = []
        for s in schedules:
            crop_te = translate_crop_name(s["crop"], "te")
            stage_te = translate_growth_stage(s["stage"], "te")
            method_te = translate_irrigation_method(s["method"], "te")
            if s["action_needed"]:
                window = "ఉదయం 06:00 – 08:30 (తక్కువ భాష్పీభవన సమయం)"
                action = f"**ఈ రోజే షెడ్యూల్ చేయబడింది** ({s['volume']:,} లీటర్లు - {method_te} ద్వారా)"
            else:
                window = "స్టాండ్‌బై (ఈ రోజు నీరు అవసరం లేదు)"
                action = "నేలలో తేమ తగినంతగా ఉంది, వాల్వ్‌లు మూసివేయబడ్డాయి"

            items.append(
                f"- **{s['field_name']}** ({crop_te} • {stage_te})\n"
                f"  - **ప్రస్తుత తేమ:** {s['moisture']:.1f}% (కనీస పరిమితి: {s['threshold']:.1f}%)\n"
                f"  - **సమయం:** {window}\n"
                f"  - **చర్య:** {action}"
            )
        return (
            f"### ⏰ నేటి అనుకూలీకరించిన నీటిపారుదల షెడ్యూల్\n\n"
            f"రియల్-టైమ్ సెన్సార్ డేటా మరియు వాతావరణ సూచన ఆధారంగా రూపొందించబడింది:\n\n"
            + "\n\n".join(items) + "\n\n"
            f"📌 *గమనిక: రాబోయే 24 గంటల్లో వర్షం పడే అవకాశం 50% దాటితే నీటిపారుదల ఆటోమేటిక్‌గా వాయిదా వేయబడుతుంది.*"
        )

    if lang == "hi":
        items = []
        for s in schedules:
            crop_hi = translate_crop_name(s["crop"], "hi")
            stage_hi = translate_growth_stage(s["stage"], "hi")
            method_hi = translate_irrigation_method(s["method"], "hi")
            if s["action_needed"]:
                window = "सुबह 06:00 – 08:30 (कम वाष्पीकरण समय)"
                action = f"**आज निर्धारित है** ({s['volume']:,} लीटर - {method_hi} द्वारा)"
            else:
                window = "स्टैंडबाय (आज सिंचाई की जरूरत नहीं)"
                action = "नमी पर्याप्त है, वाल्व बंद हैं"

            items.append(
                f"- **{s['field_name']}** ({crop_hi} • {stage_hi})\n"
                f"  - **वर्तमान नमी:** {s['moisture']:.1f}% (न्यूनतम सीमा: {s['threshold']:.1f}%)\n"
                f"  - **समय:** {window}\n"
                f"  - **कार्रवाई:** {action}"
            )
        return (
            f"### ⏰ आज का अनुकूलित सिंचाई शेड्यूल\n\n"
            f"सेंसर डेटा और मौसम पूर्वानुमान पर आधारित दैनिक योजना:\n\n"
            + "\n\n".join(items) + "\n\n"
            f"📌 *नोट: बारिश की संभावना 50% से अधिक होने पर सिंचाई स्वतः टल जाती है।*"
        )

    # English
    items = []
    for s in schedules:
        if s["action_needed"]:
            window = "06:00 AM – 08:30 AM (Early Morning)"
            action = f"**Scheduled Today** ({s['volume']:,} Liters via {s['method']})"
        else:
            window = "Standby (No watering needed today)"
            action = "Moisture adequate, valves closed"

        items.append(
            f"- **{s['field_name']}** ({s['crop']} • {s['stage']})\n"
            f"  - **Current Moisture:** {s['moisture']:.1f}% (Threshold: {s['threshold']:.1f}%)\n"
            f"  - **Execution Window:** {window}\n"
            f"  - **Planned Action:** {action}"
        )
    return (
        f"### ⏰ Today's Optimized Irrigation Schedule\n\n"
        f"Based on real-time soil moisture telemetry and local weather forecast:\n\n"
        + "\n\n".join(items) + "\n\n"
        f"📌 *Note: Irrigation cycles are automatically deferred if upcoming rain probability exceeds 50%.*"
    )


def localize_agronomic_text_for_speech(text: str, target_lang: str) -> str:
    """Translates or adapts agricultural response text into genuine, clear spoken Telugu or Hindi
    if the incoming text is English, ensuring authentic native pronunciation from TTS.
    If the text is already in the target language script, it is preserved.
    """
    clean = clean_markdown_for_speech(text)
    if not clean:
        return ""

    target_lang = (target_lang or "en").lower().strip()
    if target_lang.startswith("te"):
        # Check if text already has significant Telugu characters
        if len(re.findall(r"[\u0C00-\u0C7F]", clean)) >= 5:
            # Clean up percentage and temperature symbols for smoother Telugu TTS
            clean = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"\1 శాతం", clean)
            clean = re.sub(r"(\d+(?:\.\d+)?)\s*°C", r"\1 డిగ్రీల సెల్సియస్", clean)
            return clean

        # Otherwise translate key English agronomic phrases into natural spoken Telugu
        spoken = clean
        # Recommendation types
        spoken = re.sub(r"(?i)Recommendation:\s*No Irrigation Needed Today", "సిఫార్సు: ఈ రోజు మీ పంట పొలానికి నీరు పెట్టవలసిన అవసరం లేదు, నేలలో తేమ తగినంతగా ఉంది.", spoken)
        spoken = re.sub(r"(?i)Recommendation:\s*Irrigation Required Today", "సిఫార్సు: ఈ రోజు మీ పంటకు నీరు పెట్టడం తప్పనిసరి, నేలలో తేమ తగ్గిపోయింది.", spoken)
        spoken = re.sub(r"(?i)Recommendation:\s*Defer Irrigation Temporarily[^\.]*", "సిఫార్సు: వర్ష సూచన ఉన్నందున నీటిపారుదలని తాత్కాలికంగా వాయిదా వేయండి.", spoken)

        # Field and Crop
        spoken = re.sub(r"(?i)Field:\s*Field\s*(\d+)\s*[-–]\s*Rice[^\.]*", r"పొలం: ఫీల్డ్ \1, వరి పంట.", spoken)
        spoken = re.sub(r"(?i)Field:\s*Field\s*(\d+)[^\.]*", r"పొలం: ఫీల్డ్ \1.", spoken)

        # Condition
        spoken = re.sub(r"(?i)Current condition:\s*Soil moisture is optimal at\s*(\d+(?:\.\d+)?)\s*%", r"ప్రస్తుత పరిస్థితి: నేల తేమ \1 శాతంతో అనుకూల పరిధిలో ఉంది.", spoken)
        spoken = re.sub(r"(?i)Soil moisture is optimal", "నేల తేమ అనుకూల పరిధిలో ఉంది", spoken)
        spoken = re.sub(r"(?i)Soil moisture is depleted", "నేల తేమ తగ్గిపోయింది", spoken)
        spoken = re.sub(r"(?i)rain probability", "వర్షం పడే అవకాశం", spoken)
        spoken = re.sub(r"(?i)relative humidity", "గాలిలో తేమ", spoken)

        # Reason & Next step
        spoken = re.sub(r"(?i)Reason:\s*Root zone hydration is fully adequate[^\.]*", "కారణం: నేలలో వేర్లకు అవసరమైన తేమ సరిపడా ఉంది.", spoken)
        spoken = re.sub(r"(?i)Reason:[^\.]*", "కారణం: నేల తేమ పంటకు అనుకూలంగా ఉంది.", spoken)
        spoken = re.sub(r"(?i)Next step:\s*Hold off watering today[^\.]*", "తదుపరి చర్య: ఈ రోజు నీరు పెట్టకండి, రేపు మళ్లీ సెన్సార్ రీడింగ్‌ను పరిశీలించండి.", spoken)
        spoken = re.sub(r"(?i)Next step:\s*Initiate scheduled irrigation pulse[^\.]*", "తదుపరి చర్య: ఈ రోజే డ్రిప్ లేదా స్ప్రింక్లర్ ద్వారా నీటిపారుదల ప్రారంభించండి.", spoken)

        # Standard numbers & units
        spoken = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"\1 శాతం", spoken)
        spoken = re.sub(r"(\d+(?:\.\d+)?)\s*°C", r"\1 డిగ్రీల సెల్సియస్", spoken)

        # If after translation it's still mostly English, provide a clean agronomic Telugu summary
        if len(re.findall(r"[\u0C00-\u0C7F]", spoken)) < 10:
            if "no irrigation" in clean.lower() or "optimal" in clean.lower():
                spoken = "క్రిషిజాల్ వ్యవసాయ నివేదిక: మీ పొలంలో నేల తేమ అనుకూలంగా ఉంది. ఈ రోజు నీరు పెట్టవలసిన అవసరం లేదు. వేర్లకు తగినంత నీరు అందుతోంది."
            elif "irrigation required" in clean.lower() or "depleted" in clean.lower() or "low" in clean.lower():
                spoken = "క్రిషిజాల్ వ్యవసాయ నివేదిక: మీ పొలంలో నేల తేమ తగ్గింది. ఈ రోజు నీరు పెట్టడం తప్పనిసరి. వెంటనే నీటిపారుదల ప్రారంభించండి."
            else:
                spoken = f"క్రిషిజాల్ వ్యవసాయ సహాయకుడు: {spoken}"
        return spoken

    if target_lang.startswith("hi"):
        # Check if text already has significant Devanagari characters
        if len(re.findall(r"[\u0900-\u097F]", clean)) >= 5:
            clean = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"\1 प्रतिशत", clean)
            clean = re.sub(r"(\d+(?:\.\d+)?)\s*°C", r"\1 डिग्री सेल्सियस", clean)
            return clean

        # Otherwise translate key English agronomic phrases into natural spoken Hindi
        spoken = clean
        spoken = re.sub(r"(?i)Recommendation:\s*No Irrigation Needed Today", "सिफ़ारिश: आज आपके खेत में पानी देने की आवश्यकता नहीं है, मिट्टी में नमी पर्याप्त है।", spoken)
        spoken = re.sub(r"(?i)Recommendation:\s*Irrigation Required Today", "सिफ़ारिश: आज खेत में पानी देना जरूरी है, मिट्टी में नमी कम है।", spoken)
        spoken = re.sub(r"(?i)Recommendation:\s*Defer Irrigation Temporarily[^\.]*", "सिफ़ारिश: बारिश की संभावना को देखते हुए सिंचाई को कुछ समय के लिए टाल दें।", spoken)

        spoken = re.sub(r"(?i)Field:\s*Field\s*(\d+)\s*[-–]\s*Rice[^\.]*", r"खेत: फील्ड \1, धान की फसल।", spoken)
        spoken = re.sub(r"(?i)Field:\s*Field\s*(\d+)[^\.]*", r"खेत: फील्ड \1।", spoken)

        spoken = re.sub(r"(?i)Current condition:\s*Soil moisture is optimal at\s*(\d+(?:\.\d+)?)\s*%", r"वर्तमान स्थिति: मिट्टी की नमी \1 प्रतिशत के साथ अनुकूल है।", spoken)
        spoken = re.sub(r"(?i)Soil moisture is optimal", "मिट्टी की नमी अनुकूल है", spoken)
        spoken = re.sub(r"(?i)Soil moisture is depleted", "मिट्टी की नमी कम हो गई है", spoken)
        spoken = re.sub(r"(?i)rain probability", "बारिश की संभावना", spoken)
        spoken = re.sub(r"(?i)relative humidity", "हवा में नमी", spoken)

        spoken = re.sub(r"(?i)Reason:\s*Root zone hydration is fully adequate[^\.]*", "कारण: मिट्टी में पर्याप्त नमी उपलब्ध है।", spoken)
        spoken = re.sub(r"(?i)Reason:[^\.]*", "कारण: मिट्टी की नमी फसल के लिए अनुकूल है।", spoken)
        spoken = re.sub(r"(?i)Next step:\s*Hold off watering today[^\.]*", "अगला कदम: आज पानी न दें, 24 घंटे बाद पुनः जांच करें।", spoken)
        spoken = re.sub(r"(?i)Next step:\s*Initiate scheduled irrigation pulse[^\.]*", "अगला कदम: आज सुबह या शाम ड्रिप अथवा स्प्रिंकलर द्वारा पानी दें।", spoken)

        spoken = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"\1 प्रतिशत", spoken)
        spoken = re.sub(r"(\d+(?:\.\d+)?)\s*°C", r"\1 डिग्री सेल्सियस", spoken)

        if len(re.findall(r"[\u0900-\u097F]", spoken)) < 10:
            if "no irrigation" in clean.lower() or "optimal" in clean.lower():
                spoken = "कृषि-जल रिपोर्ट: आपके खेत में मिट्टी की नमी अनुकूल स्तर पर है। आज सिंचाई की आवश्यकता नहीं है।"
            elif "irrigation required" in clean.lower() or "depleted" in clean.lower() or "low" in clean.lower():
                spoken = "कृषि-जल रिपोर्ट: आपके खेत में नमी की कमी है। आज सिंचाई करना आवश्यक है।"
            else:
                spoken = f"कृषि-जल सहायक: {spoken}"
        return spoken

    # For English:
    clean = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"\1 percent", clean)
    clean = re.sub(r"(\d+(?:\.\d+)?)\s*°C", r"\1 degrees celsius", clean)
    return clean

