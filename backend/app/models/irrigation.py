import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, DateTime, Boolean, Integer, ForeignKey, Index, Text
from sqlalchemy.orm import relationship
from app.database import Base


def generate_irrigation_id() -> str:
    return f"act-{uuid.uuid4().hex[:8]}"


class IrrigationHistory(Base):
    __tablename__ = "irrigation_history"
    __table_args__ = (
        Index("ix_irrigation_history_farmer_time", "farmer_id", "started_at"),
        Index("ix_irrigation_history_field_time", "field_id", "started_at"),
    )

    id = Column(String(64), primary_key=True, default=generate_irrigation_id, index=True)
    field_id = Column(String(64), ForeignKey("fields.field_id", ondelete="CASCADE"), nullable=False, index=True)
    farmer_id = Column(String(64), ForeignKey("farmers.farmer_id", ondelete="CASCADE"), nullable=True, index=True)
    field_name = Column(String(150), nullable=True)
    crop_name = Column(String(100), nullable=True)
    valve_zone = Column(String(120), nullable=False, default="Zone #1 - Drip Line")
    action = Column(String(50), nullable=False, default="start")  # start, stop
    mode = Column(String(50), nullable=False, default="simulation")  # "physical_iot" or "simulation"
    hardware_controller_id = Column(String(100), nullable=True)
    hardware_connected = Column(Boolean, nullable=False, default=False)
    status = Column(String(50), nullable=False, default="Running")  # Starting, Running, Completed, Failed, Stopped
    duration_minutes = Column(Integer, nullable=False, default=30)
    water_volume_liters = Column(Float, nullable=True)
    soil_moisture_before = Column(Float, nullable=True)
    soil_moisture_after = Column(Float, nullable=True)
    trigger_type = Column(String(80), nullable=False, default="Smart Alert Trigger")
    notes = Column(String(500), nullable=True)
    started_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    field = relationship("Field")
    farmer = relationship("Farmer")


def generate_schedule_id() -> str:
    return f"sch-{uuid.uuid4().hex[:10]}"


class IrrigationScheduleRecord(Base):
    """Persistent Stage 14 AI & Agronomic Irrigation Schedule Record."""

    __tablename__ = "irrigation_schedules"
    __table_args__ = (
        Index("ix_irrigation_schedules_farmer_status", "farmer_id", "status"),
        Index("ix_irrigation_schedules_field_date", "field_id", "scheduled_date"),
        Index("ix_irrigation_schedules_farmer_created", "farmer_id", "created_at"),
    )

    id = Column(String(64), primary_key=True, default=generate_schedule_id, index=True)
    farmer_id = Column(String(64), ForeignKey("farmers.farmer_id", ondelete="CASCADE"), nullable=False, index=True)
    field_id = Column(String(64), ForeignKey("fields.field_id", ondelete="CASCADE"), nullable=False, index=True)
    field_name = Column(String(150), nullable=False)
    crop_type = Column(String(80), nullable=True)
    growth_stage = Column(String(80), nullable=True)
    soil_type = Column(String(80), nullable=True)
    area_acres = Column(Float, nullable=True)

    scheduled_date = Column(String(16), nullable=False, index=True)
    time_slot = Column(String(80), nullable=False)
    recommended_start_time = Column(String(40), nullable=False)
    duration_minutes = Column(Integer, nullable=False, default=0)
    irrigation_method = Column(String(100), nullable=False, default="Precision Drip Irrigation")
    flow_rate_liters_per_min = Column(Float, nullable=True)

    # Lifecycle: scheduled, postponed, completed, cancelled, not_required, insufficient_data
    status = Column(String(32), nullable=False, default="scheduled", index=True)
    action = Column(String(64), nullable=False, default="SCHEDULED_TODAY")
    urgency = Column(String(24), nullable=False, default="LOW")
    irrigation_required = Column(Boolean, nullable=False, default=False)

    current_soil_moisture = Column(Float, nullable=True)
    threshold_min = Column(Float, nullable=True)
    threshold_max = Column(Float, nullable=True)
    is_stale_sensor = Column(Boolean, nullable=False, default=False)
    is_simulated_sensor = Column(Boolean, nullable=True)
    insufficient_data = Column(Boolean, nullable=False, default=False)

    weather_deferral = Column(Boolean, nullable=False, default=False)
    weather_available = Column(Boolean, nullable=False, default=False)
    weather_summary = Column(String(400), nullable=True)
    expected_precipitation_mm = Column(Float, nullable=True)
    rain_probability_pct = Column(Float, nullable=True)
    etc_mm = Column(Float, nullable=True)
    effective_rainfall_mm = Column(Float, nullable=True)
    soil_moisture_deficit_mm = Column(Float, nullable=True)
    application_efficiency = Column(Float, nullable=True)

    # Explicitly separated water accounting (never conflating recorded vs estimated vs ML)
    actual_recorded_water_liters = Column(Float, nullable=True)
    estimated_requirement_liters = Column(Float, nullable=True)
    ml_predicted_volume_liters = Column(Float, nullable=True)
    recommended_volume_liters = Column(Float, nullable=True)
    water_conserved_liters = Column(Float, nullable=False, default=0.0)

    # Explainability & ML Metadata
    decision_source = Column(String(64), nullable=False, default="agronomic_rules")
    model_name = Column(String(80), nullable=True)
    model_version = Column(String(32), nullable=True)
    prediction_timestamp = Column(DateTime(timezone=True), nullable=True)
    input_freshness = Column(String(32), nullable=False, default="unavailable")  # fresh, stale, unavailable
    ml_confidence_pct = Column(Float, nullable=True)
    fallback_reason = Column(String(300), nullable=True)
    explanation = Column(String(1000), nullable=False)
    localized_explanations_json = Column(String(3000), nullable=True)
    duplicate_prevented = Column(Boolean, nullable=False, default=False)
    overwatering_prevented = Column(Boolean, nullable=False, default=False)
    valve_active = Column(Boolean, nullable=False, default=False)
    source_reading_timestamp = Column(DateTime(timezone=True), nullable=True)
    recommendation_fingerprint = Column(String(128), nullable=True)

    completed_at = Column(DateTime(timezone=True), nullable=True)
    postponed_until = Column(DateTime(timezone=True), nullable=True)
    cancelled_at = Column(DateTime(timezone=True), nullable=True)
    status_reason = Column(String(300), nullable=True)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    field = relationship("Field")
    farmer = relationship("Farmer")


def generate_valve_command_id() -> str:
    return f"cmd-{uuid.uuid4().hex[:12]}"


class ValveCommandRecord(Base):
    """Persistent IoT valve command queue, acknowledgement, and execution audit table."""

    __tablename__ = "valve_commands"
    __table_args__ = (
        Index("ix_valve_commands_farmer_created", "farmer_id", "created_at"),
        Index("ix_valve_commands_field_status", "field_id", "status"),
        Index("ix_valve_commands_device_status", "device_id", "status"),
        Index("ix_valve_commands_idempotency", "idempotency_key"),
    )

    command_id = Column(String(64), primary_key=True, default=generate_valve_command_id, index=True)
    idempotency_key = Column(String(128), nullable=True)
    farmer_id = Column(String(64), ForeignKey("farmers.farmer_id", ondelete="CASCADE"), nullable=False, index=True)
    field_id = Column(String(64), ForeignKey("fields.field_id", ondelete="CASCADE"), nullable=False, index=True)
    device_id = Column(String(64), ForeignKey("sensors.sensor_id", ondelete="CASCADE"), nullable=False, index=True)
    schedule_id = Column(String(64), ForeignKey("irrigation_schedules.id", ondelete="SET NULL"), nullable=True)
    irrigation_history_id = Column(String(64), ForeignKey("irrigation_history.id", ondelete="SET NULL"), nullable=True)

    command_type = Column(String(32), nullable=False)  # OPEN, CLOSE, EMERGENCY_STOP
    trigger_mode = Column(String(32), nullable=False, default="manual")  # manual, scheduled_manual, automatic, emergency
    execution_source = Column(String(32), nullable=False, default="wokwi")  # wokwi, physical
    # Lifecycle: PENDING -> SENT -> ACKNOWLEDGED -> RUNNING -> COMPLETED | FAILED | TIMEOUT | CANCELLED | EMERGENCY_STOPPED
    status = Column(String(32), nullable=False, default="PENDING", index=True)

    requested_duration_seconds = Column(Integer, nullable=False, default=0)
    max_duration_seconds = Column(Integer, nullable=False, default=3600)
    target_volume_liters = Column(Float, nullable=True)
    actual_duration_seconds = Column(Integer, nullable=True)
    actual_water_liters = Column(Float, nullable=True)
    confirmed_by_farmer = Column(Boolean, nullable=False, default=False)

    safety_checks_json = Column(Text, nullable=True)
    reason = Column(String(400), nullable=True)
    failure_reason = Column(String(400), nullable=True)
    acknowledged_valve_state = Column(String(24), nullable=True)
    device_message = Column(String(300), nullable=True)

    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    field = relationship("Field")
    farmer = relationship("Farmer")
    device = relationship("Sensor")
