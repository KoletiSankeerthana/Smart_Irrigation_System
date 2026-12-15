import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, Integer, DateTime, ForeignKey, Index, Text
from sqlalchemy.orm import relationship
from app.database import Base


def generate_alert_id() -> str:
    return f"alt-{uuid.uuid4().hex[:10]}"


class Alert(Base):
    """Persistent agronomic, sensor-health, weather, and ML alert lifecycle table."""

    __tablename__ = "alerts"
    __table_args__ = (
        Index("ix_alerts_farmer_status", "farmer_id", "status"),
        Index("ix_alerts_field_type_status", "field_id", "alert_type", "status"),
        Index("ix_alerts_created_at", "created_at"),
    )

    id = Column(String(64), primary_key=True, default=generate_alert_id, index=True)
    dedup_key = Column(String(128), nullable=False, index=True)
    farmer_id = Column(String(64), ForeignKey("farmers.farmer_id", ondelete="CASCADE"), nullable=False, index=True)
    field_id = Column(String(64), ForeignKey("fields.field_id", ondelete="CASCADE"), nullable=False, index=True)
    field_name = Column(String(150), nullable=True)
    sensor_id = Column(String(64), nullable=True)

    # Alert classification & severity
    alert_type = Column(String(64), nullable=False)  # low_moisture, overwatering_risk, stale_sensor, missing_sensor, offline_sensor, invalid_sensor, ml_irrigation_risk, weather_rain, weather_heat
    category = Column(String(64), nullable=False)    # low_moisture, overwatering_warning, sensor_disconnected, irrigation_recommendation, drought_risk
    severity = Column(String(32), nullable=False, default="medium")  # critical, high, medium, low
    source = Column(String(32), nullable=False, default="rule")  # "rule" or "ml"

    # Details & grounding
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    recommended_action = Column(String(300), nullable=True)
    action_label = Column(String(80), nullable=True)

    current_moisture = Column(Float, nullable=True)
    threshold_min = Column(Float, nullable=True)
    threshold_max = Column(Float, nullable=True)
    ml_model_name = Column(String(100), nullable=True)
    ml_confidence_pct = Column(Float, nullable=True)
    ml_probability = Column(Float, nullable=True)
    ml_recommended_liters = Column(Float, nullable=True)

    # Lifecycle: active, acknowledged, resolved, dismissed
    status = Column(String(32), nullable=False, default="active", index=True)
    detected_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    last_detected_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    last_trigger_signature = Column(String(128), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    dismissed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    field = relationship("Field", back_populates="alerts")
    farmer = relationship("Farmer")


class MonitorCycleRun(Base):
    """Persisted execution record for each global background monitoring cycle."""

    __tablename__ = "monitor_cycle_runs"
    __table_args__ = (
        Index("ix_monitor_cycle_runs_started_at", "started_at"),
    )

    id = Column(String(64), primary_key=True, index=True)
    status = Column(String(32), nullable=False, default="running", index=True)  # running, success, partial_error, failed
    interval_seconds = Column(Float, nullable=False, default=60.0)
    started_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    finished_at = Column(DateTime(timezone=True), nullable=True)
    duration_ms = Column(Float, nullable=True)
    errors_count = Column(Integer, nullable=False, default=0)
    error_summary = Column(String(300), nullable=True)


class MonitorFarmerCycleSummary(Base):
    """Persisted per-farmer summary for each background monitoring cycle (strictly farmer-isolated)."""

    __tablename__ = "monitor_farmer_cycles"
    __table_args__ = (
        Index("ix_monitor_farmer_cycles_farmer_time", "farmer_id", "started_at"),
    )

    id = Column(String(64), primary_key=True, index=True)
    cycle_id = Column(String(64), ForeignKey("monitor_cycle_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    farmer_id = Column(String(64), ForeignKey("farmers.farmer_id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(32), nullable=False, default="success")  # success, error
    fields_checked = Column(Integer, nullable=False, default=0)
    alerts_created = Column(Integer, nullable=False, default=0)
    alerts_updated = Column(Integer, nullable=False, default=0)
    alerts_resolved = Column(Integer, nullable=False, default=0)
    pushes_sent = Column(Integer, nullable=False, default=0)
    pushes_failed = Column(Integer, nullable=False, default=0)
    pushes_removed_invalid = Column(Integer, nullable=False, default=0)
    pushes_skipped_duplicate = Column(Integer, nullable=False, default=0)
    emails_sent = Column(Integer, nullable=False, default=0)
    emails_failed = Column(Integer, nullable=False, default=0)
    emails_skipped = Column(Integer, nullable=False, default=0)
    telegram_sent = Column(Integer, nullable=False, default=0)
    telegram_failed = Column(Integer, nullable=False, default=0)
    telegram_skipped = Column(Integer, nullable=False, default=0)
    errors_count = Column(Integer, nullable=False, default=0)
    error_message = Column(String(300), nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), index=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)

    farmer = relationship("Farmer")
