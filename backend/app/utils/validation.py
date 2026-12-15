import re
from datetime import datetime, timedelta, timezone
from typing import Optional
from app.config import settings

VALID_TELEMETRY_SOURCES = {"physical", "wokwi", "simulated", "manual"}


def normalize_sensor_id(sensor_id: str) -> str:
    """Standardize sensor identifier: strip whitespace and uppercase."""
    if not sensor_id or not sensor_id.strip():
        raise ValueError("Sensor ID cannot be empty.")
    return sensor_id.strip().upper()


def normalize_field_id(field_id: str) -> str:
    """Standardize field identifier: strip whitespace."""
    if not field_id or not field_id.strip():
        raise ValueError("Field ID cannot be empty.")
    return field_id.strip()


def normalize_mobile_number(mobile: str) -> str:
    """Validate and standardize 10-digit mobile number."""
    cleaned = re.sub(r"[\s\-\+]", "", mobile.strip())
    if cleaned.startswith("91") and len(cleaned) == 12:
        cleaned = cleaned[2:]
    if not re.fullmatch(r"[6-9]\d{9}", cleaned):
        raise ValueError("Mobile number must be a valid 10-digit Indian mobile number starting with 6-9.")
    return cleaned


def normalize_utc_timestamp(ts: datetime | str) -> datetime:
    """Parse ISO-8601 timestamp string or datetime and normalize to UTC timezone-aware datetime."""
    if isinstance(ts, str):
        ts_str = ts.strip()
        if not ts_str:
            raise ValueError("Timestamp cannot be empty.")
        # Handle trailing 'Z' for Python compatibility
        if ts_str.endswith("Z"):
            ts_str = ts_str[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(ts_str)
        except ValueError as exc:
            raise ValueError(
                f"Malformed timestamp '{ts}'. Expected ISO-8601 format (e.g., 2026-11-12T10:30:00Z)."
            ) from exc
    elif isinstance(ts, datetime):
        dt = ts
    else:
        raise ValueError("Invalid timestamp type.")

    if dt.tzinfo is None:
        # Assume UTC if timezone naive
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)

    return dt


def normalize_telemetry_source(source: Optional[str]) -> Optional[str]:
    """Validate and normalize telemetry source label."""
    if source is None:
        return None
    cleaned = source.strip().lower()
    if not cleaned:
        return None
    if cleaned not in VALID_TELEMETRY_SOURCES:
        raise ValueError(
            f"Unsupported telemetry source '{source}'. Allowed values: physical, wokwi, simulated, manual."
        )
    return cleaned


def validate_not_future_timestamp(dt: datetime, max_skew_minutes: int = 5) -> datetime:
    """Reject telemetry timestamps unreasonably far in the future."""
    now_utc = datetime.now(timezone.utc)
    if dt > (now_utc + timedelta(minutes=max_skew_minutes)):
        raise ValueError(
            f"Telemetry timestamp '{dt.isoformat()}' cannot be more than {max_skew_minutes} minutes in the future."
        )
    return dt


def validate_sensor_measurements(
    soil_moisture: float,
    soil_temperature: Optional[float] = None,
    air_temperature: Optional[float] = None,
    soil_ph: Optional[float] = None,
    humidity: Optional[float] = None,
) -> None:
    """Validate sensor reading ranges against configured thresholds."""
    if soil_moisture is None:
        raise ValueError("Soil moisture is required and cannot be silently defaulted to 0.")
    if not (settings.SOIL_MOISTURE_MIN <= soil_moisture <= settings.SOIL_MOISTURE_MAX):
        raise ValueError(
            f"Soil moisture ({soil_moisture}%) must be between "
            f"{settings.SOIL_MOISTURE_MIN}% and {settings.SOIL_MOISTURE_MAX}%."
        )

    if humidity is not None:
        if not (0.0 <= humidity <= 100.0):
            raise ValueError(f"Humidity ({humidity}%) must be between 0.0% and 100.0%.")

    if soil_temperature is not None:
        if not (settings.SOIL_TEMP_MIN_C <= soil_temperature <= settings.SOIL_TEMP_MAX_C):
            raise ValueError(
                f"Soil temperature ({soil_temperature}°C) must be between "
                f"{settings.SOIL_TEMP_MIN_C}°C and {settings.SOIL_TEMP_MAX_C}°C."
            )

    if air_temperature is not None:
        if not (settings.AIR_TEMP_MIN_C <= air_temperature <= settings.AIR_TEMP_MAX_C):
            raise ValueError(
                f"Air temperature ({air_temperature}°C) must be between "
                f"{settings.AIR_TEMP_MIN_C}°C and {settings.AIR_TEMP_MAX_C}°C."
            )

    if soil_ph is not None:
        if not (settings.SOIL_PH_MIN <= soil_ph <= settings.SOIL_PH_MAX):
            raise ValueError(
                f"Soil pH ({soil_ph}) must be between {settings.SOIL_PH_MIN} and {settings.SOIL_PH_MAX}."
            )

