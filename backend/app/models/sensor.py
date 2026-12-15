import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, Integer, Date, DateTime, Boolean, ForeignKey, UniqueConstraint, Index
from sqlalchemy.orm import relationship
from app.database import Base


def generate_reading_id() -> str:
    return f"rdg-{uuid.uuid4().hex[:10]}"


class Sensor(Base):
    __tablename__ = "sensors"

    sensor_id = Column(String(64), primary_key=True, index=True)
    field_id = Column(String(64), ForeignKey("fields.field_id", ondelete="CASCADE"), nullable=False, index=True)
    device_name = Column(String(150), nullable=True)
    sensor_type = Column(String(120), nullable=False, default="Capacitive Soil Moisture Probe")
    installation_date = Column(Date, nullable=True)
    sensor_location = Column(String(200), nullable=True)
    sensor_status = Column(String(30), nullable=False, default="Online")
    device_source = Column(String(32), nullable=False, default="physical")
    device_key_hash = Column(String(128), nullable=True)
    device_key_prefix = Column(String(16), nullable=True)
    battery_level = Column(Float, nullable=True)
    signal_strength_dbm = Column(Float, nullable=True)
    firmware_version = Column(String(50), nullable=True, default="v2.1.4-iot")
    valve_state = Column(String(24), nullable=False, default="OFF")
    valve_gpio_pin = Column(Integer, nullable=True)
    last_valve_state_at = Column(DateTime(timezone=True), nullable=True)
    last_heartbeat = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=True)

    # Relationships
    field = relationship("Field", back_populates="sensors")
    readings = relationship("SensorReading", back_populates="sensor", cascade="all, delete-orphan")


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (
        UniqueConstraint("sensor_id", "reading_timestamp", name="uq_sensor_reading_timestamp"),
        Index("ix_sensor_readings_field_time", "field_id", "reading_timestamp"),
        Index("ix_sensor_readings_sensor_time", "sensor_id", "reading_timestamp"),
    )

    reading_id = Column(String(64), primary_key=True, default=generate_reading_id, index=True)
    sensor_id = Column(String(64), ForeignKey("sensors.sensor_id", ondelete="CASCADE"), nullable=False, index=True)
    field_id = Column(String(64), ForeignKey("fields.field_id", ondelete="CASCADE"), nullable=False, index=True)
    soil_moisture = Column(Float, nullable=False)
    soil_temperature = Column(Float, nullable=True)
    air_temperature = Column(Float, nullable=True)
    humidity = Column(Float, nullable=True)
    soil_ph = Column(Float, nullable=True)
    battery_level = Column(Float, nullable=True)
    reading_timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    source = Column(String(32), nullable=True)
    notes = Column(String(500), nullable=True)
    is_simulated = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    sensor = relationship("Sensor", back_populates="readings")
    field = relationship("Field", back_populates="sensor_readings")
