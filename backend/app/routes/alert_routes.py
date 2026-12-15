"""Intelligent Rule-Based & ML Alerts API for KrishiJal Smart Irrigation System.

Provides authenticated, farmer-scoped endpoints for:
- Real-time rule & ML alert evaluation with PostgreSQL lifecycle persistence
- Alert history & filtering (status, severity, field, source)
- Lifecycle actions: acknowledge, resolve, dismiss
"""
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.farmer import Farmer
from app.schemas.alert import (
    AlertActionRequest,
    AlertLifecycleActionResponse,
    AlertSummaryResponse,
    MonitorStatusResponse,
)
from app.services.alert_service import evaluate_and_list_alerts, transition_alert_status
from app.utils.auth_dependency import get_current_farmer

router = APIRouter(prefix="/api/alerts", tags=["Alerts"])


def evaluate_farmer_alerts(db: Session, farmer_id: str, field_id: Optional[str] = None) -> Dict[str, Any]:
    """Compatibility wrapper for internal services (e.g. AI context grounding)."""
    farmer = db.query(Farmer).filter(Farmer.farmer_id == farmer_id).first()
    if not farmer:
        return {
            "farmer_id": farmer_id,
            "generated_at": "",
            "ml_available": True,
            "total_alerts": 0,
            "critical_count": 0,
            "high_count": 0,
            "medium_count": 0,
            "low_count": 0,
            "warning_count": 0,
            "active_count": 0,
            "acknowledged_count": 0,
            "resolved_count": 0,
            "dismissed_count": 0,
            "alerts": [],
        }
    return evaluate_and_list_alerts(
        db=db,
        farmer=farmer,
        field_id=field_id,
        status_filter="open",
    )


@router.get("/active", response_model=AlertSummaryResponse)
def get_active_alerts(
    field_id: Optional[str] = Query(default=None, description="Optional field ID filter"),
    severity: str = Query(default="all", description="Severity filter: all, critical, high, medium, low"),
    source: str = Query(default="all", description="Source filter: all, rule, ml"),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Evaluate telemetry & ML predictions and return active/acknowledged alerts for the authenticated farmer."""
    return evaluate_and_list_alerts(
        db=db,
        farmer=current_farmer,
        field_id=field_id,
        status_filter="open",
        severity_filter=severity,
        source_filter=source,
    )


@router.get("", response_model=AlertSummaryResponse)
@router.get("/", response_model=AlertSummaryResponse, include_in_schema=False)
def list_farmer_alerts(
    field_id: Optional[str] = Query(default=None, description="Optional field ID filter or 'all'"),
    status: str = Query(default="all", description="Lifecycle status filter: all, active, acknowledged, resolved, dismissed"),
    severity: str = Query(default="all", description="Severity filter: all, critical, high, medium, low"),
    source: str = Query(default="all", description="Source filter: all, rule, ml"),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Evaluate latest conditions, reconcile persisted alerts, and return filtered alert history."""
    return evaluate_and_list_alerts(
        db=db,
        farmer=current_farmer,
        field_id=field_id,
        status_filter=status,
        severity_filter=severity,
        source_filter=source,
    )


@router.post("/{alert_id}/acknowledge", response_model=AlertLifecycleActionResponse)
def acknowledge_alert(
    alert_id: str,
    payload: Optional[AlertActionRequest] = None,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Acknowledge an active alert owned by the authenticated farmer."""
    _ = payload
    updated = transition_alert_status(db, current_farmer, alert_id, "acknowledged")
    return AlertLifecycleActionResponse(
        success=True,
        alert_id=updated.dedup_key if updated.status in ("active", "acknowledged") else updated.id,
        status=updated.status,
        acknowledged_at=updated.acknowledged_at,
        resolved_at=updated.resolved_at,
        dismissed_at=updated.dismissed_at,
        message="Alert acknowledged.",
    )


@router.post("/{alert_id}/resolve", response_model=AlertLifecycleActionResponse)
def resolve_alert(
    alert_id: str,
    payload: Optional[AlertActionRequest] = None,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Manually mark a farmer alert as resolved while preserving historical audit timestamps."""
    _ = payload
    updated = transition_alert_status(db, current_farmer, alert_id, "resolved")
    return AlertLifecycleActionResponse(
        success=True,
        alert_id=updated.id,
        status=updated.status,
        acknowledged_at=updated.acknowledged_at,
        resolved_at=updated.resolved_at,
        dismissed_at=updated.dismissed_at,
        message="Alert marked as resolved.",
    )


@router.post("/{alert_id}/dismiss", response_model=AlertLifecycleActionResponse)
def dismiss_alert(
    alert_id: str,
    payload: Optional[AlertActionRequest] = None,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Dismiss an alert for the authenticated farmer without deleting its historical record."""
    _ = payload
    updated = transition_alert_status(db, current_farmer, alert_id, "dismissed")
    return AlertLifecycleActionResponse(
        success=True,
        alert_id=updated.id,
        status=updated.status,
        acknowledged_at=updated.acknowledged_at,
        resolved_at=updated.resolved_at,
        dismissed_at=updated.dismissed_at,
        message="Alert dismissed.",
    )


@router.get("/monitor/status", response_model=MonitorStatusResponse)
def get_background_monitor_status(
    limit: int = Query(default=10, ge=1, le=20, description="Recent farmer monitoring history limit"),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Return authenticated, farmer-scoped background monitoring status & execution history."""
    from app.services.alert_monitor import get_farmer_alert_monitor_status
    return get_farmer_alert_monitor_status(db=db, farmer_id=current_farmer.farmer_id, history_limit=limit)
