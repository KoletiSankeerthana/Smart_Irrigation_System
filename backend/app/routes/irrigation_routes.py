import logging
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.sensor import SensorReading
from app.models.irrigation import IrrigationHistory
from app.schemas.irrigation import (
    ValveTriggerRequest,
    ValveTriggerResponse,
    ValveStatusResponse,
    IrrigationHistoryItem,
    WaterUsagePeriodBucket,
    FieldWaterUsageSummary,
    WaterUsageAnalyticsResponse,
    ScheduleOptimizeRequest,
    ScheduleStatusUpdateRequest,
    IrrigationScheduleItemResponse,
    IrrigationScheduleListResponse,
    FieldAutomationConfigRequest,
    ValveCommandCreateRequest,
    EmergencyStopRequest,
    ValveCommandResponse,
    ValveControlOverviewResponse,
    SustainabilityAnalyticsResponse,
)
from app.services.sustainability_analytics_service import compute_sustainability_analytics
from app.services.irrigation_scheduler_service import (
    generate_and_persist_schedules,
    get_farmer_schedules,
    update_schedule_status,
)
from app.services.valve_control_service import (
    emergency_stop_valves,
    get_valve_control_overview,
    issue_valve_command,
    update_field_automation_config,
)
from app.services.weather_service import WeatherService
from app.utils.auth_dependency import get_current_farmer

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/irrigation", tags=["Irrigation Control & IoT Valves"])
analytics_router = APIRouter(prefix="/api/analytics", tags=["Analytics"])

VALID_HISTORY_PERIODS = {"daily", "weekly", "monthly", "24h", "7d", "14d", "30d", "all", "custom"}
VALID_WATER_PERIODS = {"daily", "weekly", "monthly", "all"}
VALID_WATER_WINDOWS = {"24h", "7d", "14d", "30d", "all", "custom"}


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _validate_date_window(start_date: Optional[datetime], end_date: Optional[datetime]) -> None:
    if start_date is not None and end_date is not None:
        if _ensure_utc(start_date) > _ensure_utc(end_date):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid date range: start_date must be earlier than or equal to end_date.",
            )


def _format_source_label(record: IrrigationHistory) -> str:
    if record.mode == "physical_iot":
        ctrl = f" ({record.hardware_controller_id})" if record.hardware_controller_id else ""
        return f"Physical IoT Valve{ctrl}"
    trigger = record.trigger_type or "Automated / Manual"
    return f"Simulated Valve ({trigger})"


@router.post("/valve/trigger", response_model=ValveTriggerResponse, status_code=status.HTTP_200_OK)
async def trigger_drip_valve(
    payload: ValveTriggerRequest,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """
    Trigger or stop an automated irrigation drip valve for a specific field owned by the authenticated farmer.
    Never fabricates water volume when actual metered/target quantity is omitted.
    """
    field_id = payload.field_id.strip()
    field = db.query(Field).filter(
        Field.field_id == field_id,
        Field.farmer_id == current_farmer.farmer_id,
    ).first()
    if not field:
        # Also try field_name search within owned fields
        field = db.query(Field).filter(
            Field.field_name.ilike(f"%{field_id}%"),
            Field.farmer_id == current_farmer.farmer_id,
        ).first()

    if not field:
        existing_other = db.query(Field).filter(Field.field_id == field_id).first()
        if existing_other:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: You do not own this agricultural field.",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Field '{payload.field_id}' was not found in registered fields.",
        )

    now_utc = datetime.now(timezone.utc)
    action = payload.action.lower().strip()

    # 1. STOP ACTION
    if action == "stop":
        active_valve = (
            db.query(IrrigationHistory)
            .filter(
                IrrigationHistory.field_id == field.field_id,
                IrrigationHistory.status.in_(["Starting", "Running"]),
            )
            .order_by(IrrigationHistory.started_at.desc())
            .first()
        )
        if not active_valve:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"No active valve cycle is currently running for {field.field_name}.",
            )

        active_valve.status = "Stopped"
        active_valve.completed_at = now_utc
        active_valve.notes = ((active_valve.notes or "") + " [Stopped by farmer]")[:500]
        db.commit()
        db.refresh(active_valve)

        try:
            from app.services.email_service import dispatch_irrigation_email_async
            dispatch_irrigation_email_async(field.farmer_id, active_valve.id, field.field_id)
        except Exception:
            pass

        return ValveTriggerResponse(
            success=True,
            activity_id=active_valve.id,
            field_id=field.field_id,
            field_name=field.field_name,
            crop_name=field.crop_type,
            valve_zone=active_valve.valve_zone,
            status="Stopped",
            mode=active_valve.mode,
            hardware_connected=active_valve.hardware_connected,
            hardware_controller_id=active_valve.hardware_controller_id,
            duration_minutes=active_valve.duration_minutes,
            water_volume_liters=active_valve.water_volume_liters,
            soil_moisture_before=active_valve.soil_moisture_before,
            started_at=active_valve.started_at,
            message=f"Irrigation valve successfully stopped for {field.field_name}.",
        )

    # 2. START ACTION - Check for duplicate active cycles
    active_cycle = (
        db.query(IrrigationHistory)
        .filter(
            IrrigationHistory.field_id == field.field_id,
            IrrigationHistory.status.in_(["Starting", "Running"]),
        )
        .order_by(IrrigationHistory.started_at.desc())
        .first()
    )
    if active_cycle:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Duplicate activation prevented: A valve cycle is already {active_cycle.status} "
                f"for {field.field_name} (Zone: {active_cycle.valve_zone}, Started: {active_cycle.started_at.strftime('%H:%M:%S UTC')}). "
                f"Stop the current cycle or wait for it to complete."
            ),
        )

    # 3. Check for physical IoT Valve Controller connectivity
    is_hardware = False
    controller_id: Optional[str] = None
    iot_url = getattr(settings, "IOT_VALVE_CONTROLLER_URL", "").strip()

    if iot_url:
        try:
            async with httpx.AsyncClient(timeout=1.5) as client:
                res = await client.post(
                    f"{iot_url.rstrip('/')}/api/valve/activate",
                    json={
                        "field_id": field.field_id,
                        "zone": payload.valve_zone or "Zone #1",
                        "duration_sec": payload.duration_minutes * 60,
                    },
                )
                if res.status_code in (200, 201, 202):
                    is_hardware = True
                    data = res.json() if res.headers.get("content-type", "").startswith("application/json") else {}
                    controller_id = data.get("controller_id", f"ESP32-VALVE-{field.field_id[-4:]}")
        except Exception as e:
            logger.info("Physical IoT valve controller not reachable (%s). Falling back to simulation mode.", e)
            is_hardware = False

    mode = "physical_iot" if is_hardware else "simulation"
    valve_zone = (payload.valve_zone or f"Zone #1 - {field.crop_type} Drip Line").strip()[:120]
    safe_trigger_type = (payload.trigger_reason or "Smart Alert Trigger").strip()[:80]
    safe_notes = f"Triggered via KrishiJal Smart Alerts. Execution Mode: {mode.upper()}"[:500]

    # Only store water volume when actually specified or metered
    duration = payload.duration_minutes or 30
    water_volume = round(float(payload.target_liters), 1) if payload.target_liters is not None else None

    # Latest soil moisture before triggering (never invent default moisture)
    latest_reading = (
        db.query(SensorReading)
        .filter(SensorReading.field_id == field.field_id)
        .order_by(SensorReading.reading_timestamp.desc())
        .first()
    )
    moisture_before = latest_reading.soil_moisture if latest_reading else None
    volume_note = f"{water_volume} L" if water_volume is not None else "metered volume unavailable"

    if is_hardware:
        msg = (
            f"Physical Hardware Activated: Signal dispatched and acknowledged by IoT Solenoid Controller "
            f"'{controller_id}' for {field.field_name} ({duration} mins, {volume_note})."
        )
    else:
        msg = (
            f"Simulation Mode: Virtual valve command dispatched for {field.field_name} "
            f"({duration} mins, {volume_note}). No physical IoT valve controller detected on local network."
        )

    # 4. Record action in irrigation history
    record = IrrigationHistory(
        field_id=field.field_id,
        farmer_id=field.farmer_id,
        field_name=field.field_name,
        crop_name=field.crop_type,
        valve_zone=valve_zone,
        action="start",
        mode=mode,
        hardware_controller_id=controller_id,
        hardware_connected=is_hardware,
        status="Running",
        duration_minutes=duration,
        water_volume_liters=water_volume,
        soil_moisture_before=moisture_before,
        trigger_type=safe_trigger_type,
        notes=safe_notes,
        started_at=now_utc,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    try:
        from app.services.alert_service import trigger_field_alert_evaluation_and_push
        trigger_field_alert_evaluation_and_push(db, field.farmer_id, field.field_id)
    except Exception:
        pass

    try:
        from app.services.email_service import dispatch_irrigation_email_async
        dispatch_irrigation_email_async(field.farmer_id, record.id, field.field_id)
    except Exception:
        pass

    return ValveTriggerResponse(
        success=True,
        activity_id=record.id,
        field_id=field.field_id,
        field_name=field.field_name,
        crop_name=field.crop_type,
        valve_zone=record.valve_zone,
        status="Running",
        mode=mode,
        hardware_connected=is_hardware,
        hardware_controller_id=controller_id,
        duration_minutes=duration,
        water_volume_liters=water_volume,
        soil_moisture_before=moisture_before,
        started_at=now_utc,
        message=msg,
    )


@router.get("/valve/status/{field_id}", response_model=ValveStatusResponse)
def get_valve_status(
    field_id: str,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Query current valve operational status for a field owned by the authenticated farmer."""
    field = db.query(Field).filter(Field.field_id == field_id.strip()).first()
    if not field:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Field '{field_id}' not found.",
        )
    if field.farmer_id != current_farmer.farmer_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You do not own this agricultural field.",
        )

    active_cycle = (
        db.query(IrrigationHistory)
        .filter(
            IrrigationHistory.field_id == field.field_id,
            IrrigationHistory.status.in_(["Starting", "Running"]),
        )
        .order_by(IrrigationHistory.started_at.desc())
        .first()
    )

    if not active_cycle:
        return ValveStatusResponse(
            field_id=field.field_id,
            field_name=field.field_name,
            valve_status="idle",
            mode="simulation",
            hardware_connected=False,
        )

    return ValveStatusResponse(
        field_id=field.field_id,
        field_name=field.field_name,
        valve_status=active_cycle.status,
        mode=active_cycle.mode,
        hardware_connected=active_cycle.hardware_connected,
        active_activity_id=active_cycle.id,
        duration_minutes=active_cycle.duration_minutes,
        water_volume_liters=active_cycle.water_volume_liters,
        started_at=active_cycle.started_at,
    )


@router.get("/history", response_model=List[IrrigationHistoryItem])
def get_irrigation_history(
    field_id: Optional[str] = Query(default=None, description="Optional field ID filter or 'all'"),
    period: Optional[str] = Query(default="all", description="Period filter: daily, weekly, monthly, all"),
    start_date: Optional[datetime] = Query(default=None, description="Filter cycles started on or after UTC datetime"),
    end_date: Optional[datetime] = Query(default=None, description="Filter cycles started on or before UTC datetime"),
    limit: int = Query(default=100, ge=1, le=500),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Retrieve authenticated farmer's historical irrigation and valve control records."""
    _validate_date_window(start_date, end_date)
    period_key = (period or "all").lower().strip()
    if period_key not in VALID_HISTORY_PERIODS and start_date is None and end_date is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid period '{period}'. Expected one of: daily, weekly, monthly, all.",
        )

    q = db.query(IrrigationHistory).filter(IrrigationHistory.farmer_id == current_farmer.farmer_id)

    if field_id and field_id.strip() and field_id.strip().lower() != "all":
        clean_fid = field_id.strip()
        target_field = db.query(Field).filter(Field.field_id == clean_fid).first()
        if not target_field:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Field '{clean_fid}' not found.")
        if target_field.farmer_id != current_farmer.farmer_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied: Field belongs to another farmer.")
        q = q.filter(IrrigationHistory.field_id == clean_fid)

    computed_start = _ensure_utc(start_date)
    computed_end = _ensure_utc(end_date)
    now_utc = datetime.now(timezone.utc)
    if computed_start is None and period_key not in ("all", "custom"):
        if period_key in ("daily", "24h"):
            computed_start = now_utc - timedelta(hours=24)
        elif period_key in ("weekly", "7d"):
            computed_start = now_utc - timedelta(days=7)
        elif period_key == "14d":
            computed_start = now_utc - timedelta(days=14)
        elif period_key in ("monthly", "30d"):
            computed_start = now_utc - timedelta(days=30)

    if computed_start is not None:
        q = q.filter(IrrigationHistory.started_at >= computed_start)
    if computed_end is not None:
        q = q.filter(IrrigationHistory.started_at <= computed_end)

    records = q.order_by(IrrigationHistory.started_at.desc()).limit(limit).all()
    items: List[IrrigationHistoryItem] = []
    for rec in records:
        item = IrrigationHistoryItem.model_validate(rec)
        item.source_label = _format_source_label(rec)
        items.append(item)
    return items


@analytics_router.get("/water-usage", response_model=WaterUsageAnalyticsResponse)
def get_water_usage_analytics(
    field_id: Optional[str] = Query(default=None, description="Optional field ID filter or 'all'"),
    period: str = Query(default="weekly", description="Aggregation bucket: daily, weekly, monthly, all"),
    date_range: Optional[str] = Query(default="all", description="Time window: 24h, 7d, 14d, 30d, all"),
    start_date: Optional[datetime] = Query(default=None, description="Filter on or after UTC datetime"),
    end_date: Optional[datetime] = Query(default=None, description="Filter on or before UTC datetime"),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """
    Aggregate actual recorded irrigation history into Daily, Weekly, or Monthly water usage
    and field-wise breakdown for the authenticated farmer.
    Never invents or estimates missing water quantities.
    """
    _validate_date_window(start_date, end_date)
    period_key = (period or "weekly").lower().strip()
    if period_key not in VALID_WATER_PERIODS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid period '{period}'. Expected one of: daily, weekly, monthly, all.",
        )

    window_key = (date_range or "all").lower().strip()
    if window_key not in VALID_WATER_WINDOWS and start_date is None and end_date is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid date_range '{date_range}'. Expected one of: 24h, 7d, 14d, 30d, all.",
        )

    farmer_fields = (
        db.query(Field)
        .filter(Field.farmer_id == current_farmer.farmer_id)
        .order_by(Field.field_name.asc())
        .all()
    )
    fields_by_id = {f.field_id: f for f in farmer_fields}

    if field_id and field_id.strip() and field_id.strip().lower() != "all":
        clean_fid = field_id.strip()
        if clean_fid not in fields_by_id:
            existing_other = db.query(Field).filter(Field.field_id == clean_fid).first()
            if existing_other:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: Field belongs to another farmer.",
                )
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Field '{clean_fid}' not found.")

    q = db.query(IrrigationHistory).filter(IrrigationHistory.farmer_id == current_farmer.farmer_id)
    if field_id and field_id.strip() and field_id.strip().lower() != "all":
        q = q.filter(IrrigationHistory.field_id == field_id.strip())

    computed_start = _ensure_utc(start_date)
    computed_end = _ensure_utc(end_date)
    now_utc = datetime.now(timezone.utc)
    if computed_start is None and window_key not in ("all", "custom"):
        if window_key == "24h":
            computed_start = now_utc - timedelta(hours=24)
        elif window_key == "7d":
            computed_start = now_utc - timedelta(days=7)
        elif window_key == "14d":
            computed_start = now_utc - timedelta(days=14)
        elif window_key == "30d":
            computed_start = now_utc - timedelta(days=30)

    if computed_start is not None:
        q = q.filter(IrrigationHistory.started_at >= computed_start)
    if computed_end is not None:
        q = q.filter(IrrigationHistory.started_at <= computed_end)

    records = q.order_by(IrrigationHistory.started_at.asc()).all()

    bucket_map: Dict[str, dict] = defaultdict(lambda: {
        "label": "",
        "total_liters": 0.0,
        "irrigation_count": 0,
        "completed_count": 0,
        "physical_iot_liters": 0.0,
        "simulation_liters": 0.0,
    })
    field_map: Dict[str, dict] = {}
    for f in farmer_fields:
        if field_id and field_id.strip() and field_id.strip().lower() != "all" and f.field_id != field_id.strip():
            continue
        field_map[f.field_id] = {
            "field_id": f.field_id,
            "field_name": f.field_name,
            "crop_type": f.crop_type,
            "total_liters": 0.0,
            "irrigation_count": 0,
            "total_duration_minutes": 0,
            "last_irrigated_at": None,
        }

    total_water = 0.0
    actual_iot_cycles = 0
    simulated_cycles = 0
    metered_cycles = 0

    for rec in records:
        started_utc = _ensure_utc(rec.started_at) or now_utc
        if period_key == "monthly":
            b_key = started_utc.strftime("%Y-%m")
            b_label = started_utc.strftime("%b %Y")
        elif period_key == "weekly":
            iso_year, iso_week, _ = started_utc.isocalendar()
            week_start = started_utc - timedelta(days=started_utc.weekday())
            b_key = f"{iso_year}-W{iso_week:02d}"
            b_label = f"Wk {week_start.strftime('%b %d')}"
        else:
            b_key = started_utc.strftime("%Y-%m-%d")
            b_label = started_utc.strftime("%b %d")

        liters = float(rec.water_volume_liters) if rec.water_volume_liters is not None else 0.0
        if rec.water_volume_liters is not None:
            metered_cycles += 1
        is_iot = rec.mode == "physical_iot"
        if is_iot:
            actual_iot_cycles += 1
        else:
            simulated_cycles += 1

        bucket = bucket_map[b_key]
        bucket["label"] = b_label
        bucket["irrigation_count"] += 1
        if rec.status in ("Completed", "Stopped", "Running"):
            bucket["completed_count"] += 1
        bucket["total_liters"] += liters
        if is_iot:
            bucket["physical_iot_liters"] += liters
        else:
            bucket["simulation_liters"] += liters

        total_water += liters

        if rec.field_id not in field_map:
            field_map[rec.field_id] = {
                "field_id": rec.field_id,
                "field_name": rec.field_name,
                "crop_type": rec.crop_name,
                "total_liters": 0.0,
                "irrigation_count": 0,
                "total_duration_minutes": 0,
                "last_irrigated_at": None,
            }
        fm = field_map[rec.field_id]
        fm["total_liters"] += liters
        fm["irrigation_count"] += 1
        fm["total_duration_minutes"] += int(rec.duration_minutes or 0)
        fm["last_irrigated_at"] = started_utc

    buckets = [
        WaterUsagePeriodBucket(
            period_key=k,
            label=v["label"],
            total_liters=round(v["total_liters"], 1),
            irrigation_count=v["irrigation_count"],
            completed_count=v["completed_count"],
            physical_iot_liters=round(v["physical_iot_liters"], 1),
            simulation_liters=round(v["simulation_liters"], 1),
        )
        for k, v in sorted(bucket_map.items(), key=lambda x: x[0])
    ]

    field_breakdown = [
        FieldWaterUsageSummary(
            field_id=v["field_id"],
            field_name=v["field_name"],
            crop_type=v["crop_type"],
            total_liters=round(v["total_liters"], 1),
            irrigation_count=v["irrigation_count"],
            total_duration_minutes=v["total_duration_minutes"],
            last_irrigated_at=v["last_irrigated_at"],
        )
        for v in field_map.values()
    ]

    has_recorded_water = metered_cycles > 0
    if len(records) == 0:
        availability_note = "No irrigation cycles or metered water logs have been recorded for the selected filters yet."
    elif not has_recorded_water:
        availability_note = (
            f"{len(records)} irrigation event(s) recorded without metered water volume. "
            "Water consumption figures remain marked unavailable rather than estimated."
        )
    elif metered_cycles < len(records):
        availability_note = (
            f"Aggregated from {metered_cycles} metered irrigation cycle(s) out of {len(records)} total cycle(s). "
            "Unmetered cycles are excluded from total volume."
        )
    else:
        availability_note = (
            f"Aggregated directly from {metered_cycles} recorded irrigation cycle(s) in PostgreSQL."
        )

    return WaterUsageAnalyticsResponse(
        period=period_key,
        total_water_liters=round(total_water, 1),
        recorded_cycles_count=len(records),
        actual_iot_cycles_count=actual_iot_cycles,
        simulated_cycles_count=simulated_cycles,
        has_recorded_water_data=has_recorded_water,
        data_availability_note=availability_note,
        buckets=buckets,
        field_breakdown=field_breakdown,
        available_fields=[
            {"field_id": f.field_id, "field_name": f.field_name, "crop_type": f.crop_type}
            for f in farmer_fields
        ],
    )


@analytics_router.get("/sustainability", response_model=SustainabilityAnalyticsResponse, status_code=status.HTTP_200_OK)
def get_sustainability_analytics(
    period: str = Query(default="weekly", description="Aggregation: daily, weekly, monthly, seasonal"),
    date_range: str = Query(default="all", description="Window: 24h, 7d, 14d, 30d, 90d, all, custom"),
    field_id: Optional[str] = Query(default=None),
    crop_type: Optional[str] = Query(default=None),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Return farmer-isolated water conservation, crop-wise usage, efficiency, and sustainability analytics."""
    return compute_sustainability_analytics(
        db=db,
        farmer=current_farmer,
        period=period,
        date_range=date_range,
        field_id=field_id,
        crop_type=crop_type,
        start_date=start_date,
        end_date=end_date,
    )


# ============================================================================
# Stage 14: Persistent Irrigation Schedule & Lifecycle Endpoints
# ============================================================================

@router.get("/schedules", response_model=IrrigationScheduleListResponse, status_code=status.HTTP_200_OK)
def list_irrigation_schedules(
    view: str = Query(default="upcoming", pattern="^(upcoming|history)$"),
    field_id: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Retrieve persistent upcoming schedules or schedule history for the authenticated farmer."""
    return get_farmer_schedules(
        db=db,
        farmer=current_farmer,
        field_id=field_id,
        view=view,
        status_filter=status_filter,
        limit=limit,
    )


@router.post("/schedules/optimize", response_model=IrrigationScheduleListResponse, status_code=status.HTTP_200_OK)
async def optimize_and_save_schedules(
    payload: Optional[ScheduleOptimizeRequest] = None,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Generate or refresh persistent irrigation schedules for the authenticated farmer."""
    target_field_id = payload.field_id if payload else None
    force_refresh = bool(payload.force_refresh) if payload else True
    fields_q = db.query(Field).filter(Field.farmer_id == current_farmer.farmer_id)
    if target_field_id:
        fields_q = fields_q.filter(Field.field_id == target_field_id)
    for f in fields_q.all():
        await WeatherService.ensure_fresh_weather_for_field(db, f)
    return generate_and_persist_schedules(
        db=db,
        farmer=current_farmer,
        field_id=target_field_id,
        force_refresh=force_refresh,
    )


@router.get(
    "/schedules/field/{field_id}",
    response_model=IrrigationScheduleItemResponse,
    status_code=status.HTTP_200_OK,
)
async def get_field_schedule_recommendation(
    field_id: str,
    refresh: bool = Query(default=False),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Retrieve or refresh the persistent irrigation schedule and explanation for one owned field."""
    if refresh:
        field_obj = db.query(Field).filter(Field.field_id == field_id, Field.farmer_id == current_farmer.farmer_id).first()
        if field_obj:
            await WeatherService.ensure_fresh_weather_for_field(db, field_obj)
    data = (
        generate_and_persist_schedules(db, current_farmer, field_id=field_id, force_refresh=refresh)
        if refresh
        else get_farmer_schedules(db, current_farmer, field_id=field_id, view="upcoming", limit=1)
    )
    items = data.get("schedules") or []
    if not items:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No irrigation schedule could be generated for this field.",
        )
    return items[0]


@router.patch(
    "/schedules/{schedule_id}/status",
    response_model=IrrigationScheduleItemResponse,
    status_code=status.HTTP_200_OK,
)
def patch_schedule_status(
    schedule_id: str,
    payload: ScheduleStatusUpdateRequest,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Mark a farmer-owned schedule completed, postponed, or cancelled."""
    return update_schedule_status(
        db=db,
        farmer_id=current_farmer.farmer_id,
        schedule_id=schedule_id,
        new_status=payload.status,
        reason=payload.reason,
        postponed_until=payload.postponed_until,
    )


# ============================================================================
# Stage 15: Safe IoT Valve Control & Automation Management Endpoints
# ============================================================================

@router.get("/valve/overview", response_model=ValveControlOverviewResponse, status_code=status.HTTP_200_OK)
def get_farmer_valve_overview(
    field_id: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Retrieve valve states, active commands, safety settings, and execution history for the authenticated farmer."""
    return get_valve_control_overview(db=db, farmer=current_farmer, field_id=field_id, limit=limit)


@router.post("/valve/commands", response_model=ValveCommandResponse, status_code=status.HTTP_201_CREATED)
def create_farmer_valve_command(
    payload: ValveCommandCreateRequest,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Validate safety rules and queue a persistent valve command (OPEN, CLOSE, EMERGENCY_STOP)."""
    return issue_valve_command(
        db=db,
        farmer=current_farmer,
        field_id=payload.field_id,
        command_type=payload.command_type,
        duration_minutes=payload.duration_minutes,
        target_volume_liters=payload.target_volume_liters,
        confirmed=payload.confirmed,
        trigger_mode=payload.trigger_mode,
        device_id=payload.device_id,
        schedule_id=payload.schedule_id,
        idempotency_key=payload.idempotency_key,
        reason=payload.reason,
    )


@router.post("/valve/emergency-stop", response_model=ValveCommandResponse, status_code=status.HTTP_200_OK)
def trigger_emergency_valve_stop(
    payload: Optional[EmergencyStopRequest] = None,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Immediately stop and override all pending/running valve commands for a field or all farmer fields."""
    return emergency_stop_valves(
        db=db,
        farmer=current_farmer,
        field_id=payload.field_id if payload else None,
        reason=payload.reason if payload else None,
    )


@router.patch("/fields/{field_id}/automation", status_code=status.HTTP_200_OK)
def configure_field_automation(
    field_id: str,
    payload: FieldAutomationConfigRequest,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Enable/disable automated valve execution and configure field safety caps."""
    updated = update_field_automation_config(
        db=db,
        farmer=current_farmer,
        field_id=field_id,
        automation_enabled=payload.automation_enabled,
        max_irrigation_duration_minutes=payload.max_irrigation_duration_minutes,
        max_water_volume_liters=payload.max_water_volume_liters,
    )
    return {
        "field_id": updated.field_id,
        "field_name": updated.field_name,
        "automation_enabled": bool(updated.automation_enabled),
        "max_irrigation_duration_minutes": int(updated.max_irrigation_duration_minutes),
        "max_water_volume_liters": updated.max_water_volume_liters,
    }
