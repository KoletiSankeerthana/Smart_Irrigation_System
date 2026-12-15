from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field as PydanticField, field_validator, model_validator
from app.utils.validation import normalize_sensor_id, normalize_mobile_number


class SensorInlineCreate(BaseModel):
    sensor_id: str = PydanticField(..., min_length=2, max_length=64)
    sensor_type: str = PydanticField(default="Capacitive Soil Moisture Probe", max_length=120)
    installation_date: Optional[date] = None
    sensor_location: Optional[str] = PydanticField(default="Center Zone (Depth 30cm)", max_length=200)
    sensor_status: str = PydanticField(default="Online", max_length=30)

    @field_validator("sensor_id")
    @classmethod
    def validate_sensor_id(cls, v: str) -> str:
        return normalize_sensor_id(v)


class SensorSummaryResponse(BaseModel):
    sensor_id: str
    field_id: str
    sensor_type: str
    installation_date: Optional[date] = None
    sensor_location: Optional[str] = None
    sensor_status: str
    effective_status: str = "stale"
    is_stale: bool = True
    latest_reading_timestamp: Optional[datetime] = None
    latest_soil_moisture: Optional[float] = None
    latest_reading_is_simulated: Optional[bool] = None
    last_heartbeat: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class FieldCreate(BaseModel):
    field_id: Optional[str] = None
    # Either farmer_id OR inline farmer info can be provided
    farmer_id: Optional[str] = None
    farmer_name: Optional[str] = PydanticField(default=None, max_length=150)
    mobile_number: Optional[str] = PydanticField(default=None, max_length=20)
    email: Optional[EmailStr] = None

    farm_name: Optional[str] = PydanticField(default=None, max_length=150)
    field_name: str = PydanticField(..., min_length=1, max_length=150)
    location: str = PydanticField(..., min_length=1, max_length=255)
    state: str = PydanticField(..., min_length=1, max_length=100)
    district: str = PydanticField(..., min_length=1, max_length=100)
    village: Optional[str] = PydanticField(default=None, max_length=100)
    latitude: Optional[float] = PydanticField(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = PydanticField(default=None, ge=-180.0, le=180.0)
    gps_latitude: Optional[float] = PydanticField(default=None, ge=-90.0, le=90.0)
    gps_longitude: Optional[float] = PydanticField(default=None, ge=-180.0, le=180.0)
    area_acres: float = PydanticField(..., gt=0, description="Total field area in acres (must be positive)")
    soil_type: str = PydanticField(..., min_length=1, max_length=80)
    crop_type: str = PydanticField(..., min_length=1, max_length=80)
    crop_variety: Optional[str] = PydanticField(default=None, max_length=100)
    sowing_date: Optional[date] = None
    growth_stage: str = PydanticField(..., min_length=1, max_length=80)
    moisture_threshold_min: Optional[float] = PydanticField(default=None, ge=0.0, le=100.0)
    moisture_threshold_max: Optional[float] = PydanticField(default=None, ge=0.0, le=100.0)

    # Sensor registration fields (can be top-level for convenience or nested)
    sensor_id: Optional[str] = PydanticField(default=None, max_length=64)
    sensor_type: Optional[str] = PydanticField(default="Capacitive Soil Moisture Probe", max_length=120)
    sensor_installation_date: Optional[date] = None
    sensor_location: Optional[str] = PydanticField(default="Center Zone (Depth 30cm)", max_length=200)
    sensor_status: Optional[str] = PydanticField(default="Online", max_length=30)

    @field_validator("mobile_number")
    @classmethod
    def validate_mobile_if_present(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v.strip():
            return normalize_mobile_number(v)
        return v

    @field_validator("sensor_id")
    @classmethod
    def validate_sensor_if_present(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v.strip():
            return normalize_sensor_id(v)
        return v

    @model_validator(mode="after")
    def validate_create_thresholds(self):
        if (
            self.moisture_threshold_min is not None
            and self.moisture_threshold_max is not None
            and self.moisture_threshold_min >= self.moisture_threshold_max
        ):
            raise ValueError("moisture_threshold_min must be strictly lower than moisture_threshold_max.")
        return self


class FieldUpdate(BaseModel):
    farm_name: Optional[str] = PydanticField(default=None, max_length=150)
    field_name: Optional[str] = PydanticField(default=None, min_length=1, max_length=150)
    location: Optional[str] = PydanticField(default=None, min_length=1, max_length=255)
    state: Optional[str] = PydanticField(default=None, min_length=1, max_length=100)
    district: Optional[str] = PydanticField(default=None, min_length=1, max_length=100)
    village: Optional[str] = PydanticField(default=None, max_length=100)
    latitude: Optional[float] = PydanticField(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = PydanticField(default=None, ge=-180.0, le=180.0)
    gps_latitude: Optional[float] = PydanticField(default=None, ge=-90.0, le=90.0)
    gps_longitude: Optional[float] = PydanticField(default=None, ge=-180.0, le=180.0)
    area_acres: Optional[float] = PydanticField(default=None, gt=0)
    soil_type: Optional[str] = PydanticField(default=None, min_length=1, max_length=80)
    crop_type: Optional[str] = PydanticField(default=None, min_length=1, max_length=80)
    crop_variety: Optional[str] = PydanticField(default=None, max_length=100)
    sowing_date: Optional[date] = None
    growth_stage: Optional[str] = PydanticField(default=None, min_length=1, max_length=80)
    moisture_threshold_min: Optional[float] = PydanticField(default=None, ge=0.0, le=100.0)
    moisture_threshold_max: Optional[float] = PydanticField(default=None, ge=0.0, le=100.0)
    sensor_type: Optional[str] = None
    sensor_location: Optional[str] = None
    sensor_status: Optional[str] = None

    @model_validator(mode="after")
    def validate_thresholds(self):
        if (
            self.moisture_threshold_min is not None
            and self.moisture_threshold_max is not None
            and self.moisture_threshold_min >= self.moisture_threshold_max
        ):
            raise ValueError("moisture_threshold_min must be strictly lower than moisture_threshold_max.")
        return self


class FieldResponse(BaseModel):
    field_id: str
    farmer_id: str
    farm_name: Optional[str] = None
    field_name: str
    location: str
    state: str
    district: str
    village: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    gps_latitude: Optional[float] = None
    gps_longitude: Optional[float] = None
    area_acres: float
    soil_type: str
    irrigation_type: Optional[str] = None
    crop_type: str
    crop_variety: Optional[str] = None
    sowing_date: Optional[date] = None
    growth_stage: str
    moisture_threshold_min: float = 35.0
    moisture_threshold_max: float = 75.0
    created_at: datetime
    sensors: List[SensorSummaryResponse] = []
    latest_soil_moisture: Optional[float] = None
    latest_reading_timestamp: Optional[datetime] = None
    latest_reading_is_simulated: Optional[bool] = None
    moisture_status_tier: Optional[str] = None
    effective_sensor_status: str = "stale"
    is_stale_reading: bool = True

    model_config = {"from_attributes": True}

