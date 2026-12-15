import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, DateTime, Boolean, ForeignKey, Index
from sqlalchemy.orm import relationship
from app.database import Base


def generate_weather_id() -> str:
    return f"wth-{uuid.uuid4().hex[:10]}"


class WeatherData(Base):
    __tablename__ = "weather_data"
    __table_args__ = (
        Index("ix_weather_data_field_time", "field_id", "forecast_timestamp"),
    )

    weather_id = Column(String(64), primary_key=True, default=generate_weather_id, index=True)
    field_id = Column(String(64), ForeignKey("fields.field_id", ondelete="CASCADE"), nullable=False, index=True)
    temperature = Column(Float, nullable=False)
    feels_like = Column(Float, nullable=True)
    temp_min = Column(Float, nullable=True)
    temp_max = Column(Float, nullable=True)
    humidity = Column(Float, nullable=False)
    rainfall_probability = Column(Float, nullable=False)
    expected_precipitation_mm = Column(Float, nullable=True, default=0.0)
    wind_speed = Column(Float, nullable=False)
    weather_condition = Column(String(100), nullable=False)
    weather_icon = Column(String(50), nullable=True)
    et0_mm = Column(Float, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    sunrise = Column(String(64), nullable=True)
    sunset = Column(String(64), nullable=True)
    forecast_timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    is_live = Column(Boolean, default=False, nullable=False)
    provider = Column(String(50), default="openweathermap", nullable=False)
    location_name = Column(String(150), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    field = relationship("Field", back_populates="weather_records")
