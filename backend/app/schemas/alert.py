from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class AlertItemResponse(BaseModel):
    id: str
    db_id: str
    dedup_key: str
    fieldId: str
    fieldName: Optional[str] = None
    sensorId: Optional[str] = None
    type: str
    alertType: str
    category: str
    severity: str  # critical, high, medium, low
    source: str    # rule, ml
    sourceLabel: str
    title: str
    message: str
    recommendedAction: Optional[str] = None
    actionLabel: Optional[str] = None
    status: str    # active, acknowledged, resolved, dismissed
    isRead: bool = False
    timestamp: str
    lastDetectedAt: Optional[str] = None
    createdAt: Optional[str] = None
    acknowledgedAt: Optional[str] = None
    resolvedAt: Optional[str] = None
    dismissedAt: Optional[str] = None
    currentMoisture: Optional[float] = None
    thresholdMin: Optional[float] = None
    thresholdMax: Optional[float] = None
    mlModelName: Optional[str] = None
    mlConfidencePct: Optional[float] = None
    mlProbability: Optional[float] = None
    mlRecommendedLiters: Optional[float] = None


class AlertSummaryResponse(BaseModel):
    farmer_id: str
    generated_at: str
    ml_available: bool = True
    total_alerts: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    warning_count: int
    active_count: int
    acknowledged_count: int
    resolved_count: int
    dismissed_count: int
    alerts: List[AlertItemResponse]


class AlertActionRequest(BaseModel):
    note: Optional[str] = Field(default=None, max_length=250)


class AlertLifecycleActionResponse(BaseModel):
    success: bool
    alert_id: str
    status: str
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    dismissed_at: Optional[datetime] = None
    message: str


class MonitorActivityItemResponse(BaseModel):
    id: str
    cycle_id: str
    status: str
    fields_checked: int
    alerts_created: int
    alerts_updated: int
    alerts_resolved: int
    pushes_sent: int
    pushes_failed: int
    pushes_removed_invalid: int
    pushes_skipped_duplicate: int
    emails_sent: int = 0
    emails_failed: int = 0
    emails_skipped: int = 0
    telegram_sent: int = 0
    telegram_failed: int = 0
    telegram_skipped: int = 0
    errors_count: int
    error_message: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None


class MonitorStatusResponse(BaseModel):
    enabled: bool
    running: bool
    worker_status: str  # running, stopped, error
    cycle_in_progress: bool
    interval_seconds: float
    initial_delay_seconds: float
    cycles_completed: int
    started_at: Optional[str] = None
    stopped_at: Optional[str] = None
    last_successful_at: Optional[str] = None
    last_cycle_started_at: Optional[str] = None
    last_cycle_finished_at: Optional[str] = None
    next_scheduled_at: Optional[str] = None
    last_error: Optional[str] = None
    has_farmer_history: bool
    last_cycle_fields_checked: int
    last_cycle_alerts_created: int
    last_cycle_alerts_updated: int
    last_cycle_alerts_resolved: int
    last_cycle_pushes_sent: int
    last_cycle_pushes_failed: int
    last_cycle_pushes_removed_invalid: int
    last_cycle_pushes_skipped_duplicate: int
    last_cycle_emails_sent: int = 0
    last_cycle_emails_failed: int = 0
    last_cycle_emails_skipped: int = 0
    last_cycle_telegram_sent: int = 0
    last_cycle_telegram_failed: int = 0
    last_cycle_telegram_skipped: int = 0
    telegram_total_sent: int = 0
    telegram_total_failed: int = 0
    telegram_total_skipped: int = 0
    telegram_last_successful_at: Optional[str] = None
    last_cycle_errors: int
    valve_commands_sent: int = 0
    valve_commands_acknowledged: int = 0
    valve_commands_completed: int = 0
    valve_commands_failed: int = 0
    valve_commands_timeout: int = 0
    recent_history: List[MonitorActivityItemResponse]
