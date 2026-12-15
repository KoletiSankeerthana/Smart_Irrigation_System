from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.sensor import Sensor, SensorReading
from app.schemas.iot import (
    IoTDeviceCreateRequest,
    IoTDeviceListResponse,
    IoTDeviceProvisionResponse,
    IoTDeviceResponse,
    IoTDeviceUpdateRequest,
)
from app.schemas.irrigation import (
    DeviceValveAckRequest,
    DeviceValveExecutionReportRequest,
    ValveCommandResponse,
)
from app.schemas.sensor import SensorIngestionResult, SensorReadingCreate
from app.services.sensor_service import SensorService, classify_sensor_effective_status
from app.services.valve_control_service import (
    acknowledge_device_command,
    poll_pending_device_command,
    report_device_valve_execution,
)
from app.utils.auth_dependency import get_current_farmer, get_optional_current_farmer
from app.utils.security import generate_device_key
from app.utils.validation import normalize_sensor_id

router = APIRouter(prefix="/api/iot", tags=["IoT Devices & Telemetry"])


def _build_device_response(db: Session, sensor: Sensor, field: Field) -> IoTDeviceResponse:
    latest = (
        db.query(SensorReading)
        .filter(SensorReading.sensor_id == sensor.sensor_id)
        .order_by(SensorReading.reading_timestamp.desc())
        .first()
    )
    latest_ts = latest.reading_timestamp if latest else None
    eff_status, is_stale = classify_sensor_effective_status(sensor.sensor_status, latest_ts)
    return IoTDeviceResponse(
        device_id=sensor.sensor_id,
        device_name=sensor.device_name or f"{sensor.sensor_id} ({field.field_name})",
        field_id=field.field_id,
        field_name=field.field_name,
        crop_type=field.crop_type,
        sensor_type=sensor.sensor_type,
        sensor_location=sensor.sensor_location,
        device_source=getattr(sensor, "device_source", None) or "physical",
        connection_status=eff_status,
        configured_status=sensor.sensor_status or "Online",
        is_stale=is_stale,
        firmware_version=sensor.firmware_version,
        last_heartbeat=sensor.last_heartbeat,
        latest_reading_timestamp=latest_ts,
        latest_soil_moisture=latest.soil_moisture if latest else None,
        latest_humidity=getattr(latest, "humidity", None) if latest else None,
        latest_reading_is_simulated=latest.is_simulated if latest else None,
        has_device_key=bool(getattr(sensor, "device_key_hash", None)),
        device_key_prefix=getattr(sensor, "device_key_prefix", None),
        created_at=sensor.created_at,
    )


def _get_owned_device(db: Session, device_id: str, farmer_id: str) -> tuple[Sensor, Field]:
    clean_id = normalize_sensor_id(device_id)
    sensor = db.query(Sensor).filter(Sensor.sensor_id == clean_id).first()
    if not sensor:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"IoT device '{clean_id}' not found.")
    field = db.query(Field).filter(Field.field_id == sensor.field_id).first()
    if not field or field.farmer_id != farmer_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You do not own the field associated with this device.",
        )
    return sensor, field


@router.get("/devices", response_model=IoTDeviceListResponse)
def list_iot_devices(
    field_id: Optional[str] = None,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """List registered IoT / ESP32 / Wokwi devices owned by the authenticated farmer."""
    query = (
        db.query(Sensor, Field)
        .join(Field, Sensor.field_id == Field.field_id)
        .filter(Field.farmer_id == current_farmer.farmer_id)
    )
    if field_id and field_id.strip():
        query = query.filter(Field.field_id == field_id.strip())
    rows = query.order_by(Sensor.created_at.desc(), Sensor.sensor_id.asc()).all()
    devices = [_build_device_response(db, sensor, field) for sensor, field in rows]
    return IoTDeviceListResponse(total=len(devices), devices=devices)


@router.post("/devices", response_model=IoTDeviceProvisionResponse, status_code=status.HTTP_201_CREATED)
def register_iot_device(
    payload: IoTDeviceCreateRequest,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Register an ESP32/Wokwi or physical IoT device mapped to an authenticated farmer's field.
    Issues a device API key once (stored hashed in PostgreSQL).
    """
    field = db.query(Field).filter(Field.field_id == payload.field_id).first()
    if not field:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Field '{payload.field_id}' not found.")
    if field.farmer_id != current_farmer.farmer_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: Cannot register a device onto another farmer's field.",
        )

    existing = db.query(Sensor).filter(Sensor.sensor_id == payload.device_id).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Device ID '{payload.device_id}' is already registered.",
        )

    raw_key, key_hash, key_prefix = generate_device_key()
    now = datetime.now(timezone.utc)
    sensor = Sensor(
        sensor_id=payload.device_id,
        field_id=field.field_id,
        device_name=payload.device_name,
        sensor_type=payload.sensor_type,
        sensor_location=payload.sensor_location,
        sensor_status=payload.connection_status,
        device_source=payload.device_source,
        device_key_hash=key_hash,
        device_key_prefix=key_prefix,
        firmware_version=payload.firmware_version,
        created_at=now,
        updated_at=now,
    )
    db.add(sensor)
    db.commit()
    db.refresh(sensor)

    return IoTDeviceProvisionResponse(
        device=_build_device_response(db, sensor, field),
        device_api_key=raw_key,
        note="Store this X-Device-Key securely in your ESP32/Wokwi configuration. It cannot be viewed again once closed.",
    )


@router.patch("/devices/{device_id}", response_model=IoTDeviceResponse)
def update_iot_device(
    device_id: str,
    payload: IoTDeviceUpdateRequest,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Update device metadata, connection status, or remap to another field owned by the authenticated farmer."""
    sensor, field = _get_owned_device(db, device_id, current_farmer.farmer_id)

    if payload.field_id is not None and payload.field_id != field.field_id:
        new_field = db.query(Field).filter(Field.field_id == payload.field_id).first()
        if not new_field:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Field '{payload.field_id}' not found.")
        if new_field.farmer_id != current_farmer.farmer_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: Cannot remap device to another farmer's field.",
            )
        sensor.field_id = new_field.field_id
        field = new_field

    if payload.device_name is not None:
        sensor.device_name = payload.device_name
    if payload.sensor_type is not None:
        sensor.sensor_type = payload.sensor_type
    if payload.sensor_location is not None:
        sensor.sensor_location = payload.sensor_location
    if payload.device_source is not None:
        sensor.device_source = payload.device_source
    if payload.connection_status is not None:
        sensor.sensor_status = payload.connection_status
    if payload.firmware_version is not None:
        sensor.firmware_version = payload.firmware_version

    sensor.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(sensor)
    return _build_device_response(db, sensor, field)


@router.post("/devices/{device_id}/rotate-key", response_model=IoTDeviceProvisionResponse)
def rotate_iot_device_key(
    device_id: str,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Generate a new X-Device-Key for the device, immediately revoking any previous key."""
    sensor, field = _get_owned_device(db, device_id, current_farmer.farmer_id)
    raw_key, key_hash, key_prefix = generate_device_key()
    sensor.device_key_hash = key_hash
    sensor.device_key_prefix = key_prefix
    sensor.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(sensor)

    return IoTDeviceProvisionResponse(
        device=_build_device_response(db, sensor, field),
        device_api_key=raw_key,
        note="Previous device key has been revoked. Update your ESP32/Wokwi firmware with this new X-Device-Key.",
    )


@router.delete("/devices/{device_id}")
def delete_iot_device(
    device_id: str,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Delete a registered IoT device owned by the authenticated farmer."""
    sensor, _ = _get_owned_device(db, device_id, current_farmer.farmer_id)
    db.delete(sensor)
    db.commit()
    return {"status": "success", "message": f"IoT device '{sensor.sensor_id}' removed."}


@router.post("/telemetry", response_model=SensorIngestionResult, status_code=status.HTTP_201_CREATED)
def ingest_iot_telemetry(
    payload: SensorReadingCreate,
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    x_device_key: Optional[str] = Header(default=None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
):
    """Authenticated REST ingestion endpoint designed for ESP32 / Wokwi / IoT nodes.
    Requires either a valid X-Device-Key header or an authenticated farmer Bearer token.
    """
    farmer_id = current_farmer.farmer_id if current_farmer else None
    return SensorService.ingest_reading(
        db,
        payload,
        farmer_id=farmer_id,
        device_key=x_device_key,
        require_auth=True,
    )


# ============================================================================
# Stage 15: Authenticated IoT Valve Command & Execution Reporting Endpoints
# ============================================================================

@router.get("/commands/pending")
def get_pending_device_commands(
    device_id: str,
    x_device_key: Optional[str] = Header(default=None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
):
    """Authenticated ESP32/Wokwi or physical device endpoint to poll pending valve commands."""
    return poll_pending_device_command(db=db, device_id=device_id, x_device_key=x_device_key)


@router.post("/commands/{command_id}/ack", response_model=ValveCommandResponse)
def post_device_command_ack(
    command_id: str,
    payload: DeviceValveAckRequest,
    x_device_key: Optional[str] = Header(default=None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
):
    """Authenticated device endpoint to acknowledge receipt/acceptance of a queued valve command."""
    return acknowledge_device_command(
        db=db,
        command_id=command_id,
        x_device_key=x_device_key,
        device_id=payload.device_id,
        accepted=payload.accepted,
        valve_state=payload.valve_state,
        message=payload.message,
    )


@router.post("/commands/report")
def post_device_valve_execution_report(
    payload: DeviceValveExecutionReportRequest,
    x_device_key: Optional[str] = Header(default=None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
):
    """Authenticated device endpoint reporting execution start, completion, failure, timeout, or state."""
    return report_device_valve_execution(
        db=db,
        x_device_key=x_device_key,
        device_id=payload.device_id,
        command_id=payload.command_id,
        event=payload.event,
        valve_state=payload.valve_state,
        actual_duration_seconds=payload.actual_duration_seconds,
        actual_water_liters=payload.actual_water_liters,
        message=payload.message,
    )
