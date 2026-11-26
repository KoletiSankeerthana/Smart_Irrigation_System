from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel


class WeatherForecastItem(BaseModel):
    forecast_timestamp: datetime
    temperature: float
    humidity: float
    rainfall_probability: float
    wind_speed: float
    weather_condition: str


class WeatherResponse(BaseModel):
    weather_id: str
    field_id: str
    field_name: Optional[str] = None
    location_resolved: str
    temperature: float
    humidity: float
    rainfall_probability: float
    wind_speed: float
    weather_condition: str
    forecast_timestamp: datetime
    created_at: datetime
    provider: str = "openweathermap"
    is_live: bool = False
    status_message: str = "Live API Data"
    upcoming_forecast: List[WeatherForecastItem] = []

    model_config = {"from_attributes": True}
