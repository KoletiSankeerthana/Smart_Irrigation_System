from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field as PydanticField, field_validator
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
    area_acres: float = PydanticField(..., gt=0, description="Total field area in acres (must be positive)")
    soil_type: str = PydanticField(..., min_length=1, max_length=80)
    crop_type: str = PydanticField(..., min_length=1, max_length=80)
    crop_variety: Optional[str] = PydanticField(default=None, max_length=100)
    sowing_date: Optional[date] = None
    growth_stage: str = PydanticField(..., min_length=1, max_length=80)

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


class FieldUpdate(BaseModel):
    farm_name: Optional[str] = PydanticField(default=None, max_length=150)
    field_name: Optional[str] = PydanticField(default=None, min_length=1, max_length=150)
    location: Optional[str] = PydanticField(default=None, min_length=1, max_length=255)
    state: Optional[str] = PydanticField(default=None, min_length=1, max_length=100)
    district: Optional[str] = PydanticField(default=None, min_length=1, max_length=100)
    village: Optional[str] = PydanticField(default=None, max_length=100)
    area_acres: Optional[float] = PydanticField(default=None, gt=0)
    soil_type: Optional[str] = PydanticField(default=None, min_length=1, max_length=80)
    crop_type: Optional[str] = PydanticField(default=None, min_length=1, max_length=80)
    crop_variety: Optional[str] = PydanticField(default=None, max_length=100)
    sowing_date: Optional[date] = None
    growth_stage: Optional[str] = PydanticField(default=None, min_length=1, max_length=80)
    sensor_type: Optional[str] = None
    sensor_location: Optional[str] = None
    sensor_status: Optional[str] = None


class FieldResponse(BaseModel):
    field_id: str
    farmer_id: str
    farm_name: Optional[str] = None
    field_name: str
    location: str
    state: str
    district: str
    village: Optional[str] = None
    area_acres: float
    soil_type: str
    crop_type: str
    crop_variety: Optional[str] = None
    sowing_date: Optional[date] = None
    growth_stage: str
    created_at: datetime
    sensors: List[SensorSummaryResponse] = []
    latest_soil_moisture: Optional[float] = None
    latest_reading_timestamp: Optional[datetime] = None

    model_config = {"from_attributes": True}

