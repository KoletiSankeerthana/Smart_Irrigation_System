from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel


class WeatherForecastItem(BaseModel):
    forecast_timestamp: datetime
    temperature: float
    feels_like: Optional[float] = None
    temp_min: Optional[float] = None
    temp_max: Optional[float] = None
    humidity: float
    rainfall_probability: float
    expected_precipitation_mm: float = 0.0
    wind_speed: float
    weather_condition: str
    weather_icon: Optional[str] = None


class DailyWeatherForecastItem(BaseModel):
    date: str
    day_label: str
    temp_min: float
    temp_max: float
    humidity: float
    rainfall_probability: float
    expected_precipitation_mm: float = 0.0
    wind_speed: float = 0.0
    weather_condition: str
    weather_icon: Optional[str] = None
    et0_mm: Optional[float] = None


class WeatherResponse(BaseModel):
    weather_id: str
    field_id: str
    field_name: Optional[str] = None
    location_resolved: str
    location_source: str = "field_coordinates"
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    temperature: float
    feels_like: Optional[float] = None
    temp_min: Optional[float] = None
    temp_max: Optional[float] = None
    humidity: float
    rainfall_probability: float
    wind_speed: float
    weather_condition: str
    weather_icon: Optional[str] = None
    sunrise: Optional[str] = None
    sunset: Optional[str] = None
    et0_mm: Optional[float] = None
    forecast_timestamp: datetime
    created_at: datetime
    provider: str = "openweathermap"
    is_live: bool = False
    status_message: str = "Live API Data"
    expected_precipitation_mm: float = 0.0
    irrigation_recommendation: str = "Proceed with scheduled irrigation"
    delay_explanation: str = "Clear weather observed with low probability of precipitation."
    should_delay_irrigation: bool = False
    upcoming_forecast: List[WeatherForecastItem] = []
    hourly_forecast: List[WeatherForecastItem] = []
    daily_forecast: List[DailyWeatherForecastItem] = []

    model_config = {"from_attributes": True}
