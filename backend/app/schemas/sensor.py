from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator, model_validator
from app.utils.validation import (
    normalize_sensor_id,
    normalize_field_id,
    normalize_telemetry_source,
    normalize_utc_timestamp,
    validate_not_future_timestamp,
    validate_sensor_measurements,
)


class SensorReadingCreate(BaseModel):
    sensor_id: Optional[str] = Field(default=None, min_length=2, max_length=64, description="Unique registered sensor/device identifier")
    device_id: Optional[str] = Field(default=None, min_length=2, max_length=64, description="Alias for sensor_id used by ESP32/Wokwi firmware")
    field_id: Optional[str] = Field(default=None, max_length=64, description="Registered field identifier")
    sensor_type: Optional[str] = Field(default=None, max_length=120, description="Optional reported sensor type")
    soil_moisture: Optional[float] = Field(default=None, description="Soil moisture percentage (0 to 100)")
    moisture_percentage: Optional[float] = Field(default=None, description="Alias for soil_moisture used by ESP32/Wokwi firmware")
    soil_temperature: Optional[float] = Field(default=None, description="Soil temperature in Celsius")
    air_temperature: Optional[float] = Field(default=None, description="Air temperature in Celsius")
    temperature: Optional[float] = Field(default=None, description="Alias for air_temperature")
    humidity: Optional[float] = Field(default=None, description="Relative air humidity percentage (0 to 100)")
    soil_ph: Optional[float] = Field(default=None, description="Soil pH (0 to 14)")
    reading_timestamp: Optional[str | datetime] = Field(default=None, description="ISO-8601 timestamp (normalized to UTC)")
    timestamp: Optional[str | datetime] = Field(default=None, description="Alias for reading_timestamp")
    sensor_status: Optional[str] = Field(default=None, description="Optional sensor online/offline update")
    notes: Optional[str] = Field(default=None, max_length=500)
    source: Optional[str] = Field(default=None, max_length=32, description="Telemetry origin: physical, wokwi, simulated, manual")
    is_simulated: Optional[bool] = Field(default=None, description="Flag indicating simulated vs physical IoT reading")

    @field_validator("sensor_id", "device_id")
    @classmethod
    def validate_and_normalize_sensor_id(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v.strip():
            return normalize_sensor_id(v)
        return None

    @field_validator("field_id")
    @classmethod
    def validate_and_normalize_field_id(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v.strip():
            return normalize_field_id(v)
        return None

    @field_validator("source")
    @classmethod
    def validate_source(cls, v: Optional[str]) -> Optional[str]:
        return normalize_telemetry_source(v)

    @model_validator(mode="after")
    def finalize_and_validate(self):
        # 1. Resolve canonical sensor_id from sensor_id / device_id
        if self.sensor_id and self.device_id and self.sensor_id != self.device_id:
            raise ValueError(f"Conflicting sensor_id '{self.sensor_id}' and device_id '{self.device_id}'.")
        resolved_sensor_id = self.sensor_id or self.device_id
        if not resolved_sensor_id:
            raise ValueError("sensor_id or device_id is required.")
        self.sensor_id = resolved_sensor_id

        # 2. Resolve moisture percentage without ever silently defaulting None to 0
        if (
            self.soil_moisture is not None
            and self.moisture_percentage is not None
            and abs(float(self.soil_moisture) - float(self.moisture_percentage)) > 1e-6
        ):
            raise ValueError("Conflicting soil_moisture and moisture_percentage values.")
        resolved_moisture = self.soil_moisture if self.soil_moisture is not None else self.moisture_percentage
        if resolved_moisture is None:
            raise ValueError("soil_moisture (or moisture_percentage) is required and cannot default to 0.")
        self.soil_moisture = float(resolved_moisture)

        # 3. Resolve ambient temperature alias
        if self.air_temperature is None and self.temperature is not None:
            self.air_temperature = float(self.temperature)

        # 4. Resolve and validate UTC timestamp (reject future drift > 5 minutes)
        raw_ts = self.reading_timestamp if self.reading_timestamp is not None else self.timestamp
        if raw_ts is None:
            raise ValueError("reading_timestamp (or timestamp) is required.")
        normalized_ts = normalize_utc_timestamp(raw_ts)
        validate_not_future_timestamp(normalized_ts)
        self.reading_timestamp = normalized_ts

        # 5. Enforce honest physical vs simulated provenance (Wokwi is always simulated)
        if self.source in ("wokwi", "simulated"):
            if self.is_simulated is False:
                raise ValueError(
                    f"Telemetry with source='{self.source}' cannot be marked as is_simulated=false."
                )
            self.is_simulated = True
        elif self.source == "physical":
            if self.is_simulated is True:
                raise ValueError("Telemetry with source='physical' conflicts with is_simulated=true.")
            self.is_simulated = False
        else:
            if self.is_simulated is None:
                self.is_simulated = True
            if self.source is None:
                self.source = "simulated" if self.is_simulated else "physical"

        validate_sensor_measurements(
            soil_moisture=self.soil_moisture,
            soil_temperature=self.soil_temperature,
            air_temperature=self.air_temperature,
            soil_ph=self.soil_ph,
            humidity=self.humidity,
        )
        return self


class SensorReadingResponse(BaseModel):
    reading_id: str
    sensor_id: str
    field_id: str
    soil_moisture: float
    soil_temperature: Optional[float] = None
    air_temperature: Optional[float] = None
    soil_ph: Optional[float] = None
    reading_timestamp: datetime
    source: Optional[str] = None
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
    actual_readings_count: int = 0
    simulated_readings_count: int = 0
    latest_reading_is_stale: bool = False
    latest_reading_age_hours: Optional[float] = None
    stale_warning: Optional[str] = None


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


class SensorDiagnosticsResponse(BaseModel):
    sensor_id: str
    field_id: Optional[str] = None
    field_name: Optional[str] = None
    sensor_type: str = "Capacitive FMCW Soil Probe"
    sensor_location: Optional[str] = None
    connectivity_status: str  # "Online", "Offline", "Unavailable"
    hardware_mode: str        # "physical_hardware" or "simulation"
    last_heartbeat: Optional[datetime] = None
    minutes_since_heartbeat: Optional[float] = None
    battery_level: Optional[float] = None
    battery_status: str
    signal_strength_dbm: Optional[float] = None
    firmware_version: Optional[str] = None
    latest_soil_moisture: Optional[float] = None
    latest_soil_temperature: Optional[float] = None
    latest_soil_ph: Optional[float] = None
    troubleshooting_recommendations: list[str] = []


