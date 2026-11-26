"""KrishiJal Agronomic Knowledge Base & Telemetry Rules Engine

Provides scientifically verified agricultural thresholds, crop growth stages,
water requirements, and irrigation management guidelines tailored for Indian agro-climatic zones.
"""

import re
from typing import Dict, Any, Optional, List

CROP_ALIASES: Dict[str, List[str]] = {
    "rice": [
        "rice", "paddy", "paddy rice", "basmati", "basmati rice",
        "dhaan", "chawal", "oryza", "sona masoori", "indica", "japonica",
        "వరి", "వరి పంట", "వరి చేను", "వరిపొలం", "ధాన్యం", "धान", "चावल", "बासमती"
    ],
    "wheat": [
        "wheat", "sharbati", "sharbati wheat", "durum", "lokwan",
        "gehu", "kanak", "gothumai", "triticum", "atta",
        "గోధుమ", "గోధుమలు", "గోధుమ పంట", "గోధుమ పొలం", "गेहूँ", "गेहूं", "शरबती"
    ],
    "maize": [
        "maize", "corn", "sweet corn", "field corn", "makka",
        "zea", "maize / corn", "maize/corn", "makai",
        "మొక్కజొన్న", "జొన్న", "మొక్కజొన్న పంట", "మక్క", "मक्का", "भुट्टा", "मकई"
    ],
    "cotton": [
        "cotton", "bt cotton", "kapas", "gossypium", "bollgard",
        "hybrid cotton", "raw cotton",
        "పత్తి", "పత్తి పంట", "పత్తి చేను", "కపాస్", "कपास", "कपास की फसल", "रुई", "बीटी कपास"
    ],
    "sugarcane": [
        "sugarcane", "ganna", "cane", "sugar cane", "saccharum",
        "చెరకు", "చెరకు తోట", "గన్న", "गन्ना", "ईख"
    ],
    "tomato": [
        "tomato", "tamatar", "solanum",
        "టమోటా", "టమాటా", "టమాటో", "టమోటా తోట", "टमाटर"
    ],
    "potato": [
        "potato", "aloo",
        "బంగాళాదుంప", "ఆలూ", "आलू"
    ],
    "groundnut": [
        "groundnut", "peanut", "moongphali",
        "వేరుశనగ", "పల్లీలు", "పల్లీ", "मूंगफली"
    ],
    "soybean": [
        "soybean", "soyabean", "soya",
        "సోయాబీన్", "సోయా", "सोयाबीन"
    ],
    "chickpea": [
        "chickpea", "gram", "chana", "bengal gram",
        "శనగలు", "శనగ", "చన", "चना", "छोले"
    ],
    "onion": [
        "onion", "pyaz", "kanda",
        "ఉల్లిపాయ", "ఉల్లి", "ఉల్లిగడ్డ", "प्याज", "कांदा"
    ],
    "chilli": [
        "chilli", "chili", "mirch", "capsicum",
        "మిరప", "మిర్చి", "మిరపకాయ", "మిరప తోట", "मिर्च", "हरी मिर्च"
    ],
    "mustard": [
        "mustard", "sarson", "rai",
        "ఆవాలు", "ఆవ", "सरसों", "राई"
    ],
}

# Crop Soil Moisture Guidelines (% Field Capacity / Available Soil Moisture)
CROP_MOISTURE_PROFILES: Dict[str, Dict[str, Any]] = {
    "rice": {
        "standard_name": "Paddy / Rice",
        "soil_pref": ["Clay", "Clay Loam", "Alluvial"],
        "stages": {
            "nursery / seedling": {"min": 70.0, "opt_min": 75.0, "opt_max": 90.0, "max": 95.0, "critical": True},
            "vegetative": {"min": 55.0, "opt_min": 65.0, "opt_max": 80.0, "max": 90.0, "critical": False},
            "tillering": {"min": 60.0, "opt_min": 70.0, "opt_max": 85.0, "max": 90.0, "critical": True},
            "panicle initiation / flowering": {"min": 65.0, "opt_min": 75.0, "opt_max": 85.0, "max": 90.0, "critical": True},
            "grain filling": {"min": 55.0, "opt_min": 65.0, "opt_max": 75.0, "max": 85.0, "critical": True},
            "maturity / ripening": {"min": 35.0, "opt_min": 40.0, "opt_max": 55.0, "max": 70.0, "critical": False},
        },
        "default_threshold": {"min": 55.0, "opt_min": 65.0, "opt_max": 80.0, "max": 90.0},
        "notes": "Lowland rice thrives under high soil moisture; maintain shallow standing water (2-5 cm) or saturation during tillering and flowering. Drain 10-14 days prior to harvest."
    },
    "wheat": {
        "standard_name": "Wheat",
        "soil_pref": ["Loam", "Clay Loam", "Sandy Loam"],
        "stages": {
            "crown root initiation (cri)": {"min": 40.0, "opt_min": 50.0, "opt_max": 65.0, "max": 75.0, "critical": True},
            "tillering": {"min": 35.0, "opt_min": 45.0, "opt_max": 60.0, "max": 70.0, "critical": False},
            "jointing": {"min": 38.0, "opt_min": 48.0, "opt_max": 62.0, "max": 72.0, "critical": True},
            "flowering / anthesis": {"min": 42.0, "opt_min": 52.0, "opt_max": 65.0, "max": 75.0, "critical": True},
            "milking / dough": {"min": 35.0, "opt_min": 45.0, "opt_max": 58.0, "max": 68.0, "critical": True},
            "maturity": {"min": 25.0, "opt_min": 30.0, "opt_max": 45.0, "max": 55.0, "critical": False},
        },
        "default_threshold": {"min": 35.0, "opt_min": 45.0, "opt_max": 65.0, "max": 75.0},
        "notes": "Crown Root Initiation (21-25 DAS) and flowering are the most critical irrigation stages. Water stress during anthesis sharply reduces grain number."
    },
    "maize": {
        "standard_name": "Maize / Corn",
        "soil_pref": ["Loam", "Sandy Loam", "Black Soil"],
        "stages": {
            "seedling / vegetative": {"min": 32.0, "opt_min": 42.0, "opt_max": 60.0, "max": 70.0, "critical": False},
            "knee-high": {"min": 35.0, "opt_min": 45.0, "opt_max": 62.0, "max": 72.0, "critical": False},
            "tasseling / silking / flowering": {"min": 45.0, "opt_min": 55.0, "opt_max": 70.0, "max": 80.0, "critical": True},
            "grain filling": {"min": 38.0, "opt_min": 48.0, "opt_max": 62.0, "max": 72.0, "critical": True},
            "maturity": {"min": 25.0, "opt_min": 30.0, "opt_max": 45.0, "max": 55.0, "critical": False},
        },
        "default_threshold": {"min": 35.0, "opt_min": 45.0, "opt_max": 65.0, "max": 75.0},
        "notes": "Moisture stress between tasseling and silking delays silk emergence and causes drastic yield losses due to poor kernel set."
    },
    "cotton": {
        "standard_name": "Cotton",
        "soil_pref": ["Black Soil", "Black Cotton Soil", "Deep Loam"],
        "stages": {
            "seedling": {"min": 30.0, "opt_min": 38.0, "opt_max": 52.0, "max": 65.0, "critical": False},
            "vegetative / squaring": {"min": 32.0, "opt_min": 40.0, "opt_max": 58.0, "max": 68.0, "critical": False},
            "flowering & boll formation": {"min": 40.0, "opt_min": 50.0, "opt_max": 65.0, "max": 75.0, "critical": True},
            "boll development": {"min": 38.0, "opt_min": 45.0, "opt_max": 60.0, "max": 70.0, "critical": True},
            "boll opening / maturity": {"min": 25.0, "opt_min": 30.0, "opt_max": 42.0, "max": 55.0, "critical": False},
        },
        "default_threshold": {"min": 32.0, "opt_min": 42.0, "opt_max": 60.0, "max": 70.0},
        "notes": "Cotton is sensitive to waterlogging. Excessive irrigation during vegetative stage leads to rank vegetative growth at the expense of bolls."
    },
    "sugarcane": {
        "standard_name": "Sugarcane",
        "soil_pref": ["Loam", "Clay Loam", "Alluvial"],
        "stages": {
            "germination": {"min": 45.0, "opt_min": 55.0, "opt_max": 70.0, "max": 80.0, "critical": True},
            "tillering / formative": {"min": 48.0, "opt_min": 60.0, "opt_max": 75.0, "max": 85.0, "critical": True},
            "grand growth": {"min": 50.0, "opt_min": 62.0, "opt_max": 78.0, "max": 85.0, "critical": True},
            "ripening": {"min": 35.0, "opt_min": 40.0, "opt_max": 55.0, "max": 65.0, "critical": False},
        },
        "default_threshold": {"min": 45.0, "opt_min": 55.0, "opt_max": 75.0, "max": 85.0},
        "notes": "Formative and grand growth phases account for 70% of total water consumption. Stop irrigation 2-3 weeks before harvest to concentrate sucrose."
    }
}


def normalize_crop_name(text: Optional[str]) -> Optional[str]:
    """Normalize any crop text (from database or user input) to its canonical crop key.
    
    Examples:
        'Paddy / Rice' -> 'rice'
        'Bt Cotton' -> 'cotton'
        'Sharbati Wheat' -> 'wheat'
        'Corn' -> 'maize'
        'Basmati 1121' -> 'rice'
    """
    if not text:
        return None
    cleaned = re.sub(r"[^a-zA-Z0-9\s/]", " ", text.lower()).strip()
    if not cleaned:
        return None

    # Exact key match
    if cleaned in CROP_ALIASES:
        return cleaned

    # Check aliases from longest to shortest
    for crop_key, aliases in CROP_ALIASES.items():
        sorted_aliases = sorted(aliases, key=len, reverse=True)
        for alias in sorted_aliases:
            pattern = r"(?:^|\s|\/)" + re.escape(alias) + r"(?:$|\s|\/)"
            if re.search(pattern, cleaned):
                return crop_key

    return None


def detect_mentioned_crops(text: str) -> List[str]:
    """Identify all canonical crop names mentioned in user text or query.
    
    Supports multi-crop detection, e.g. 'Compare my rice and wheat fields' -> ['rice', 'wheat'].
    """
    if not text:
        return []
    cleaned = re.sub(r"[^a-zA-Z0-9\s/]", " ", text.lower()).strip()
    detected: List[str] = []

    for crop_key, aliases in CROP_ALIASES.items():
        sorted_aliases = sorted(aliases, key=len, reverse=True)
        for alias in sorted_aliases:
            pattern = r"\b" + re.escape(alias) + r"\b"
            if re.search(pattern, cleaned):
                if crop_key not in detected:
                    detected.append(crop_key)
                break

    return detected


def detect_mentioned_crop(text: str) -> Optional[str]:
    """Detect single crop mentioned in user question (backwards compatibility)."""
    crops = detect_mentioned_crops(text)
    return crops[0] if crops else None


def clean_field_name_for_matching(name: str) -> str:
    """Removes trailing generated hex IDs like '2d4562', 'a173bd', punctuation, etc.
    
    Example:
        'Alpha Rice Field 2d4562' -> 'alpha rice field'
        'Beta Wheat Field a173bd' -> 'beta wheat field'
    """
    cleaned = re.sub(r"\s+[0-9a-f]{6,8}$", "", name.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"[–—\-]+", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip().lower()


def find_matching_crop_profile(crop_text: str) -> Optional[Dict[str, Any]]:
    """Match crop name from user text or database record."""
    canonical = normalize_crop_name(crop_text)
    if canonical:
        return CROP_MOISTURE_PROFILES.get(canonical)
    return None


def get_stage_thresholds(crop_name: str, growth_stage: Optional[str]) -> Dict[str, float]:
    """Retrieve optimal moisture range based on crop and growth stage."""
    profile = find_matching_crop_profile(crop_name)
    if not profile:
        return {"min": 35.0, "opt_min": 45.0, "opt_max": 65.0, "max": 75.0}

    stages = profile.get("stages", {})
    if growth_stage:
        gs_lower = growth_stage.lower().strip()
        for stage_key, thresholds in stages.items():
            if any(part in gs_lower for part in stage_key.split("/")):
                return thresholds
            if gs_lower in stage_key:
                return thresholds

    return profile.get("default_threshold", {"min": 35.0, "opt_min": 45.0, "opt_max": 65.0, "max": 75.0})
