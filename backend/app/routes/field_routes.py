from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.sensor import Sensor, SensorReading
from app.schemas.field import FieldCreate, FieldUpdate, FieldResponse, SensorSummaryResponse
from app.utils.auth_dependency import get_optional_current_farmer

router = APIRouter(prefix="/api/fields", tags=["Fields"])


from app.services.threshold_utils import classify_moisture_tier, resolve_field_thresholds
from app.services.sensor_service import classify_sensor_effective_status


def _enrich_field_response(db: Session, field: Field) -> FieldResponse:
    latest_reading = (
        db.query(SensorReading)
        .filter(SensorReading.field_id == field.field_id)
        .order_by(SensorReading.reading_timestamp.desc())
        .first()
    )
    min_thr, max_thr = resolve_field_thresholds(
        field.crop_type,
        field.moisture_threshold_min,
        field.moisture_threshold_max,
    )
    latest_moisture = latest_reading.soil_moisture if latest_reading else None
    tier = classify_moisture_tier(latest_moisture, min_thr, max_thr)

    sensor_summaries: List[SensorSummaryResponse] = []
    sorted_sensors = sorted(field.sensors, key=lambda s: s.sensor_id)
    for sensor in sorted_sensors:
        s_latest = (
            db.query(SensorReading)
            .filter(SensorReading.sensor_id == sensor.sensor_id)
            .order_by(SensorReading.reading_timestamp.desc())
            .first()
        )
        s_ts = s_latest.reading_timestamp if s_latest else None
        eff_status, is_stale = classify_sensor_effective_status(sensor.sensor_status, s_ts)
        sensor_summaries.append(
            SensorSummaryResponse(
                sensor_id=sensor.sensor_id,
                field_id=sensor.field_id,
                sensor_type=sensor.sensor_type,
                installation_date=sensor.installation_date,
                sensor_location=sensor.sensor_location,
                sensor_status=sensor.sensor_status,
                effective_status=eff_status,
                is_stale=is_stale,
                latest_reading_timestamp=s_ts,
                latest_soil_moisture=s_latest.soil_moisture if s_latest else None,
                latest_reading_is_simulated=s_latest.is_simulated if s_latest else None,
                last_heartbeat=sensor.last_heartbeat,
                created_at=sensor.created_at,
            )
        )

    primary_sensor = None
    if sensor_summaries:
        if latest_reading:
            primary_sensor = next(
                (s for s in sensor_summaries if s.sensor_id == latest_reading.sensor_id),
                sensor_summaries[0],
            )
        else:
            primary_sensor = sensor_summaries[0]

    field_eff_status, field_is_stale = classify_sensor_effective_status(
        primary_sensor.sensor_status if primary_sensor else "Offline",
        latest_reading.reading_timestamp if latest_reading else None,
    )

    return FieldResponse(
        field_id=field.field_id,
        farmer_id=field.farmer_id,
        farm_name=field.farm_name,
        field_name=field.field_name,
        location=field.location,
        state=field.state,
        district=field.district,
        village=field.village,
        latitude=field.latitude,
        longitude=field.longitude,
        gps_latitude=field.gps_latitude,
        gps_longitude=field.gps_longitude,
        area_acres=field.area_acres,
        soil_type=field.soil_type,
        irrigation_type=field.irrigation_type,
        crop_type=field.crop_type,
        crop_variety=field.crop_variety,
        sowing_date=field.sowing_date,
        growth_stage=field.growth_stage,
        moisture_threshold_min=min_thr,
        moisture_threshold_max=max_thr,
        created_at=field.created_at,
        sensors=sensor_summaries,
        latest_soil_moisture=latest_moisture,
        latest_reading_timestamp=latest_reading.reading_timestamp if latest_reading else None,
        latest_reading_is_simulated=latest_reading.is_simulated if latest_reading else None,
        moisture_status_tier=tier,
        effective_sensor_status=field_eff_status,
        is_stale_reading=field_is_stale,
    )


@router.post("", response_model=FieldResponse, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=FieldResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def register_field(
    payload: FieldCreate,
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """Register a new agricultural field and optionally associate its farmer and IoT sensor."""
    # Resolve or create farmer (prioritize authenticated farmer)
    farmer = None
    if current_farmer:
        farmer = current_farmer
    elif payload.farmer_id:
        farmer = db.query(Farmer).filter(Farmer.farmer_id == payload.farmer_id.strip()).first()
        if not farmer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Farmer '{payload.farmer_id}' not found.",
            )
    else:
        if not (payload.farmer_name and payload.mobile_number and payload.email):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Provide either an existing 'farmer_id' or complete farmer details (farmer_name, mobile_number, email).",
            )
        farmer = (
            db.query(Farmer)
            .filter((Farmer.email == payload.email) | (Farmer.mobile_number == payload.mobile_number))
            .first()
        )
        if not farmer:
            farmer = Farmer(
                farmer_name=payload.farmer_name.strip(),
                mobile_number=payload.mobile_number,
                email=payload.email,
            )
            db.add(farmer)
            db.flush()

    # Check if sensor_id is already taken
    if payload.sensor_id:
        existing_sensor = db.query(Sensor).filter(Sensor.sensor_id == payload.sensor_id).first()
        if existing_sensor:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Sensor ID '{payload.sensor_id}' is already registered to field '{existing_sensor.field_id}'.",
            )

    min_thr, max_thr = resolve_field_thresholds(
        payload.crop_type,
        payload.moisture_threshold_min,
        payload.moisture_threshold_max,
    )
    new_field = Field(
        farmer_id=farmer.farmer_id,
        farm_name=payload.farm_name.strip() if payload.farm_name else None,
        field_name=payload.field_name.strip(),
        location=payload.location.strip(),
        state=payload.state.strip(),
        district=payload.district.strip(),
        village=payload.village.strip() if payload.village else None,
        latitude=payload.latitude,
        longitude=payload.longitude,
        gps_latitude=payload.gps_latitude,
        gps_longitude=payload.gps_longitude,
        area_acres=payload.area_acres,
        soil_type=payload.soil_type.strip(),
        crop_type=payload.crop_type.strip(),
        crop_variety=payload.crop_variety.strip() if payload.crop_variety else None,
        sowing_date=payload.sowing_date,
        growth_stage=payload.growth_stage.strip(),
        moisture_threshold_min=min_thr,
        moisture_threshold_max=max_thr,
    )
    if payload.field_id:
        if db.query(Field).filter(Field.field_id == payload.field_id.strip()).first():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Field ID '{payload.field_id}' already exists.",
            )
        new_field.field_id = payload.field_id.strip()

    db.add(new_field)
    db.flush()

    # Register associated sensor if provided
    if payload.sensor_id:
        new_sensor = Sensor(
            sensor_id=payload.sensor_id,
            field_id=new_field.field_id,
            sensor_type=payload.sensor_type or "Capacitive Soil Moisture Probe",
            installation_date=payload.sensor_installation_date,
            sensor_location=payload.sensor_location,
            sensor_status=payload.sensor_status or "Online",
        )
        db.add(new_sensor)

    db.commit()
    db.refresh(new_field)
    return _enrich_field_response(db, new_field)


@router.get("", response_model=List[FieldResponse])
@router.get("/", response_model=List[FieldResponse], include_in_schema=False)
def get_all_fields(
    farmer_id: Optional[str] = None,
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """Retrieve registered agricultural fields with their sensors and latest moisture reading.
    Strictly filters by authenticated farmer when logged in, or explicit farmer_id.
    """
    query = db.query(Field)
    if current_farmer:
        query = query.filter(Field.farmer_id == current_farmer.farmer_id)
    elif farmer_id:
        query = query.filter(Field.farmer_id == farmer_id.strip())
    else:
        # Default to demo farmer frm-001 for guest/preview exploration
        query = query.filter(Field.farmer_id == "frm-001")
    fields = query.order_by(Field.field_id.asc()).all()
    return [_enrich_field_response(db, f) for f in fields]


@router.get("/{field_id}", response_model=FieldResponse)
def get_field_by_id(
    field_id: str,
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """Retrieve details of a particular agricultural field with strict owner validation."""
    field = db.query(Field).filter(Field.field_id == field_id.strip()).first()
    if not field:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Field '{field_id}' not found.",
        )
    if current_farmer and field.farmer_id != current_farmer.farmer_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Field '{field_id}' not found.",
        )
    return _enrich_field_response(db, field)


@router.put("/{field_id}", response_model=FieldResponse)
def update_field(
    field_id: str,
    payload: FieldUpdate,
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """Update field information and optional primary sensor metadata with owner validation."""
    field = db.query(Field).filter(Field.field_id == field_id.strip()).first()
    if not field:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Field '{field_id}' not found.",
        )
    if current_farmer and field.farmer_id != current_farmer.farmer_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Field '{field_id}' not found.",
        )

    update_data = payload.model_dump(exclude_unset=True)
    new_min = update_data.get("moisture_threshold_min", field.moisture_threshold_min)
    new_max = update_data.get("moisture_threshold_max", field.moisture_threshold_max)
    if new_min is not None and new_max is not None and float(new_min) >= float(new_max):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="moisture_threshold_min must be strictly lower than moisture_threshold_max.",
        )

    sensor_fields = {"sensor_type", "sensor_location", "sensor_status"}

    for key, value in update_data.items():
        if key in sensor_fields:
            if field.sensors:
                setattr(field.sensors[0], key, value)
        elif hasattr(field, key):
            setattr(field, key, value.strip() if isinstance(value, str) else value)

    db.commit()
    db.refresh(field)
    return _enrich_field_response(db, field)


@router.delete("/{field_id}", status_code=status.HTTP_200_OK)
def delete_field(
    field_id: str,
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """Safely delete a field along with its associated sensors, readings, and weather records."""
    field = db.query(Field).filter(Field.field_id == field_id.strip()).first()
    if not field:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Field '{field_id}' not found.",
        )
    if current_farmer and field.farmer_id != current_farmer.farmer_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Field '{field_id}' not found.",
        )

    sensors_count = len(field.sensors)
    readings_count = len(field.sensor_readings)
    field_name = field.field_name

    db.delete(field)
    db.commit()

    return {
        "status": "deleted",
        "message": f"Field '{field_name}' ({field_id}) and associated records deleted safely.",
        "deleted_sensors": sensors_count,
        "deleted_readings": readings_count,
    }

