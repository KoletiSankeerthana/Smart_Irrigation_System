import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Tuple
import httpx
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.config import settings
from app.models.field import Field
from app.models.weather import WeatherData
from app.schemas.weather import WeatherResponse, WeatherForecastItem

logger = logging.getLogger(__name__)


class BaseWeatherProvider(ABC):
    @abstractmethod
    async def get_weather(self, field: Field) -> Tuple[WeatherData, List[WeatherForecastItem], str, bool, str]:
        """
        Returns:
            (WeatherData ORM record, List[WeatherForecastItem], location_name, is_live, status_message)
        """
        pass


class OpenWeatherMapProvider(BaseWeatherProvider):
    def __init__(self, api_key: str, base_url: str):
        self.api_key = api_key.strip()
        self.base_url = base_url.rstrip("/")

    async def get_weather(self, field: Field) -> Tuple[WeatherData, List[WeatherForecastItem], str, bool, str]:
        # Formulate search queries: district first, fallback to location
        city_query = f"{field.district},{field.state},IN"
        fallback_query = f"{field.location},{field.state},IN"

        async with httpx.AsyncClient(timeout=10.0) as client:
            # 1. Geocoding / direct current weather
            current_data = None
            resolved_city = field.district
            for q in [city_query, fallback_query, f"{field.district},IN"]:
                try:
                    res = await client.get(
                        f"{self.base_url}/weather",
                        params={"q": q, "appid": self.api_key, "units": "metric"},
                    )
                    if res.status_code == 200:
                        current_data = res.json()
                        resolved_city = current_data.get("name", field.district)
                        break
                    elif res.status_code in (401, 429):
                        # Auth error or rate limit, break immediately
                        res.raise_for_status()
                except httpx.HTTPStatusError:
                    raise
                except httpx.RequestError:
                    continue

            if not current_data:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Could not resolve geographic location '{city_query}' on OpenWeatherMap.",
                )

            # 2. Forecast data
            forecast_items: List[WeatherForecastItem] = []
            pop_values: List[float] = []

            try:
                forecast_res = await client.get(
                    f"{self.base_url}/forecast",
                    params={"q": city_query, "appid": self.api_key, "units": "metric", "cnt": 8},
                )
                if forecast_res.status_code == 200:
                    forecast_json = forecast_res.json()
                    for entry in forecast_json.get("list", []):
                        pop_pct = round(float(entry.get("pop", 0.0)) * 100.0, 1)
                        pop_values.append(pop_pct)
                        ts = datetime.fromtimestamp(entry["dt"], tz=timezone.utc)
                        main_block = entry.get("main", {})
                        weather_block = entry.get("weather", [{}])[0]
                        forecast_items.append(
                            WeatherForecastItem(
                                forecast_timestamp=ts,
                                temperature=round(float(main_block.get("temp", 0.0)), 1),
                                humidity=float(main_block.get("humidity", 0.0)),
                                rainfall_probability=pop_pct,
                                wind_speed=round(float(entry.get("wind", {}).get("speed", 0.0)) * 3.6, 1),
                                weather_condition=weather_block.get("description", "Clear").title(),
                            )
                        )
            except Exception as e:
                logger.warning("Forecast sub-fetch failed: %s", e)

        temp_c = float(current_data["main"].get("temp", 28.0))
        humidity = float(current_data["main"].get("humidity", 55.0))
        wind_speed_kmh = round(float(current_data.get("wind", {}).get("speed", 0.0)) * 3.6, 1)
        condition = current_data.get("weather", [{}])[0].get("description", "Clear").title()
        rainfall_prob = pop_values[0] if pop_values else 0.0
        now_utc = datetime.now(timezone.utc)
        resolved_name = f"{resolved_city}, {field.state}"

        record = WeatherData(
            field_id=field.field_id,
            temperature=round(temp_c, 1),
            humidity=round(humidity, 1),
            rainfall_probability=rainfall_prob,
            wind_speed=wind_speed_kmh,
            weather_condition=condition,
            forecast_timestamp=now_utc,
            is_live=True,
            provider="openweathermap",
            location_name=resolved_name,
        )

        return (record, forecast_items, resolved_name, True, "Live OpenWeatherMap Telemetry")


class FallbackWeatherProvider(BaseWeatherProvider):
    async def get_weather(self, field: Field) -> Tuple[WeatherData, List[WeatherForecastItem], str, bool, str]:
        now_utc = datetime.now(timezone.utc)
        resolved_name = f"{field.district}, {field.state}"

        # Regional agricultural microclimate approximation for Karnataka/India agro-zones
        record = WeatherData(
            field_id=field.field_id,
            temperature=29.5,
            humidity=58.0,
            rainfall_probability=20.0,
            wind_speed=11.5,
            weather_condition="Partly Cloudy",
            forecast_timestamp=now_utc,
            is_live=False,
            provider="fallback_simulation",
            location_name=resolved_name,
        )

        upcoming = [
            WeatherForecastItem(
                forecast_timestamp=now_utc + timedelta(hours=3 * (i + 1)),
                temperature=round(29.5 - i * 0.6, 1),
                humidity=round(58.0 + i * 2, 1),
                rainfall_probability=round(20.0 + i * 5, 1),
                wind_speed=11.5,
                weather_condition="Partly Cloudy" if i < 2 else "Light Breeze",
            )
            for i in range(5)
        ]

        return (
            record,
            upcoming,
            resolved_name,
            False,
            "Demonstration Agro-Meteorological Baseline (Set OPENWEATHER_API_KEY in backend/.env for live satellite feed)",
        )


class WeatherService:
    @staticmethod
    def _get_provider() -> BaseWeatherProvider:
        key = settings.OPENWEATHER_API_KEY.strip()
        if key and key != "your_openweathermap_api_key_here":
            return OpenWeatherMapProvider(api_key=key, base_url=settings.OPENWEATHER_BASE_URL)
        return FallbackWeatherProvider()

    @staticmethod
    async def fetch_and_store_weather(db: Session, field_id: str) -> WeatherResponse:
        field = db.query(Field).filter(Field.field_id == field_id.strip()).first()
        if not field:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Field '{field_id}' not found.",
            )

        provider = WeatherService._get_provider()
        weather_record: Optional[WeatherData] = None
        upcoming: List[WeatherForecastItem] = []
        resolved_name = f"{field.district}, {field.state}"
        is_live = False
        status_msg = ""

        try:
            weather_record, upcoming, resolved_name, is_live, status_msg = await provider.get_weather(field)
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            if code == 401:
                logger.warning("OpenWeatherMap 401 Unauthorized: Invalid API key. Falling back to demonstration baseline.")
                status_msg = "OpenWeatherMap API Key Invalid (HTTP 401). Displaying demonstration baseline."
            elif code == 429:
                logger.warning("OpenWeatherMap 429 Rate limit exceeded. Falling back to demonstration baseline.")
                status_msg = "OpenWeatherMap Rate Limit Exceeded (HTTP 429). Displaying demonstration baseline."
            elif code == 404:
                logger.warning("OpenWeatherMap 404 Location not found. Falling back to demonstration baseline.")
                status_msg = f"Location '{field.district}' not found on OpenWeatherMap. Displaying demonstration baseline."
            else:
                logger.warning("OpenWeatherMap HTTP error (%s). Falling back.", code)
                status_msg = f"External weather API error ({code}). Displaying demonstration baseline."

            fallback = FallbackWeatherProvider()
            weather_record, upcoming, resolved_name, is_live, _ = await fallback.get_weather(field)
        except httpx.RequestError as exc:
            logger.warning("OpenWeatherMap Network failure: %s. Falling back to demonstration baseline.", exc)
            fallback = FallbackWeatherProvider()
            weather_record, upcoming, resolved_name, is_live, _ = await fallback.get_weather(field)
            status_msg = "Network connection to weather provider failed. Displaying demonstration baseline."

        # Persist record in PostgreSQL
        db.add(weather_record)
        db.commit()
        db.refresh(weather_record)

        return WeatherResponse(
            weather_id=weather_record.weather_id,
            field_id=field.field_id,
            field_name=field.field_name,
            location_resolved=resolved_name,
            temperature=weather_record.temperature,
            humidity=weather_record.humidity,
            rainfall_probability=weather_record.rainfall_probability,
            wind_speed=weather_record.wind_speed,
            weather_condition=weather_record.weather_condition,
            forecast_timestamp=weather_record.forecast_timestamp,
            created_at=weather_record.created_at,
            provider=weather_record.provider,
            is_live=is_live,
            status_message=status_msg or ("Live OpenWeatherMap Telemetry" if is_live else "Demonstration Baseline"),
            upcoming_forecast=upcoming,
        )
