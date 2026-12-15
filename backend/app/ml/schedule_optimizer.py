"""KrishiJal Agronomic Schedule Optimizer (Stage 14).

Combines actual persisted telemetry, per-field moisture thresholds, crop-specific
ETc water-balance calculations, weather forecast checks, irrigation history, and
validated ML predictions into explainable, localized irrigation schedules.
"""
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple
import math

from app.services.threshold_utils import resolve_field_thresholds
from app.ml.feature_engineering import calculate_water_deficit_volume


# Standard pump discharge rates and application efficiency by irrigation method.
IRRIGATION_SYSTEM_FLOW_RATES: Dict[str, Dict[str, Any]] = {
    "drip": {
        "liters_per_hour_acre": 7500.0,
        "efficiency": 0.90,
        "method_name": "Precision Drip Irrigation",
    },
    "sprinkler": {
        "liters_per_hour_acre": 14000.0,
        "efficiency": 0.78,
        "method_name": "Micro-Sprinkler Overhead",
    },
    "furrow": {
        "liters_per_hour_acre": 25000.0,
        "efficiency": 0.65,
        "method_name": "Controlled Furrow / Basin",
    },
    "flood": {
        "liters_per_hour_acre": 25000.0,
        "efficiency": 0.55,
        "method_name": "Flood / Basin",
    },
    "subsurface": {
        "liters_per_hour_acre": 7000.0,
        "efficiency": 0.92,
        "method_name": "Subsurface Drip Irrigation",
    },
    "default": {
        "liters_per_hour_acre": 8000.0,
        "efficiency": 0.85,
        "method_name": "Drip Irrigation System",
    },
}

ACTION_DESCRIPTIONS_I18N: Dict[str, Dict[str, str]] = {
    "SCHEDULED_TODAY": {
        "en": "Irrigation Recommended",
        "hi": "सिंचाई की सिफारिश की गई",
        "kn": "ನೀರಾವರಿ ಶಿಫಾರಸು ಮಾಡಲಾಗಿದೆ",
    },
    "POSTPONED_RAIN_EXPECTED": {
        "en": "Postponed – Rain Expected",
        "hi": "स्थगित – वर्षा की संभावना",
        "kn": "ಮುಂದೂಡಲಾಗಿದೆ – ಮಳೆ ನಿರೀಕ್ಷಿತ",
    },
    "MAINTAIN_CURRENT_SCHEDULE": {
        "en": "Irrigation Not Required",
        "hi": "सिंचाई की आवश्यकता नहीं",
        "kn": "ನೀರಾವರಿ ಅಗತ್ಯವಿಲ್ಲ",
    },
    "VERIFY_STALE_SENSOR": {
        "en": "Stale Sensor – Verify Before Irrigating",
        "hi": "पुराना सेंसर डेटा – सिंचाई से पहले जांचें",
        "kn": "ಹಳೆಯ ಸೆನ್ಸರ್ ಡೇಟಾ – ನೀರಾವರಿ ಮೊದಲು ಪರಿಶೀಲಿಸಿ",
    },
    "INSUFFICIENT_DATA": {
        "en": "Insufficient Field Data",
        "hi": "अपर्याप्त खेत डेटा",
        "kn": "ಸಾಕಷ್ಟು ಕ್ಷೇತ್ರ ಡೇಟಾ ಇಲ್ಲ",
    },
    "VALVE_RUNNING": {
        "en": "Active Irrigation Running",
        "hi": "सिंचाई वॉल्व चालू है",
        "kn": "ನೀರಾವರಿ ವಾಲ್ವ್ ಚಾಲನೆಯಲ್ಲಿದೆ",
    },
    "DUPLICATE_PREVENTED_RECENT_IRRIGATION": {
        "en": "Recently Irrigated – Cycle Deferred",
        "hi": "हाल ही में सिंचित – चक्र स्थगित",
        "kn": "ಇತ್ತೀಚೆಗೆ ನೀರಾವರಿ ಮಾಡಲಾಗಿದೆ – ಮುಂದೂಡಲಾಗಿದೆ",
    },
}


def _resolve_irrigation_system(crop: str, irrigation_type: Optional[str]) -> Dict[str, Any]:
    irr_low = (irrigation_type or "").lower()
    for key in ("subsurface", "drip", "sprinkler", "furrow", "flood"):
        if key in irr_low:
            return IRRIGATION_SYSTEM_FLOW_RATES[key]
    c_low = (crop or "").lower()
    if "rice" in c_low or "paddy" in c_low:
        return IRRIGATION_SYSTEM_FLOW_RATES["furrow"]
    if "wheat" in c_low:
        return IRRIGATION_SYSTEM_FLOW_RATES["sprinkler"]
    return IRRIGATION_SYSTEM_FLOW_RATES["drip"]


def calculate_agronomic_requirement(
    soil_moisture_pct: Optional[float],
    crop_type: Optional[str],
    growth_stage: Optional[str],
    soil_type: Optional[str],
    area_acres: float,
    min_threshold_pct: float,
    max_threshold_pct: float,
    etc_mm: Optional[float],
    expected_precipitation_mm: Optional[float],
    irrigation_efficiency: float,
    has_weather_data: bool,
) -> Dict[str, Optional[float]]:
    """Calculate crop water requirement from soil deficit, ETc, effective rain, and efficiency.

    Returns explicit None values when required agronomic inputs are unavailable.
    """
    if soil_moisture_pct is None or not crop_type or area_acres <= 0.0:
        return {
            "estimated_requirement_liters": None,
            "net_etc_demand_mm": None,
            "effective_rainfall_mm": None,
            "optimal_target_pct": round((min_threshold_pct + max_threshold_pct) / 2.0, 1),
        }

    eff = max(0.45, min(0.98, float(irrigation_efficiency or 0.85)))
    optimal_target = round(min_threshold_pct + (max_threshold_pct - min_threshold_pct) * 0.45, 1)
    eff_rain = (
        round(max(0.0, float(expected_precipitation_mm or 0.0)) * 0.70, 2)
        if has_weather_data
        else 0.0
    )
    net_etc = round(max(0.0, float(etc_mm or 0.0) - eff_rain), 2) if etc_mm is not None else None

    if soil_moisture_pct >= optimal_target:
        return {
            "estimated_requirement_liters": 0.0,
            "net_etc_demand_mm": net_etc,
            "effective_rainfall_mm": eff_rain if has_weather_data else None,
            "optimal_target_pct": optimal_target,
        }

    _, base_deficit_liters = calculate_water_deficit_volume(
        field_area_acres=area_acres,
        current_moisture_pct=float(soil_moisture_pct),
        soil_type=soil_type or "Loam",
        crop_name=crop_type,
    )
    etc_addition_liters = (net_etc * 4046.86 * area_acres) if (net_etc and net_etc > 0) else 0.0
    net_liters = max(float(base_deficit_liters), float(base_deficit_liters) * 0.75 + etc_addition_liters)
    gross_liters = round(net_liters / eff, 0)
    return {
        "estimated_requirement_liters": gross_liters,
        "net_etc_demand_mm": net_etc,
        "effective_rainfall_mm": eff_rain if has_weather_data else None,
        "optimal_target_pct": optimal_target,
    }


def _select_validated_volume(
    estimated_liters: Optional[float],
    ml_predicted_liters: Optional[float],
    ml_available: bool,
) -> Tuple[Optional[float], str]:
    """Select validated volume without blindly averaging ML and agronomic calculations."""
    if estimated_liters is None:
        return (None, "Agronomic inputs incomplete; volume unavailable.")
    if ml_available and ml_predicted_liters is not None and math.isfinite(ml_predicted_liters) and ml_predicted_liters > 0:
        if estimated_liters <= 0:
            return (round(float(ml_predicted_liters), 0), "ml_model")
        ratio = float(ml_predicted_liters) / max(1.0, float(estimated_liters))
        if 0.35 <= ratio <= 2.5:
            return (round(float(ml_predicted_liters), 0), "ml_validated_by_agronomy")
        return (round(float(estimated_liters), 0), "agronomic_bounds_fallback")
    return (round(float(estimated_liters), 0), "agronomic_rule_fallback")


def _build_i18n_explanations(
    action: str,
    field_name: str,
    crop: str,
    stage: str,
    sm_pct: Optional[float],
    min_thr: float,
    max_thr: float,
    volume_liters: Optional[float],
    duration_minutes: int,
    method_name: str,
    rain_prob: Optional[float],
    expected_precip_mm: Optional[float],
    age_hours: Optional[float],
    insufficient_reasons: List[str],
    has_weather_data: bool,
) -> Dict[str, str]:
    """Build deterministic EN/HI/KN explanations strictly from observed field telemetry."""
    sm_txt = f"{sm_pct:.1f}%" if sm_pct is not None else "N/A"
    vol_txt = f"{volume_liters:,.0f} L" if volume_liters is not None else "N/A"
    weather_note_en = "" if has_weather_data else " (Weather forecast unavailable)"
    weather_note_hi = "" if has_weather_data else " (मौसम पूर्वानुमान उपलब्ध नहीं)"
    weather_note_kn = "" if has_weather_data else " (ಹವಾಮಾನ ಮುನ್ಸೂಚನೆ ಲಭ್ಯವಿಲ್ಲ)"

    if action == "INSUFFICIENT_DATA":
        reasons_str = ", ".join(insufficient_reasons) if insufficient_reasons else "missing sensor/crop data"
        return {
            "en": f"Cannot recommend irrigation for {field_name}: {reasons_str}. Collect valid field telemetry first.",
            "hi": f"{field_name} के लिए सिंचाई की सिफारिश नहीं की जा सकती: {reasons_str}। पहले वैध सेंसर डेटा दर्ज करें।",
            "kn": f"{field_name} ಗೆ ನೀರಾವರಿ ಶಿಫಾರಸು ಮಾಡಲು ಸಾಧ್ಯವಿಲ್ಲ: {reasons_str}. ಮೊದಲು ಮಾನ್ಯ ಕ್ಷೇತ್ರ ಡೇಟಾ ಸಂಗ್ರಹಿಸಿ.",
        }
    if action == "VERIFY_STALE_SENSOR":
        age_txt = f"{age_hours:.1f}h" if age_hours is not None else ">6h"
        return {
            "en": f"Last soil moisture for {field_name} was {sm_txt} ({age_txt} ago, stale). Verify sensor connectivity before irrigating.",
            "hi": f"{field_name} की अंतिम मिट्टी नमी {sm_txt} ({age_txt} पहले, पुराना डेटा) थी। सिंचाई से पहले सेंसर जांचें।",
            "kn": f"{field_name} ನ ಕೊನೆಯ ಮಣ್ಣಿನ ತೇವಾಂಶ {sm_txt} ({age_txt} ಹಿಂದೆ, ಹಳೆಯದು). ನೀರಾವರಿ ಮೊದಲು ಸೆನ್ಸರ್ ಪರಿಶೀಲಿಸಿ.",
        }
    if action == "VALVE_RUNNING":
        return {
            "en": f"Irrigation cycle is currently active for {field_name} (moisture {sm_txt}). Stop pump once target {min_thr:.0f}%–{max_thr:.0f}% is reached.",
            "hi": f"{field_name} में सिंचाई चक्र अभी चल रहा है (नमी {sm_txt})। लक्ष्य {min_thr:.0f}%–{max_thr:.0f}% पूरा होने पर पंप बंद करें।",
            "kn": f"{field_name} ನಲ್ಲಿ ನೀರಾವರಿ ಪ್ರಸ್ತುತ ಚಾಲನೆಯಲ್ಲಿದೆ (ತೇವಾಂಶ {sm_txt}). ಗುರಿ {min_thr:.0f}%–{max_thr:.0f}% ತಲುಪಿದಾಗ ಪಂಪ್ ನಿಲ್ಲಿಸಿ.",
        }
    if action == "DUPLICATE_PREVENTED_RECENT_IRRIGATION":
        return {
            "en": f"{field_name} was recently irrigated within 6 hours (moisture {sm_txt}). Duplicate cycle blocked to prevent waterlogging.",
            "hi": f"{field_name} में पिछले 6 घंटों में सिंचाई हो चुकी है (नमी {sm_txt})। जलभराव रोकने के लिए दोहरा चक्र रोका गया।",
            "kn": f"{field_name} ಗೆ ಕಳೆದ 6 ಗಂಟೆಗಳಲ್ಲಿ ನೀರಾವರಿ ಮಾಡಲಾಗಿದೆ (ತೇವಾಂಶ {sm_txt}). ಹೆಚ್ಚುವರಿ ನೀರನ್ನು ತಡೆಯಲು ಚಕ್ರ ಮುಂದೂಡಲಾಗಿದೆ.",
        }
    if action == "POSTPONED_RAIN_EXPECTED":
        rp = f"{rain_prob:.0f}%" if rain_prob is not None else "N/A"
        mm = f"{expected_precip_mm:.1f} mm" if expected_precip_mm is not None else "N/A"
        return {
            "en": f"Rain forecast for {field_name} ({rp} chance, {mm}). Postponing irrigation (moisture {sm_txt}) to conserve water.",
            "hi": f"{field_name} में वर्षा की संभावना ({rp}, {mm})। पानी बचाने के लिए सिंचाई स्थगित की गई (नमी {sm_txt})।",
            "kn": f"{field_name} ನಲ್ಲಿ ಮಳೆ ಮುನ್ಸೂಚನೆ ({rp}, {mm}). ನೀರು ಉಳಿಸಲು ನೀರಾವರಿ ಮುಂದೂಡಲಾಗಿದೆ (ತೇವಾಂಶ {sm_txt}).",
        }
    if action == "MAINTAIN_CURRENT_SCHEDULE":
        if sm_pct is not None and sm_pct >= max_thr:
            return {
                "en": f"Soil moisture at {sm_txt} exceeds upper limit {max_thr:.0f}% for {crop}. Irrigation withheld to prevent overwatering.{weather_note_en}",
                "hi": f"{crop} के लिए मिट्टी नमी {sm_txt} अधिकतम सीमा {max_thr:.0f}% से अधिक है। अधिक सिंचाई रोकने हेतु पानी रोका गया।{weather_note_hi}",
                "kn": f"{crop} ಗೆ ಮಣ್ಣಿನ ತೇವಾಂಶ {sm_txt} ಗರಿಷ್ಠ ಮಿತಿ {max_thr:.0f}% ಮೀರಿದೆ. ಅತಿಯಾದ ನೀರಾವರಿ ತಡೆಯಲು ನೀರು ನಿಲ್ಲಿಸಲಾಗಿದೆ.{weather_note_kn}",
            }
        return {
            "en": f"Soil moisture at {sm_txt} is adequate for {crop} ({stage}, target {min_thr:.0f}%–{max_thr:.0f}%). No irrigation required now.{weather_note_en}",
            "hi": f"{crop} ({stage}) के लिए मिट्टी नमी {sm_txt} पर्याप्त है (लक्ष्य {min_thr:.0f}%–{max_thr:.0f}%)। अभी सिंचाई आवश्यक नहीं है।{weather_note_hi}",
            "kn": f"{crop} ({stage}) ಗೆ ಮಣ್ಣಿನ ತೇವಾಂಶ {sm_txt} ಸಮರ್ಪಕವಾಗಿದೆ (ಗುರಿ {min_thr:.0f}%–{max_thr:.0f}%). ಈಗ ನೀರಾವರಿ ಅಗತ್ಯವಿಲ್ಲ.{weather_note_kn}",
        }
    return {
        "en": f"Soil moisture at {sm_txt} is below {min_thr:.0f}%–{max_thr:.0f}% optimal range for {crop} ({stage}). Apply {vol_txt} over {duration_minutes} mins via {method_name}.{weather_note_en}",
        "hi": f"{crop} ({stage}) के लिए मिट्टी नमी {sm_txt} उपयुक्त सीमा {min_thr:.0f}%–{max_thr:.0f}% से कम है। {method_name} से {duration_minutes} मिनट में {vol_txt} सिंचाई करें।{weather_note_hi}",
        "kn": f"{crop} ({stage}) ಗೆ ಮಣ್ಣಿನ ತೇವಾಂಶ {sm_txt} ({min_thr:.0f}%–{max_thr:.0f}% ಗುರಿಗಿಂತ ಕಡಿಮೆ). {method_name} ಮೂಲಕ {duration_minutes} ನಿಮಿಷಗಳಲ್ಲಿ {vol_txt} ನೀರಾವರಿ ಮಾಡಿ.{weather_note_kn}",
    }


class FieldSchedulePlan:
    """Represents an optimized, explainable irrigation recommendation for a field."""

    def __init__(
        self,
        field_id: str,
        field_name: str,
        crop_type: str,
        growth_stage: str,
        area_acres: float,
        current_soil_moisture: Optional[float],
        irrigation_required: bool,
        action: str,
        recommended_date: str,
        time_slot: str,
        recommended_start_time: str,
        duration_minutes: int,
        volume_liters: float,
        irrigation_method: str,
        urgency: str,
        reasoning: str,
        flow_rate_liters_per_min: float,
        weather_consideration: str,
        model_used: str = "RandomForest",
        model_version: Optional[str] = "7",
        generated_at: Optional[str] = None,
        weather_deferral: bool = False,
        overwatering_prevented: bool = False,
        duplicate_prevented: bool = False,
        valve_active: bool = False,
        water_conserved_liters: float = 0.0,
        status_indicator: str = "not_required",
        estimated_requirement_liters: Optional[float] = None,
        ml_predicted_volume_liters: Optional[float] = None,
        recommended_volume_liters: Optional[float] = None,
        actual_recorded_water_7d_liters: Optional[float] = None,
        irrigation_frequency_7d: int = 0,
        min_threshold_pct: float = 35.0,
        max_threshold_pct: float = 75.0,
        input_freshness: str = "live",
        reading_is_stale: bool = False,
        reading_age_hours: Optional[float] = None,
        reading_timestamp: Optional[str] = None,
        reading_is_simulated: Optional[bool] = None,
        insufficient_data: bool = False,
        insufficient_reasons: Optional[List[str]] = None,
        ml_available: bool = True,
        confidence_pct: Optional[float] = None,
        fallback_reason: Optional[str] = None,
        prediction_timestamp: Optional[str] = None,
        volume_source: str = "agronomic_rule_fallback",
        explanations_i18n: Optional[Dict[str, str]] = None,
        rainfall_probability_pct: Optional[float] = None,
        expected_precipitation_mm: Optional[float] = None,
        temperature_c: Optional[float] = None,
        et0_mm: Optional[float] = None,
        etc_mm: Optional[float] = None,
        has_weather_data: bool = False,
    ):
        self.field_id = field_id
        self.field_name = field_name
        self.crop_type = crop_type
        self.growth_stage = growth_stage
        self.area_acres = area_acres
        self.current_soil_moisture = current_soil_moisture
        self.irrigation_required = irrigation_required
        self.action = action
        self.recommended_date = recommended_date
        self.time_slot = time_slot
        self.recommended_start_time = recommended_start_time
        self.duration_minutes = duration_minutes
        self.volume_liters = volume_liters
        self.irrigation_method = irrigation_method
        self.urgency = urgency
        self.reasoning = reasoning
        self.flow_rate_liters_per_min = flow_rate_liters_per_min
        self.weather_consideration = weather_consideration
        self.model_used = model_used
        self.model_version = model_version
        self.generated_at = generated_at or datetime.now(timezone.utc).isoformat()
        self.weather_deferral = weather_deferral
        self.overwatering_prevented = overwatering_prevented
        self.duplicate_prevented = duplicate_prevented
        self.valve_active = valve_active
        self.water_conserved_liters = water_conserved_liters
        self.status_indicator = status_indicator
        self.estimated_requirement_liters = estimated_requirement_liters
        self.ml_predicted_volume_liters = ml_predicted_volume_liters
        self.recommended_volume_liters = recommended_volume_liters
        self.actual_recorded_water_7d_liters = actual_recorded_water_7d_liters
        self.irrigation_frequency_7d = irrigation_frequency_7d
        self.min_threshold_pct = min_threshold_pct
        self.max_threshold_pct = max_threshold_pct
        self.input_freshness = input_freshness
        self.reading_is_stale = reading_is_stale
        self.reading_age_hours = reading_age_hours
        self.reading_timestamp = reading_timestamp
        self.reading_is_simulated = reading_is_simulated
        self.insufficient_data = insufficient_data
        self.insufficient_reasons = insufficient_reasons or []
        self.ml_available = ml_available
        self.confidence_pct = confidence_pct
        self.fallback_reason = fallback_reason
        self.prediction_timestamp = prediction_timestamp or self.generated_at
        self.volume_source = volume_source
        self.explanations_i18n = explanations_i18n or {"en": reasoning}
        self.rainfall_probability_pct = rainfall_probability_pct
        self.expected_precipitation_mm = expected_precipitation_mm
        self.temperature_c = temperature_c
        self.et0_mm = et0_mm
        self.etc_mm = etc_mm
        self.has_weather_data = has_weather_data

    def to_dict(self) -> Dict[str, Any]:
        return {
            "field_id": self.field_id,
            "field_name": self.field_name,
            "crop_type": self.crop_type,
            "growth_stage": self.growth_stage,
            "area_acres": self.area_acres,
            "current_soil_moisture": self.current_soil_moisture,
            "irrigation_required": self.irrigation_required,
            "action": self.action,
            "status_indicator": self.status_indicator,
            "recommended_date": self.recommended_date,
            "time_slot": self.time_slot,
            "recommended_start_time": self.recommended_start_time,
            "duration_minutes": self.duration_minutes,
            "volume_liters": self.volume_liters,
            "recommended_volume_liters": self.recommended_volume_liters,
            "estimated_requirement_liters": self.estimated_requirement_liters,
            "ml_predicted_volume_liters": self.ml_predicted_volume_liters,
            "actual_recorded_water_7d_liters": self.actual_recorded_water_7d_liters,
            "irrigation_frequency_7d": self.irrigation_frequency_7d,
            "min_threshold_pct": self.min_threshold_pct,
            "max_threshold_pct": self.max_threshold_pct,
            "irrigation_method": self.irrigation_method,
            "urgency": self.urgency,
            "reasoning": self.reasoning,
            "explanations_i18n": self.explanations_i18n,
            "flow_rate_liters_per_min": self.flow_rate_liters_per_min,
            "weather_consideration": self.weather_consideration,
            "has_weather_data": self.has_weather_data,
            "rainfall_probability_pct": self.rainfall_probability_pct,
            "expected_precipitation_mm": self.expected_precipitation_mm,
            "temperature_c": self.temperature_c,
            "et0_mm": self.et0_mm,
            "etc_mm": self.etc_mm,
            "model_used": self.model_used,
            "model_version": self.model_version,
            "ml_available": self.ml_available,
            "confidence_pct": self.confidence_pct,
            "fallback_reason": self.fallback_reason,
            "prediction_timestamp": self.prediction_timestamp,
            "volume_source": self.volume_source,
            "input_freshness": self.input_freshness,
            "reading_is_stale": self.reading_is_stale,
            "reading_age_hours": self.reading_age_hours,
            "reading_timestamp": self.reading_timestamp,
            "reading_is_simulated": self.reading_is_simulated,
            "insufficient_data": self.insufficient_data,
            "insufficient_reasons": self.insufficient_reasons,
            "generated_at": self.generated_at,
            "weather_deferral": self.weather_deferral,
            "overwatering_prevented": self.overwatering_prevented,
            "duplicate_prevented": self.duplicate_prevented,
            "valve_active": self.valve_active,
            "water_conserved_liters": self.water_conserved_liters,
        }


def optimize_irrigation_schedule(
    field_predictions: List[Dict[str, Any]],
    target_date: Optional[datetime] = None,
    recently_irrigated_field_ids: Optional[Set[str]] = None,
    active_valve_field_ids: Optional[Set[str]] = None,
) -> Dict[str, Any]:
    """Optimize time slots across fields while respecting thresholds, data freshness, and rain."""
    if not target_date:
        target_date = datetime.now(timezone.utc)
    generated_at = datetime.now(timezone.utc).isoformat()
    recent_set = recently_irrigated_field_ids or set()
    active_valve_set = active_valve_field_ids or set()

    sorted_items = sorted(
        field_predictions,
        key=lambda x: (
            bool(x.get("insufficient_data", False)),
            not x.get("requires_irrigation", False),
            float(x.get("soil_moisture_pct")) if x.get("soil_moisture_pct") is not None else 999.0,
        ),
    )

    plans: List[FieldSchedulePlan] = []
    slot_templates = [
        {"name": "Slot 1 (Early Morning)", "start_h": 6, "start_m": 0},
        {"name": "Slot 2 (Mid Morning)", "start_h": 7, "start_m": 20},
        {"name": "Slot 3 (Late Afternoon)", "start_h": 17, "start_m": 30},
        {"name": "Slot 4 (Twilight)", "start_h": 18, "start_m": 45},
    ]
    slot_idx = 0
    total_volume_scheduled = 0.0
    seen_field_ids: Set[str] = set()

    for item in sorted_items:
        f = item.get("field")
        f_id = f.field_id if hasattr(f, "field_id") else item.get("field_id", "fld-01")
        if f_id in seen_field_ids:
            continue
        seen_field_ids.add(f_id)

        f_name = f.field_name if hasattr(f, "field_name") else item.get("field_name", "Field")
        crop = (f.crop_type if hasattr(f, "crop_type") else item.get("crop_type")) or ""
        area = float(f.area_acres if hasattr(f, "area_acres") else item.get("area_acres") or 0.0)
        soil_type = getattr(f, "soil_type", None) or item.get("soil_type")
        irr_type = getattr(f, "irrigation_type", None) or item.get("irrigation_type")
        stage = str(item.get("crop_growth_stage") or getattr(f, "growth_stage", None) or "Vegetative")

        min_thr, max_thr = resolve_field_thresholds(
            crop,
            item.get("min_threshold_pct") if item.get("min_threshold_pct") is not None else getattr(f, "moisture_threshold_min", None),
            item.get("max_threshold_pct") if item.get("max_threshold_pct") is not None else getattr(f, "moisture_threshold_max", None),
        )

        raw_sm = item.get("soil_moisture_pct")
        sm_pct = round(float(raw_sm), 1) if raw_sm is not None else None
        insufficient = bool(item.get("insufficient_data", False)) or sm_pct is None or not crop.strip() or area <= 0.0
        insufficient_reasons = list(item.get("insufficient_reasons") or [])
        if sm_pct is None and "sensor_reading_missing_or_invalid" not in insufficient_reasons:
            insufficient_reasons.append("sensor_reading_missing_or_invalid")
        if not crop.strip() and "crop_type_missing" not in insufficient_reasons:
            insufficient_reasons.append("crop_type_missing")
        if area <= 0.0 and "field_area_missing_or_invalid" not in insufficient_reasons:
            insufficient_reasons.append("field_area_missing_or_invalid")

        has_weather = bool(item.get("has_weather_data", item.get("rain_prob_pct") is not None))
        rain_prob = float(item["rain_prob_pct"]) if (has_weather and item.get("rain_prob_pct") is not None) else None
        expected_precip_mm = (
            float(item["expected_precipitation_mm"])
            if (has_weather and item.get("expected_precipitation_mm") is not None)
            else None
        )
        temp_c = float(item["temperature_c"]) if (has_weather and item.get("temperature_c") is not None) else None
        et0_mm = float(item["et0_mm"]) if item.get("et0_mm") is not None else None
        etc_mm = float(item["etc_mm"]) if item.get("etc_mm") is not None else et0_mm

        reading_is_stale = bool(item.get("reading_is_stale", False))
        reading_age_hours = item.get("reading_age_hours")
        reading_timestamp = item.get("reading_timestamp")
        reading_is_simulated = item.get("reading_is_simulated")
        input_freshness = str(item.get("input_freshness") or ("missing" if sm_pct is None else ("stale" if reading_is_stale else "live")))

        ml_available = bool(item.get("ml_available", True))
        raw_ml_vol = item.get("ml_predicted_volume_liters")
        try:
            ml_pred_f = float(raw_ml_vol) if raw_ml_vol is not None else None
            ml_pred_vol = round(ml_pred_f, 0) if (ml_pred_f is not None and math.isfinite(ml_pred_f) and ml_pred_f >= 0.0) else None
        except (TypeError, ValueError):
            ml_pred_vol = None
        confidence_pct = item.get("confidence_pct")
        fallback_reason = item.get("fallback_reason")
        model_used = str(item.get("model_used") or "AgronomicRuleEngine")
        model_version = item.get("model_version")
        prediction_ts = item.get("prediction_timestamp") or generated_at
        actual_7d_liters = item.get("actual_recorded_water_7d_liters")
        freq_7d = int(item.get("irrigation_frequency_7d") or 0)

        sys_profile = _resolve_irrigation_system(crop, irr_type)
        flow_per_minute = round((sys_profile["liters_per_hour_acre"] * max(area, 0.5)) / 60.0, 1)
        weather_summary = item.get("weather_consideration") or (
            f"{temp_c:.1f}°C • Rain {rain_prob:.0f}% ({expected_precip_mm:.1f} mm) • ET₀ {et0_mm or 0:.2f} / ETc {etc_mm or 0:.2f} mm/day"
            if has_weather and temp_c is not None and rain_prob is not None and expected_precip_mm is not None
            else "Weather data unavailable — rainfall forecast check skipped; evaluated from soil & crop parameters."
        )

        agro = calculate_agronomic_requirement(
            soil_moisture_pct=sm_pct,
            crop_type=crop,
            growth_stage=stage,
            soil_type=soil_type,
            area_acres=area,
            min_threshold_pct=min_thr,
            max_threshold_pct=max_thr,
            etc_mm=etc_mm,
            expected_precipitation_mm=expected_precip_mm,
            irrigation_efficiency=sys_profile["efficiency"],
            has_weather_data=has_weather,
        )
        est_liters = agro["estimated_requirement_liters"]
        validated_vol, vol_source = _select_validated_volume(est_liters, ml_pred_vol, ml_available)
        if validated_vol is None and item.get("recommended_volume_liters") is not None and not insufficient:
            validated_vol = round(float(item["recommended_volume_liters"]), 0)

        common_kwargs = dict(
            field_id=f_id,
            field_name=f_name,
            crop_type=crop or "Unavailable",
            growth_stage=stage,
            area_acres=area,
            current_soil_moisture=sm_pct,
            irrigation_method=sys_profile["method_name"],
            flow_rate_liters_per_min=flow_per_minute,
            weather_consideration=weather_summary,
            model_used=model_used,
            model_version=model_version,
            generated_at=generated_at,
            estimated_requirement_liters=est_liters,
            ml_predicted_volume_liters=(round(float(ml_pred_vol), 0) if (ml_pred_vol is not None and not insufficient) else None),
            actual_recorded_water_7d_liters=actual_7d_liters,
            irrigation_frequency_7d=freq_7d,
            min_threshold_pct=min_thr,
            max_threshold_pct=max_thr,
            input_freshness=input_freshness,
            reading_is_stale=reading_is_stale,
            reading_age_hours=reading_age_hours,
            reading_timestamp=reading_timestamp,
            reading_is_simulated=reading_is_simulated,
            insufficient_data=insufficient,
            insufficient_reasons=insufficient_reasons,
            ml_available=ml_available,
            confidence_pct=confidence_pct,
            fallback_reason=fallback_reason,
            prediction_timestamp=prediction_ts,
            volume_source=vol_source,
            rainfall_probability_pct=rain_prob,
            expected_precipitation_mm=expected_precip_mm,
            temperature_c=temp_c,
            et0_mm=et0_mm,
            etc_mm=etc_mm,
            has_weather_data=has_weather,
        )

        # 0. Active Valve Running
        if f_id in active_valve_set:
            active_vol = float(validated_vol or 1000.0)
            est_mins = max(15, min(180, int(math.ceil(active_vol / max(1.0, flow_per_minute)))))
            exps = _build_i18n_explanations(
                "VALVE_RUNNING", f_name, crop or "Crop", stage, sm_pct, min_thr, max_thr,
                active_vol, est_mins, sys_profile["method_name"], rain_prob, expected_precip_mm,
                reading_age_hours, insufficient_reasons, has_weather,
            )
            plans.append(FieldSchedulePlan(
                irrigation_required=True,
                action="VALVE_RUNNING",
                status_indicator="irrigation_required",
                recommended_date=target_date.strftime("%Y-%m-%d"),
                time_slot="Active Cycle Running Now",
                recommended_start_time="In Progress",
                duration_minutes=est_mins,
                volume_liters=round(max(active_vol, 0.0), 0),
                recommended_volume_liters=round(max(active_vol, 0.0), 0),
                urgency="HIGH",
                reasoning=exps["en"],
                explanations_i18n=exps,
                valve_active=True,
                **common_kwargs,
            ))
            continue

        # 1. Insufficient Field Data Guard (never invent readings or schedule blindly)
        if insufficient:
            exps = _build_i18n_explanations(
                "INSUFFICIENT_DATA", f_name, crop or "Unknown", stage, sm_pct, min_thr, max_thr,
                None, 0, sys_profile["method_name"], rain_prob, expected_precip_mm,
                reading_age_hours, insufficient_reasons, has_weather,
            )
            plans.append(FieldSchedulePlan(
                irrigation_required=False,
                action="INSUFFICIENT_DATA",
                status_indicator="insufficient_data",
                recommended_date=target_date.strftime("%Y-%m-%d"),
                time_slot="Awaiting Valid Telemetry",
                recommended_start_time="Unavailable",
                duration_minutes=0,
                volume_liters=0.0,
                recommended_volume_liters=None,
                urgency="UNKNOWN",
                reasoning=exps["en"],
                explanations_i18n=exps,
                **common_kwargs,
            ))
            continue

        # 2. Stale Sensor Guard (surface warning clearly; do not schedule blind watering)
        if reading_is_stale:
            exps = _build_i18n_explanations(
                "VERIFY_STALE_SENSOR", f_name, crop, stage, sm_pct, min_thr, max_thr,
                None, 0, sys_profile["method_name"], rain_prob, expected_precip_mm,
                reading_age_hours, insufficient_reasons, has_weather,
            )
            plans.append(FieldSchedulePlan(
                irrigation_required=False,
                action="VERIFY_STALE_SENSOR",
                status_indicator="stale_sensor",
                recommended_date=target_date.strftime("%Y-%m-%d"),
                time_slot="Verify Sensor Connectivity",
                recommended_start_time="Sensor Check Needed",
                duration_minutes=0,
                volume_liters=0.0,
                recommended_volume_liters=None,
                urgency="WARNING",
                reasoning=exps["en"],
                explanations_i18n=exps,
                **common_kwargs,
            ))
            continue

        # 3. Duplicate Irrigation Guard (within 6h)
        if f_id in recent_set:
            conserved = float(validated_vol or 0.0)
            exps = _build_i18n_explanations(
                "DUPLICATE_PREVENTED_RECENT_IRRIGATION", f_name, crop, stage, sm_pct, min_thr, max_thr,
                None, 0, sys_profile["method_name"], rain_prob, expected_precip_mm,
                reading_age_hours, insufficient_reasons, has_weather,
            )
            plans.append(FieldSchedulePlan(
                irrigation_required=False,
                action="DUPLICATE_PREVENTED_RECENT_IRRIGATION",
                status_indicator="not_required",
                recommended_date=(target_date + timedelta(days=1)).strftime("%Y-%m-%d"),
                time_slot="Deferred (Recently Irrigated)",
                recommended_start_time="Tomorrow 06:00 AM",
                duration_minutes=0,
                volume_liters=0.0,
                recommended_volume_liters=0.0,
                urgency="LOW",
                reasoning=exps["en"],
                explanations_i18n=exps,
                duplicate_prevented=True,
                water_conserved_liters=conserved,
                **common_kwargs,
            ))
            continue

        # 4. Weather Postponement Check (only when real weather data is available)
        if has_weather and ((rain_prob or 0.0) >= 55.0 or (expected_precip_mm or 0.0) >= 5.0):
            conserved = float(validated_vol or 0.0)
            exps = _build_i18n_explanations(
                "POSTPONED_RAIN_EXPECTED", f_name, crop, stage, sm_pct, min_thr, max_thr,
                None, 0, sys_profile["method_name"], rain_prob, expected_precip_mm,
                reading_age_hours, insufficient_reasons, has_weather,
            )
            plans.append(FieldSchedulePlan(
                irrigation_required=False,
                action="POSTPONED_RAIN_EXPECTED",
                status_indicator="rainfall_expected",
                recommended_date=(target_date + timedelta(days=2)).strftime("%Y-%m-%d"),
                time_slot="Postponed (Rain Forecast)",
                recommended_start_time="Deferred 48h",
                duration_minutes=0,
                volume_liters=0.0,
                recommended_volume_liters=0.0,
                urgency="INFO",
                reasoning=exps["en"],
                explanations_i18n=exps,
                weather_deferral=True,
                water_conserved_liters=conserved,
                **common_kwargs,
            ))
            continue

        # 5. Overwatering Prevention Guard (uses field-specific max threshold)
        assert sm_pct is not None
        if sm_pct >= max_thr:
            exps = _build_i18n_explanations(
                "MAINTAIN_CURRENT_SCHEDULE", f_name, crop, stage, sm_pct, min_thr, max_thr,
                0.0, 0, sys_profile["method_name"], rain_prob, expected_precip_mm,
                reading_age_hours, insufficient_reasons, has_weather,
            )
            plans.append(FieldSchedulePlan(
                irrigation_required=False,
                action="MAINTAIN_CURRENT_SCHEDULE",
                status_indicator="not_required",
                recommended_date=(target_date + timedelta(days=1)).strftime("%Y-%m-%d"),
                time_slot="Next evaluation tomorrow 08:00 AM",
                recommended_start_time="None Required",
                duration_minutes=0,
                volume_liters=0.0,
                recommended_volume_liters=0.0,
                urgency="LOW",
                reasoning=exps["en"],
                explanations_i18n=exps,
                overwatering_prevented=True,
                **common_kwargs,
            ))
            continue

        # 6. Adequate soil moisture / rule & ML agree no irrigation needed
        requires_irr = bool(item.get("requires_irrigation", False)) or (sm_pct < min_thr)
        sched_vol = float(validated_vol or 0.0)
        if sm_pct >= min_thr and (not requires_irr or sched_vol < 100.0):
            exps = _build_i18n_explanations(
                "MAINTAIN_CURRENT_SCHEDULE", f_name, crop, stage, sm_pct, min_thr, max_thr,
                0.0, 0, sys_profile["method_name"], rain_prob, expected_precip_mm,
                reading_age_hours, insufficient_reasons, has_weather,
            )
            plans.append(FieldSchedulePlan(
                irrigation_required=False,
                action="MAINTAIN_CURRENT_SCHEDULE",
                status_indicator="not_required",
                recommended_date=(target_date + timedelta(days=1)).strftime("%Y-%m-%d"),
                time_slot="Next evaluation tomorrow 08:00 AM",
                recommended_start_time="None Required",
                duration_minutes=0,
                volume_liters=0.0,
                recommended_volume_liters=0.0,
                urgency="LOW",
                reasoning=exps["en"],
                explanations_i18n=exps,
                **common_kwargs,
            ))
            continue

        # 7. Irrigation Required — Diurnal low-evaporation time slot & urgency
        final_vol = round(max(sched_vol, float(est_liters or 500.0)), 0)
        duration_mins = max(15, min(180, int(math.ceil(final_vol / max(1.0, flow_per_minute)))))
        curr_slot = slot_templates[slot_idx % len(slot_templates)]
        slot_idx += 1

        start_dt = target_date.replace(hour=curr_slot["start_h"], minute=curr_slot["start_m"], second=0, microsecond=0)
        end_dt = start_dt + timedelta(minutes=duration_mins)
        start_label = start_dt.strftime("%I:%M %p")
        time_slot_label = f"{start_label} - {end_dt.strftime('%I:%M %p')}"
        deficit_gap = min_thr - sm_pct
        urgency_label = (
            "CRITICAL" if deficit_gap >= 12.0 else
            "HIGH" if (deficit_gap >= 5.0 or (temp_c is not None and temp_c >= 35.0)) else
            "MEDIUM"
        )
        exps = _build_i18n_explanations(
            "SCHEDULED_TODAY", f_name, crop, stage, sm_pct, min_thr, max_thr,
            final_vol, duration_mins, sys_profile["method_name"], rain_prob, expected_precip_mm,
            reading_age_hours, insufficient_reasons, has_weather,
        )
        plans.append(FieldSchedulePlan(
            irrigation_required=True,
            action="SCHEDULED_TODAY",
            status_indicator="irrigation_required",
            recommended_date=target_date.strftime("%Y-%m-%d"),
            time_slot=time_slot_label,
            recommended_start_time=start_label,
            duration_minutes=duration_mins,
            volume_liters=final_vol,
            recommended_volume_liters=final_vol,
            urgency=urgency_label,
            reasoning=exps["en"],
            explanations_i18n=exps,
            **common_kwargs,
        ))
        total_volume_scheduled += final_vol

    return {
        "scheduled_date": target_date.strftime("%Y-%m-%d"),
        "generated_at": generated_at,
        "total_fields_evaluated": len(plans),
        "fields_requiring_water": sum(1 for p in plans if p.action == "SCHEDULED_TODAY"),
        "total_water_volume_liters": round(total_volume_scheduled, 0),
        "water_conserved_via_weather_liters": round(
            sum(p.water_conserved_liters for p in plans if p.weather_deferral or p.duplicate_prevented), 0
        ),
        "plans": [p.to_dict() for p in plans],
    }
