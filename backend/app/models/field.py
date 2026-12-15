import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, Integer, Boolean, Date, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


def generate_field_id() -> str:
    return f"fld-{uuid.uuid4().hex[:8]}"


class Field(Base):
    __tablename__ = "fields"

    field_id = Column(String(64), primary_key=True, default=generate_field_id, index=True)
    farmer_id = Column(String(64), ForeignKey("farmers.farmer_id", ondelete="CASCADE"), nullable=False, index=True)
    farm_name = Column(String(150), nullable=True)
    field_name = Column(String(150), nullable=False, index=True)
    location = Column(String(255), nullable=False)
    state = Column(String(100), nullable=False, index=True)
    district = Column(String(100), nullable=False, index=True)
    village = Column(String(100), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    gps_latitude = Column(Float, nullable=True)
    gps_longitude = Column(Float, nullable=True)
    area_acres = Column(Float, nullable=False)
    soil_type = Column(String(80), nullable=False)
    irrigation_type = Column(String(80), nullable=True, default="Drip")
    crop_type = Column(String(80), nullable=False, index=True)
    crop_variety = Column(String(100), nullable=True)
    sowing_date = Column(Date, nullable=True)
    growth_stage = Column(String(80), nullable=False)
    moisture_threshold_min = Column(Float, nullable=True)
    moisture_threshold_max = Column(Float, nullable=True)
    automation_enabled = Column(Boolean, nullable=False, default=False)
    max_irrigation_duration_minutes = Column(Integer, nullable=False, default=60)
    max_water_volume_liters = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    farmer = relationship("Farmer", back_populates="fields")
    sensors = relationship("Sensor", back_populates="field", cascade="all, delete-orphan")
    sensor_readings = relationship("SensorReading", back_populates="field", cascade="all, delete-orphan")
    weather_records = relationship("WeatherData", back_populates="field", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="field", cascade="all, delete-orphan")

