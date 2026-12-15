from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator

from app.utils.validation import normalize_field_id, normalize_sensor_id, normalize_telemetry_source


class IoTDeviceCreateRequest(BaseModel):
    device_id: str = Field(..., min_length=2, max_length=64, description="Unique hardware or Wokwi device identifier")
    device_name: str = Field(..., min_length=2, max_length=150, description="Human-readable device label")
    field_id: str = Field(..., min_length=2, max_length=64, description="Registered farmer-owned field ID")
    sensor_type: str = Field(default="Capacitive Soil Moisture Probe", min_length=2, max_length=120)
    sensor_location: Optional[str] = Field(default="Center Zone (Depth 30cm)", max_length=200)
    device_source: str = Field(default="wokwi", description="Origin mode: physical, wokwi, simulated, manual")
    connection_status: str = Field(default="Online", description="Initial connection state: Online or Offline")
    firmware_version: Optional[str] = Field(default="esp32-krishijal-v1.0", max_length=50)

    @field_validator("device_id")
    @classmethod
    def clean_device_id(cls, v: str) -> str:
        return normalize_sensor_id(v)

    @field_validator("field_id")
    @classmethod
    def clean_field_id(cls, v: str) -> str:
        return normalize_field_id(v)

    @field_validator("device_name")
    @classmethod
    def clean_device_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Device name must contain at least 2 characters.")
        return cleaned

    @field_validator("device_source")
    @classmethod
    def clean_source(cls, v: str) -> str:
        norm = normalize_telemetry_source(v)
        return norm or "wokwi"

    @field_validator("connection_status")
    @classmethod
    def clean_conn_status(cls, v: str) -> str:
        norm = (v or "Online").strip().capitalize()
        if norm not in ("Online", "Offline"):
            raise ValueError("connection_status must be 'Online' or 'Offline'.")
        return norm


class IoTDeviceUpdateRequest(BaseModel):
    device_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    field_id: Optional[str] = Field(default=None, min_length=2, max_length=64)
    sensor_type: Optional[str] = Field(default=None, min_length=2, max_length=120)
    sensor_location: Optional[str] = Field(default=None, max_length=200)
    device_source: Optional[str] = Field(default=None)
    connection_status: Optional[str] = Field(default=None)
    firmware_version: Optional[str] = Field(default=None, max_length=50)

    @field_validator("field_id")
    @classmethod
    def clean_optional_field(cls, v: Optional[str]) -> Optional[str]:
        return normalize_field_id(v) if v is not None else None

    @field_validator("device_name")
    @classmethod
    def clean_optional_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Device name must contain at least 2 characters.")
        return cleaned

    @field_validator("device_source")
    @classmethod
    def clean_optional_source(cls, v: Optional[str]) -> Optional[str]:
        return normalize_telemetry_source(v) if v is not None else None

    @field_validator("connection_status")
    @classmethod
    def clean_optional_conn_status(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        norm = v.strip().capitalize()
        if norm not in ("Online", "Offline"):
            raise ValueError("connection_status must be 'Online' or 'Offline'.")
        return norm


class IoTDeviceResponse(BaseModel):
    device_id: str
    device_name: str
    field_id: str
    field_name: Optional[str] = None
    crop_type: Optional[str] = None
    sensor_type: str
    sensor_location: Optional[str] = None
    device_source: str = "physical"
    connection_status: str = "stale"
    configured_status: str = "Online"
    is_stale: bool = True
    firmware_version: Optional[str] = None
    last_heartbeat: Optional[datetime] = None
    latest_reading_timestamp: Optional[datetime] = None
    latest_soil_moisture: Optional[float] = None
    latest_humidity: Optional[float] = None
    latest_reading_is_simulated: Optional[bool] = None
    has_device_key: bool = False
    device_key_prefix: Optional[str] = None
    created_at: datetime


class IoTDeviceProvisionResponse(BaseModel):
    device: IoTDeviceResponse
    device_api_key: str
    note: str


class IoTDeviceListResponse(BaseModel):
    total: int
    devices: List[IoTDeviceResponse]
