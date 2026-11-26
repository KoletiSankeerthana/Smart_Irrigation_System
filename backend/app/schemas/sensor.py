from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator
from app.utils.validation import (
    normalize_sensor_id,
    normalize_field_id,
    normalize_utc_timestamp,
    validate_sensor_measurements,
)


class SensorReadingCreate(BaseModel):
    sensor_id: str = Field(..., min_length=2, max_length=64, description="Unique registered sensor identifier")
    field_id: Optional[str] = Field(default=None, max_length=64, description="Optional field identifier for validation")
    soil_moisture: float = Field(..., description="Soil moisture percentage (0 to 100)")
    soil_temperature: Optional[float] = Field(default=None, description="Soil temperature in Celsius")
    air_temperature: Optional[float] = Field(default=None, description="Air temperature in Celsius")
    soil_ph: Optional[float] = Field(default=None, description="Soil pH (0 to 14)")
    reading_timestamp: str | datetime = Field(..., description="ISO-8601 timestamp (normalized to UTC)")
    sensor_status: Optional[str] = Field(default=None, description="Optional sensor online/offline update")
    notes: Optional[str] = Field(default=None, max_length=500)
    is_simulated: Optional[bool] = Field(default=True, description="Flag indicating simulated vs physical IoT reading")

    @field_validator("sensor_id")
    @classmethod
    def validate_and_normalize_sensor_id(cls, v: str) -> str:
        return normalize_sensor_id(v)

    @field_validator("field_id")
    @classmethod
    def validate_and_normalize_field_id(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v.strip():
            return normalize_field_id(v)
        return None

    @field_validator("reading_timestamp")
    @classmethod
    def validate_and_normalize_timestamp(cls, v: str | datetime) -> datetime:
        return normalize_utc_timestamp(v)

    def model_post_init(self, __context) -> None:
        validate_sensor_measurements(
            soil_moisture=self.soil_moisture,
            soil_temperature=self.soil_temperature,
            air_temperature=self.air_temperature,
            soil_ph=self.soil_ph,
        )


class SensorReadingResponse(BaseModel):
    reading_id: str
    sensor_id: str
    field_id: str
    soil_moisture: float
    soil_temperature: Optional[float] = None
    air_temperature: Optional[float] = None
    soil_ph: Optional[float] = None
    reading_timestamp: datetime
    notes: Optional[str] = None
    is_simulated: bool = True
    created_at: datetime
    field_name: Optional[str] = None
    humidity: Optional[float] = None

    model_config = {"from_attributes": True}


class SensorIngestionResult(BaseModel):
    status: str
    message: str
    reading: SensorReadingResponse
    field_name: Optional[str] = None
    moisture_condition: str
    is_simulated: bool = True


class HistoricalAnalyticsStats(BaseModel):
    total_readings: int
    avg_moisture: float
    min_moisture: float
    max_moisture: float
    avg_soil_temp: Optional[float] = None
    avg_air_temp: Optional[float] = None
    avg_humidity: Optional[float] = None
    latest_reading_moisture: Optional[float] = None
    latest_reading_timestamp: Optional[datetime] = None
    latest_sensor_id: Optional[str] = None
    latest_field_name: Optional[str] = None


class TimeSeriesDataPoint(BaseModel):
    reading_id: str
    timestamp: datetime
    formatted_time: str
    formatted_date: str
    field_id: str
    field_name: str
    sensor_id: str
    soil_moisture: float
    soil_temperature: Optional[float] = None
    air_temperature: Optional[float] = None
    soil_ph: Optional[float] = None
    humidity: Optional[float] = None
    is_simulated: bool = True
    notes: Optional[str] = None


class DailySensorActivity(BaseModel):
    date: str
    label: str
    count: int
    avg_moisture: float


class HistoricalAnalyticsResponse(BaseModel):
    statistics: HistoricalAnalyticsStats
    time_series: list[TimeSeriesDataPoint]
    daily_activity: list[DailySensorActivity]
    available_fields: list[dict]
    available_sensors: list[dict]
    metadata: dict

