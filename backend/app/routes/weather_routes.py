from typing import List, Optional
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


@router.get("/{field_id}", response_model=WeatherResponse)
async def get_field_weather(
    field_id: str,
    current_farmer: Optional[Farmer] = Depends(get_optional_current_farmer),
    db: Session = Depends(get_db),
):
    """
    Fetch live weather forecast for the registered field's location using OpenWeatherMap
    (with graceful regional fallback if API key is not configured) and persist to PostgreSQL.
    Enforces farmer ownership when authenticated.
    """
    if current_farmer:
        field = db.query(Field).filter(Field.field_id == field_id.strip()).first()
        if not field or field.farmer_id != current_farmer.farmer_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Field '{field_id}' not found.",
            )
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
    if current_farmer:
        field = db.query(Field).filter(Field.field_id == field_id.strip()).first()
        if not field or field.farmer_id != current_farmer.farmer_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Field '{field_id}' not found.",
            )

    records = (
        db.query(WeatherData)
        .filter(WeatherData.field_id == field_id.strip())
        .order_by(WeatherData.created_at.desc())
        .limit(limit)
        .all()
    )
    return records

