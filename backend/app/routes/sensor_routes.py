from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, Header, Query, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.farmer import Farmer
from app.models.field import Field
from app.utils.auth_dependency import get_current_farmer, get_optional_current_farmer
from app.schemas.sensor import (
    SensorReadingCreate,
    SensorReadingResponse,
    SensorIngestionResult,
    HistoricalAnalyticsResponse,
    SensorDiagnosticsResponse,
)
from app.services.sensor_service import SensorService

router = APIRouter(tags=["Sensors & Telemetry"])


@router.post(
    "/api/sensors/data",
    response_model=SensorIngestionResult,
    status_code=status.HTTP_201_CREATED,
)
@router.post(
    "/api/sensors/readings",
    response_model=SensorIngestionResult,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
def ingest_sensor_data(
    payload: SensorReadingCreate,
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    x_device_key: Optional[str] = Header(default=None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
):
    """
    Ingest incoming IoT/manual sensor telemetry:
    - Authenticates via farmer JWT Bearer token or registered X-Device-Key
    - Validates sensor/device registration and field mapping
    - Validates moisture (0-100%), humidity (0-100%), temperature, pH (0-14), and UTC timestamp
    - Prevents duplicate submissions at identical timestamps
    - Preserves all historical readings in PostgreSQL
    - Clearly distinguishes Wokwi/simulated vs physical sensor readings
    """
    farmer_id = current_farmer.farmer_id if current_farmer else None
    return SensorService.ingest_reading(
        db,
        payload,
        farmer_id=farmer_id,
        device_key=x_device_key,
    )


@router.get("/api/sensors/data/{sensor_id}", response_model=List[SensorReadingResponse])
def get_sensor_history(
    sensor_id: str,
    start_date: Optional[datetime] = Query(default=None, description="Filter readings on or after UTC datetime"),
    end_date: Optional[datetime] = Query(default=None, description="Filter readings on or before UTC datetime"),
    limit: int = Query(default=100, ge=1, le=1000),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Retrieve historical readings for a specific registered sensor with optional date range.
    Enforces authenticated farmer ownership.
    """
    return SensorService.get_readings_by_sensor(
        db,
        sensor_id,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        farmer_id=current_farmer.farmer_id,
    )


@router.get("/api/fields/{field_id}/sensor-readings", response_model=List[SensorReadingResponse])
def get_field_sensor_readings(
    field_id: str,
    start_date: Optional[datetime] = Query(default=None, description="Filter readings on or after UTC datetime"),
    end_date: Optional[datetime] = Query(default=None, description="Filter readings on or before UTC datetime"),
    limit: int = Query(default=100, ge=1, le=1000),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Retrieve historical sensor readings associated with a specific field with optional date range.
    Enforces authenticated farmer ownership.
    """
    return SensorService.get_readings_by_field(
        db,
        field_id,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        farmer_id=current_farmer.farmer_id,
    )


@router.get("/api/sensors/latest/{field_id}", response_model=SensorReadingResponse)
def get_latest_field_sensor_reading(
    field_id: str,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Retrieve the latest sensor reading for a specific field.
    Enforces authenticated farmer ownership.
    """
    return SensorService.get_latest_reading_by_field(db, field_id, farmer_id=current_farmer.farmer_id)


@router.get("/api/sensors/readings", response_model=List[SensorReadingResponse])
def get_all_sensor_readings(
    field_id: Optional[str] = Query(default=None, description="Optional field ID filter or 'all'"),
    sensor_id: Optional[str] = Query(default=None, description="Optional sensor ID filter or 'all'"),
    start_date: Optional[datetime] = Query(default=None, description="Filter readings on or after UTC datetime"),
    end_date: Optional[datetime] = Query(default=None, description="Filter readings on or before UTC datetime"),
    limit: int = Query(default=500, ge=1, le=2000),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Retrieve historical sensor readings across authenticated farmer's fields and sensors with date filters."""
    return SensorService.get_all_readings(
        db,
        field_id=field_id,
        sensor_id=sensor_id,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        farmer_id=current_farmer.farmer_id,
    )


@router.get("/api/analytics/historical", response_model=HistoricalAnalyticsResponse)
def get_historical_analytics(
    field_id: Optional[str] = Query(default=None, description="Field filter ('all' or specific field ID)"),
    sensor_id: Optional[str] = Query(default=None, description="Sensor filter ('all' or specific sensor ID)"),
    date_range: Optional[str] = Query(default="14d", description="Pre-defined range: daily, weekly, monthly, 24h, 7d, 14d, 30d, all"),
    start_date: Optional[datetime] = Query(default=None, description="Custom start datetime"),
    end_date: Optional[datetime] = Query(default=None, description="Custom end datetime"),
    limit: int = Query(default=1000, ge=1, le=5000),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """
    Returns comprehensive historical analytics backed by PostgreSQL for the authenticated farmer:
    - Soil moisture, temperature, and humidity time-series
    - Aggregated historical statistics (total, avg, min, max, actual vs simulated, stale warning)
    - Sensor daily activity packet frequency
    - Available fields and sensors for filter dropdowns
    """
    return SensorService.get_historical_analytics(
        db,
        field_id=field_id,
        sensor_id=sensor_id,
        date_range=date_range,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        farmer_id=current_farmer.farmer_id,
    )


@router.get("/api/sensors/diagnostics/{identifier}", response_model=SensorDiagnosticsResponse)
def get_sensor_diagnostics(
    identifier: str,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """
    Retrieve real sensor hardware diagnostics for the authenticated farmer:
    - Last communication timestamp and heartbeat delay
    - Battery percentage and voltage health
    - Connectivity state: Online, Offline, or Unavailable
    - Dynamic agronomic and telemetry troubleshooting recommendations
    """
    return SensorService.get_sensor_diagnostics(db, identifier=identifier, farmer_id=current_farmer.farmer_id)

