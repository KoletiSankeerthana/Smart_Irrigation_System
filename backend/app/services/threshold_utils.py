"""Shared per-field moisture threshold defaults and tier classification."""
from typing import Optional, Tuple

DEFAULT_CROP_THRESHOLDS: dict[str, Tuple[float, float]] = {
    "rice": (50.0, 80.0),
    "paddy": (50.0, 80.0),
    "wheat": (38.0, 65.0),
    "cotton": (35.0, 60.0),
    "tomato": (45.0, 75.0),
    "sugarcane": (55.0, 85.0),
    "maize": (35.0, 65.0),
    "corn": (35.0, 65.0),
}

FALLBACK_MIN_THRESHOLD = 35.0
FALLBACK_MAX_THRESHOLD = 75.0
WARNING_BUFFER_PCT = 8.0


def get_default_thresholds_for_crop(crop_type: Optional[str]) -> Tuple[float, float]:
    """Return crop-specific (min_threshold, max_threshold) soil moisture percentages."""
    normalized = (crop_type or "").strip().lower()
    for key, pair in DEFAULT_CROP_THRESHOLDS.items():
        if key in normalized:
            return pair
    return (FALLBACK_MIN_THRESHOLD, FALLBACK_MAX_THRESHOLD)


def resolve_field_thresholds(
    crop_type: Optional[str],
    min_threshold: Optional[float],
    max_threshold: Optional[float],
) -> Tuple[float, float]:
    """Resolve explicit per-field thresholds, falling back cleanly to crop defaults."""
    default_min, default_max = get_default_thresholds_for_crop(crop_type)
    resolved_min = float(min_threshold) if min_threshold is not None else default_min
    resolved_max = float(max_threshold) if max_threshold is not None else default_max
    if resolved_min >= resolved_max:
        return (default_min, default_max)
    return (round(resolved_min, 1), round(resolved_max, 1))


def classify_moisture_tier(
    current_moisture: Optional[float],
    min_threshold: float,
    max_threshold: float,
    warning_margin: float = WARNING_BUFFER_PCT,
) -> str:
    """Classify soil moisture into 'critical' (Red), 'warning' (Yellow), 'healthy' (Green), or 'unknown'."""
    if current_moisture is None:
        return "unknown"
    if current_moisture < min_threshold:
        return "critical"
    if current_moisture <= min_threshold + warning_margin or current_moisture > max_threshold:
        return "warning"
    return "healthy"
