from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.weather import WeatherData
from app.schemas.weather import WeatherResponse
from app.services.weather_service import WeatherService
from app.utils.auth_dependency import get_optional_current_farmer

router = APIRouter(prefix="/api/weather", tags=["Weather Forecast"])


def _verify_field_access(db: Session, field_id: str, current_farmer: Optional[Farmer]) -> None:
    if current_farmer:
        field = db.query(Field).filter(Field.field_id == field_id.strip()).first()
        if not field or field.farmer_id != current_farmer.farmer_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Field '{field_id}' not found.",
            )


@router.get("/current", response_model=WeatherResponse)
async def get_current_weather_by_query(
    field_id: str = Query(..., description="Registered Field ID to fetch current weather for"),
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """Fetch live current weather for the registered field's coordinates."""
    _verify_field_access(db, field_id, current_farmer)
    return await WeatherService.fetch_and_store_weather(db, field_id)


@router.get("/forecast", response_model=WeatherResponse)
async def get_weather_forecast_by_query(
    field_id: str = Query(..., description="Registered Field ID to fetch 5-day and hourly weather forecast for"),
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """Fetch live hourly and 5-day weather forecast for the registered field's coordinates."""
    _verify_field_access(db, field_id, current_farmer)
    return await WeatherService.fetch_and_store_weather(db, field_id)


@router.get("/{field_id}", response_model=WeatherResponse)
async def get_field_weather(
    field_id: str,
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """
    Fetch live weather forecast for the registered field's location using coordinates
    and persist to the database. Enforces farmer ownership when authenticated.
    """
    _verify_field_access(db, field_id, current_farmer)
    return await WeatherService.fetch_and_store_weather(db, field_id)


@router.get("/{field_id}/history")
def get_field_weather_history(
    field_id: str,
    limit: int = Query(default=20, ge=1, le=200),
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """Retrieve stored historical weather records for a field.
    Enforces farmer ownership when authenticated.
    """
    _verify_field_access(db, field_id, current_farmer)

    records = (
        db.query(WeatherData)
        .filter(WeatherData.field_id == field_id.strip())
        .order_by(WeatherData.created_at.desc())
        .limit(limit)
        .all()
    )
    return records
