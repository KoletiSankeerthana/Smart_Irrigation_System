import logging
import math
from abc import ABC, abstractmethod
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Tuple
import httpx
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.config import settings
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.weather import WeatherData
from app.schemas.weather import (
    DailyWeatherForecastItem,
    WeatherForecastItem,
    WeatherResponse,
)

logger = logging.getLogger(__name__)

# WMO Weather interpretation codes -> (Human description, OWM-compatible icon code)
WMO_WEATHER_MAP: Dict[int, Tuple[str, str]] = {
    0: ("Clear Sky", "01d"),
    1: ("Mainly Clear", "02d"),
    2: ("Partly Cloudy", "02d"),
    3: ("Overcast Clouds", "04d"),
    45: ("Fog", "50d"),
    48: ("Depositing Rime Fog", "50d"),
    51: ("Light Drizzle", "09d"),
    53: ("Moderate Drizzle", "09d"),
    55: ("Dense Drizzle", "09d"),
    56: ("Light Freezing Drizzle", "09d"),
    57: ("Dense Freezing Drizzle", "09d"),
    61: ("Light Rain", "10d"),
    63: ("Moderate Rain", "10d"),
    65: ("Heavy Rain", "10d"),
    66: ("Light Freezing Rain", "10d"),
    67: ("Heavy Freezing Rain", "10d"),
    71: ("Slight Snowfall", "13d"),
    73: ("Moderate Snowfall", "13d"),
    75: ("Heavy Snowfall", "13d"),
    80: ("Light Rain Showers", "09d"),
    81: ("Moderate Rain Showers", "09d"),
    82: ("Violent Rain Showers", "09d"),
    95: ("Thunderstorm", "11d"),
    96: ("Thunderstorm With Hail", "11d"),
    99: ("Severe Thunderstorm With Hail", "11d"),
}


def validate_coordinates(lat: float, lon: float) -> Tuple[float, float]:
    """Validates geographic latitude and longitude bounds."""
    if not (math.isfinite(lat) and math.isfinite(lon)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid coordinates: latitude={lat}, longitude={lon} must be finite numbers.",
        )
    if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Coordinates out of range: latitude={lat} (must be -90..90), longitude={lon} (must be -180..180).",
        )
    return float(lat), float(lon)


def normalize_temperature_celsius(value: float, units: str = "metric") -> float:
    """Ensures temperature is always returned in Celsius."""
    temp = float(value)
    if units == "imperial":
        temp = (temp - 32.0) * 5.0 / 9.0
    elif units == "standard" or temp > 150.0:
        # Handle Kelvin values safely if returned in standard units
        temp = temp - 273.15
    return round(temp, 1)


def compute_fao_et0(temp_c: float, humidity_pct: float, wind_speed_kmh: float) -> float:
    """Computes daily Reference Evapotranspiration (ET0 mm/day) from meteorological readings."""
    es = 0.61078 * math.exp((17.27 * temp_c) / (temp_c + 237.3))
    ea = es * (max(0.0, min(100.0, humidity_pct)) / 100.0)
    vpd = max(0.0, es - ea)
    t_mean = max(5.0, temp_c)
    wind_m_s = max(0.0, wind_speed_kmh) / 3.6
    et0 = 0.0023 * (t_mean + 17.8) * math.sqrt(12.0) * 0.408 * 8.5
    advective_factor = 1.0 + (0.15 * wind_m_s) + (0.35 * vpd)
    return round(max(0.8, min(14.0, et0 * (advective_factor / 2.0))), 2)


def _extract_location_queries(field: Field, farmer: Optional[Farmer]) -> List[Tuple[str, str]]:
    """Builds prioritized geocoding text queries when numeric coordinates are missing."""
    queries: List[Tuple[str, str]] = []
    seen = set()

    def add_query(q: str, src: str):
        clean = ", ".join(p.strip() for p in q.split(",") if p and p.strip())
        if clean and clean.lower() not in seen:
            seen.add(clean.lower())
            queries.append((clean, src))

    # Priority 2: Registered field text location
    if field.village and field.district and field.state:
        add_query(f"{field.village}, {field.district}, {field.state}", "field_location")
    if field.district and field.state:
        add_query(f"{field.district}, {field.state}", "field_location")
    if field.location and field.state:
        # Only add field.location if it looks like a place name rather than plot/survey number
        if not any(tok in field.location.lower() for tok in ("plot", "sector", "block", "ridge", "survey")):
            add_query(f"{field.location}, {field.state}", "field_location")
    if field.district:
        add_query(field.district, "field_location")

    # Priority 3: Farmer's saved location fallback
    if farmer:
        if farmer.village and farmer.district and farmer.state:
            add_query(f"{farmer.village}, {farmer.district}, {farmer.state}", "farmer_location")
        if farmer.district and farmer.state:
            add_query(f"{farmer.district}, {farmer.state}", "farmer_location")
        if farmer.district:
            add_query(farmer.district, "farmer_location")

    return queries


class BaseWeatherProvider(ABC):
    @abstractmethod
    async def get_weather(
        self,
        db: Session,
        field: Field,
        farmer: Optional[Farmer],
    ) -> Tuple[WeatherData, List[WeatherForecastItem], List[DailyWeatherForecastItem], str, str]:
        """
        Returns:
            (WeatherData ORM record, hourly_forecast, daily_forecast, location_source, status_message)
        """
        pass


class OpenWeatherMapProvider(BaseWeatherProvider):
    def __init__(self, api_key: str, base_url: str):
        self.api_key = api_key.strip()
        self.base_url = base_url.rstrip("/")

    async def _resolve_coordinates(
        self,
        client: httpx.AsyncClient,
        field: Field,
        farmer: Optional[Farmer],
    ) -> Tuple[float, float, str, Optional[str]]:
        """Resolves coordinates using strict priority order:
        1. Field GPS latitude and longitude
        2. Registered field coordinates (or geocoded field location)
        3. Farmer's saved coordinates (or geocoded farmer location)
        """
        if field.gps_latitude is not None and field.gps_longitude is not None:
            lat, lon = validate_coordinates(field.gps_latitude, field.gps_longitude)
            return lat, lon, "field_gps", None

        if field.latitude is not None and field.longitude is not None:
            lat, lon = validate_coordinates(field.latitude, field.longitude)
            return lat, lon, "field_coordinates", None

        if farmer and farmer.latitude is not None and farmer.longitude is not None:
            lat, lon = validate_coordinates(farmer.latitude, farmer.longitude)
            return lat, lon, "farmer_coordinates", None

        queries = _extract_location_queries(field, farmer)
        for q, src in queries:
            res = await client.get(
                "https://api.openweathermap.org/geo/1.0/direct",
                params={"q": f"{q},IN", "limit": 1, "appid": self.api_key},
            )
            if res.status_code in (401, 429):
                res.raise_for_status()
            if res.status_code == 200:
                geo = res.json()
                if isinstance(geo, list) and len(geo) > 0:
                    lat, lon = validate_coordinates(float(geo[0]["lat"]), float(geo[0]["lon"]))
                    city_label = geo[0].get("name")
                    return lat, lon, src, city_label

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Could not resolve geographic coordinates for field '{field.field_name}' ({field.district}, {field.state}).",
        )

    async def get_weather(
        self,
        db: Session,
        field: Field,
        farmer: Optional[Farmer],
    ) -> Tuple[WeatherData, List[WeatherForecastItem], List[DailyWeatherForecastItem], str, str]:
        async with httpx.AsyncClient(timeout=12.0) as client:
            lat, lon, loc_source, geo_name = await self._resolve_coordinates(client, field, farmer)

            # Persist resolved coordinates on the field if it didn't have numeric coordinates yet
            if field.latitude is None and field.longitude is None and loc_source.startswith("field_"):
                field.latitude = lat
                field.longitude = lon

            current_res = await client.get(
                f"{self.base_url}/weather",
                params={"lat": lat, "lon": lon, "appid": self.api_key, "units": "metric"},
            )
            if current_res.status_code != 200:
                current_res.raise_for_status()
            current_data = current_res.json()

            forecast_res = await client.get(
                f"{self.base_url}/forecast",
                params={"lat": lat, "lon": lon, "appid": self.api_key, "units": "metric", "cnt": 40},
            )
            if forecast_res.status_code != 200:
                forecast_res.raise_for_status()
            forecast_json = forecast_res.json()

        main_block = current_data.get("main", {})
        weather_block = (current_data.get("weather") or [{}])[0]
        sys_block = current_data.get("sys", {})
        rain_block = current_data.get("rain", {})

        temp_c = normalize_temperature_celsius(main_block["temp"], "metric")
        feels_like_c = normalize_temperature_celsius(main_block.get("feels_like", temp_c), "metric")
        temp_min_c = normalize_temperature_celsius(main_block.get("temp_min", temp_c), "metric")
        temp_max_c = normalize_temperature_celsius(main_block.get("temp_max", temp_c), "metric")
        humidity = round(float(main_block["humidity"]), 1)
        wind_speed_kmh = round(float(current_data.get("wind", {}).get("speed", 0.0)) * 3.6, 1)
        condition = str(weather_block.get("description", "Clear")).title()
        icon = weather_block.get("icon", "01d")
        current_rain_mm = float(rain_block.get("1h", rain_block.get("3h", 0.0)) or 0.0)

        sunrise_iso = (
            datetime.fromtimestamp(sys_block["sunrise"], tz=timezone.utc).isoformat()
            if sys_block.get("sunrise")
            else None
        )
        sunset_iso = (
            datetime.fromtimestamp(sys_block["sunset"], tz=timezone.utc).isoformat()
            if sys_block.get("sunset")
            else None
        )

        tz_offset_sec = int(current_data.get("timezone", 0) or 0)
        local_tz = timezone(timedelta(seconds=tz_offset_sec))

        hourly_items: List[WeatherForecastItem] = []
        daily_buckets: Dict[str, List[dict]] = defaultdict(list)

        for entry in forecast_json.get("list", []):
            ts_utc = datetime.fromtimestamp(entry["dt"], tz=timezone.utc)
            ts_local = ts_utc.astimezone(local_tz)
            e_main = entry.get("main", {})
            e_weather = (entry.get("weather") or [{}])[0]
            e_rain = float((entry.get("rain") or {}).get("3h", 0.0) or 0.0)
            pop_pct = round(float(entry.get("pop", 0.0)) * 100.0, 1)
            e_temp = normalize_temperature_celsius(e_main["temp"], "metric")
            e_feels = normalize_temperature_celsius(e_main.get("feels_like", e_temp), "metric")
            e_tmin = normalize_temperature_celsius(e_main.get("temp_min", e_temp), "metric")
            e_tmax = normalize_temperature_celsius(e_main.get("temp_max", e_temp), "metric")
            e_hum = round(float(e_main.get("humidity", humidity)), 1)
            e_wind = round(float(entry.get("wind", {}).get("speed", 0.0)) * 3.6, 1)
            e_cond = str(e_weather.get("description", "Clear")).title()
            e_icon = e_weather.get("icon", "02d")

            if len(hourly_items) < 8:
                hourly_items.append(
                    WeatherForecastItem(
                        forecast_timestamp=ts_utc,
                        temperature=e_temp,
                        feels_like=e_feels,
                        temp_min=e_tmin,
                        temp_max=e_tmax,
                        humidity=e_hum,
                        rainfall_probability=pop_pct,
                        expected_precipitation_mm=round(e_rain, 1),
                        wind_speed=e_wind,
                        weather_condition=e_cond,
                        weather_icon=e_icon,
                    )
                )

            day_key = ts_local.strftime("%Y-%m-%d")
            daily_buckets[day_key].append(
                {
                    "dt_local": ts_local,
                    "temp": e_temp,
                    "temp_min": e_tmin,
                    "temp_max": e_tmax,
                    "humidity": e_hum,
                    "pop": pop_pct,
                    "rain_mm": e_rain,
                    "wind": e_wind,
                    "cond": e_cond,
                    "icon": e_icon,
                }
            )

        today_str = datetime.now(local_tz).strftime("%Y-%m-%d")
        daily_items: List[DailyWeatherForecastItem] = []
        for day_key in sorted(daily_buckets.keys())[:5]:
            slots = daily_buckets[day_key]
            dt_obj = slots[0]["dt_local"]
            label = "Today" if day_key == today_str else dt_obj.strftime("%a, %b %d")
            d_min = round(min(s["temp_min"] for s in slots), 1)
            d_max = round(max(s["temp_max"] for s in slots), 1)
            d_hum = round(sum(s["humidity"] for s in slots) / len(slots), 1)
            d_pop = round(max(s["pop"] for s in slots), 1)
            d_rain = round(sum(s["rain_mm"] for s in slots), 1)
            d_wind = round(sum(s["wind"] for s in slots) / len(slots), 1)
            mid_slot = slots[len(slots) // 2]
            d_et0 = compute_fao_et0((d_min + d_max) / 2.0, d_hum, d_wind)
            daily_items.append(
                DailyWeatherForecastItem(
                    date=day_key,
                    day_label=label,
                    temp_min=d_min,
                    temp_max=d_max,
                    humidity=d_hum,
                    rainfall_probability=d_pop,
                    expected_precipitation_mm=d_rain,
                    wind_speed=d_wind,
                    weather_condition=mid_slot["cond"],
                    weather_icon=mid_slot["icon"],
                    et0_mm=d_et0,
                )
            )

        next_pop = hourly_items[0].rainfall_probability if hourly_items else 0.0
        next_24h_rain_mm = round(
            max(current_rain_mm, sum(h.expected_precipitation_mm for h in hourly_items[:8])),
            1,
        )
        et0_today = compute_fao_et0(temp_c, humidity, wind_speed_kmh)

        city_name = current_data.get("name") or geo_name or field.district
        resolved_name = f"{city_name}, {field.state}" if field.state and field.state.lower() not in city_name.lower() else city_name

        obs_ts = (
            datetime.fromtimestamp(current_data["dt"], tz=timezone.utc)
            if current_data.get("dt")
            else datetime.now(timezone.utc)
        )

        record = WeatherData(
            field_id=field.field_id,
            temperature=temp_c,
            feels_like=feels_like_c,
            temp_min=daily_items[0].temp_min if daily_items else temp_min_c,
            temp_max=daily_items[0].temp_max if daily_items else temp_max_c,
            humidity=humidity,
            rainfall_probability=next_pop,
            expected_precipitation_mm=next_24h_rain_mm,
            wind_speed=wind_speed_kmh,
            weather_condition=condition,
            weather_icon=icon,
            et0_mm=et0_today,
            latitude=lat,
            longitude=lon,
            sunrise=sunrise_iso,
            sunset=sunset_iso,
            forecast_timestamp=obs_ts,
            is_live=True,
            provider="openweathermap",
            location_name=resolved_name,
        )

        return (record, hourly_items, daily_items, loc_source, "Live OpenWeatherMap Satellite Telemetry")


class OpenMeteoProvider(BaseWeatherProvider):
    """Live meteorological provider using Open-Meteo WMO/ECMWF forecast APIs
    when OPENWEATHER_API_KEY is not configured. Never fabricates static weather data.
    """

    GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
    FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

    async def _resolve_coordinates(
        self,
        client: httpx.AsyncClient,
        field: Field,
        farmer: Optional[Farmer],
    ) -> Tuple[float, float, str, Optional[str]]:
        if field.gps_latitude is not None and field.gps_longitude is not None:
            lat, lon = validate_coordinates(field.gps_latitude, field.gps_longitude)
            return lat, lon, "field_gps", None

        if field.latitude is not None and field.longitude is not None:
            lat, lon = validate_coordinates(field.latitude, field.longitude)
            return lat, lon, "field_coordinates", None

        if farmer and farmer.latitude is not None and farmer.longitude is not None:
            lat, lon = validate_coordinates(farmer.latitude, farmer.longitude)
            return lat, lon, "farmer_coordinates", None

        queries = _extract_location_queries(field, farmer)
        for q, src in queries:
            # Open-Meteo geocoding matches best on primary city/district name
            search_term = q.split(",")[0].strip()
            res = await client.get(
                self.GEOCODING_URL,
                params={"name": search_term, "count": 5, "language": "en", "format": "json"},
            )
            if res.status_code == 429:
                res.raise_for_status()
            if res.status_code == 200:
                data = res.json()
                results = data.get("results") or []
                if results:
                    # Prefer result matching state/India
                    best = results[0]
                    state_lower = (field.state or (farmer.state if farmer else "") or "").lower()
                    for candidate in results:
                        if candidate.get("country_code") == "IN":
                            admin1 = (candidate.get("admin1") or "").lower()
                            if state_lower and state_lower in admin1:
                                best = candidate
                                break
                            best = candidate
                    lat, lon = validate_coordinates(float(best["latitude"]), float(best["longitude"]))
                    city_label = best.get("name")
                    admin1_label = best.get("admin1") or field.state
                    label = f"{city_label}, {admin1_label}" if admin1_label else city_label
                    return lat, lon, src, label

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Could not resolve geographic location for field '{field.field_name}' ({field.district}, {field.state}).",
        )

    async def get_weather(
        self,
        db: Session,
        field: Field,
        farmer: Optional[Farmer],
    ) -> Tuple[WeatherData, List[WeatherForecastItem], List[DailyWeatherForecastItem], str, str]:
        async with httpx.AsyncClient(timeout=12.0) as client:
            lat, lon, loc_source, geo_label = await self._resolve_coordinates(client, field, farmer)

            if field.latitude is None and field.longitude is None and loc_source.startswith("field_"):
                field.latitude = lat
                field.longitude = lon

            res = await client.get(
                self.FORECAST_URL,
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": "temperature_2m,relative_humidity_2m,apparent_temperature,rain,weather_code,wind_speed_10m",
                    "hourly": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation_probability,rain,weather_code,wind_speed_10m",
                    "daily": "weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset,precipitation_sum,precipitation_probability_max,wind_speed_10m_max,et0_fao_evapotranspiration",
                    "temperature_unit": "celsius",
                    "wind_speed_unit": "kmh",
                    "timezone": "auto",
                    "forecast_days": 5,
                },
            )
            if res.status_code != 200:
                res.raise_for_status()
            payload = res.json()

        current = payload.get("current", {})
        hourly = payload.get("hourly", {})
        daily = payload.get("daily", {})

        temp_c = round(float(current["temperature_2m"]), 1)
        feels_like_c = round(float(current.get("apparent_temperature", temp_c)), 1)
        humidity = round(float(current["relative_humidity_2m"]), 1)
        wind_speed_kmh = round(float(current["wind_speed_10m"]), 1)
        current_rain_mm = float(current.get("rain", 0.0) or 0.0)
        wmo_code = int(current.get("weather_code", 0))
        condition, icon = WMO_WEATHER_MAP.get(wmo_code, ("Clear Sky", "01d"))

        # Parse current timestamp in API timezone
        utc_offset_seconds = int(payload.get("utc_offset_seconds", 0) or 0)
        local_tz = timezone(timedelta(seconds=utc_offset_seconds))
        now_local = datetime.now(local_tz)
        if current.get("time"):
            obs_local = datetime.fromisoformat(current["time"]).replace(tzinfo=local_tz)
            obs_utc = obs_local.astimezone(timezone.utc)
        else:
            obs_utc = datetime.now(timezone.utc)

        # Build hourly items starting from current hour forward (next 24h in 3h steps -> 8 items)
        hourly_times = hourly.get("time", [])
        h_temps = hourly.get("temperature_2m", [])
        h_feels = hourly.get("apparent_temperature", [])
        h_hums = hourly.get("relative_humidity_2m", [])
        h_pops = hourly.get("precipitation_probability", [])
        h_rains = hourly.get("rain", [])
        h_codes = hourly.get("weather_code", [])
        h_winds = hourly.get("wind_speed_10m", [])

        hourly_items: List[WeatherForecastItem] = []
        future_indices = []
        for idx, t_str in enumerate(hourly_times):
            dt_local = datetime.fromisoformat(t_str).replace(tzinfo=local_tz)
            if dt_local >= now_local - timedelta(minutes=45):
                future_indices.append((idx, dt_local.astimezone(timezone.utc)))

        for step_idx in range(0, min(len(future_indices), 24), 3):
            idx, dt_utc = future_indices[step_idx]
            code_i = int(h_codes[idx]) if idx < len(h_codes) and h_codes[idx] is not None else 0
            cond_i, icon_i = WMO_WEATHER_MAP.get(code_i, ("Clear Sky", "01d"))
            hourly_items.append(
                WeatherForecastItem(
                    forecast_timestamp=dt_utc,
                    temperature=round(float(h_temps[idx]), 1),
                    feels_like=round(float(h_feels[idx]), 1) if idx < len(h_feels) and h_feels[idx] is not None else None,
                    humidity=round(float(h_hums[idx]), 1) if idx < len(h_hums) and h_hums[idx] is not None else humidity,
                    rainfall_probability=round(float(h_pops[idx] or 0.0), 1) if idx < len(h_pops) else 0.0,
                    expected_precipitation_mm=round(float(h_rains[idx] or 0.0), 1) if idx < len(h_rains) else 0.0,
                    wind_speed=round(float(h_winds[idx] or 0.0), 1) if idx < len(h_winds) else wind_speed_kmh,
                    weather_condition=cond_i,
                    weather_icon=icon_i,
                )
            )

        # Build 5-day daily forecast
        daily_times = daily.get("time", [])
        d_codes = daily.get("weather_code", [])
        d_tmaxs = daily.get("temperature_2m_max", [])
        d_tmins = daily.get("temperature_2m_min", [])
        d_rains = daily.get("precipitation_sum", [])
        d_pops = daily.get("precipitation_probability_max", [])
        d_winds = daily.get("wind_speed_10m_max", [])
        d_et0s = daily.get("et0_fao_evapotranspiration", [])
        d_sunrises = daily.get("sunrise", [])
        d_sunsets = daily.get("sunset", [])

        today_str = now_local.strftime("%Y-%m-%d")
        daily_items: List[DailyWeatherForecastItem] = []
        for idx, day_str in enumerate(daily_times[:5]):
            dt_d = datetime.fromisoformat(day_str)
            label = "Today" if day_str == today_str else dt_d.strftime("%a, %b %d")
            code_d = int(d_codes[idx]) if idx < len(d_codes) and d_codes[idx] is not None else 0
            cond_d, icon_d = WMO_WEATHER_MAP.get(code_d, ("Clear Sky", "01d"))
            d_min = round(float(d_tmins[idx]), 1)
            d_max = round(float(d_tmaxs[idx]), 1)
            d_pop = round(float(d_pops[idx] or 0.0), 1) if idx < len(d_pops) else 0.0
            d_rain = round(float(d_rains[idx] or 0.0), 1) if idx < len(d_rains) else 0.0
            d_wind = round(float(d_winds[idx] or 0.0), 1) if idx < len(d_winds) else wind_speed_kmh
            d_et0 = round(float(d_et0s[idx]), 2) if idx < len(d_et0s) and d_et0s[idx] is not None else compute_fao_et0((d_min + d_max) / 2.0, humidity, d_wind)

            daily_items.append(
                DailyWeatherForecastItem(
                    date=day_str,
                    day_label=label,
                    temp_min=d_min,
                    temp_max=d_max,
                    humidity=humidity,
                    rainfall_probability=d_pop,
                    expected_precipitation_mm=d_rain,
                    wind_speed=d_wind,
                    weather_condition=cond_d,
                    weather_icon=icon_d,
                    et0_mm=d_et0,
                )
            )

        today_pop = daily_items[0].rainfall_probability if daily_items else (hourly_items[0].rainfall_probability if hourly_items else 0.0)
        today_rain_mm = daily_items[0].expected_precipitation_mm if daily_items else current_rain_mm
        et0_today = daily_items[0].et0_mm if (daily_items and daily_items[0].et0_mm is not None) else compute_fao_et0(temp_c, humidity, wind_speed_kmh)
        sunrise_iso = d_sunrises[0] if d_sunrises else None
        sunset_iso = d_sunsets[0] if d_sunsets else None

        resolved_name = geo_label or (f"{field.district}, {field.state}" if field.district else field.location)

        record = WeatherData(
            field_id=field.field_id,
            temperature=temp_c,
            feels_like=feels_like_c,
            temp_min=daily_items[0].temp_min if daily_items else temp_c,
            temp_max=daily_items[0].temp_max if daily_items else temp_c,
            humidity=humidity,
            rainfall_probability=today_pop,
            expected_precipitation_mm=round(max(current_rain_mm, today_rain_mm), 1),
            wind_speed=wind_speed_kmh,
            weather_condition=condition,
            weather_icon=icon,
            et0_mm=et0_today,
            latitude=lat,
            longitude=lon,
            sunrise=sunrise_iso,
            sunset=sunset_iso,
            forecast_timestamp=obs_utc,
            is_live=True,
            provider="open-meteo",
            location_name=resolved_name,
        )

        return (record, hourly_items, daily_items, loc_source, "Live Open-Meteo Meteorological Feed")


class WeatherService:
    @staticmethod
    def _get_provider() -> BaseWeatherProvider:
        key = settings.OPENWEATHER_API_KEY.strip()
        if key and key != "your_openweathermap_api_key_here":
            return OpenWeatherMapProvider(api_key=key, base_url=settings.OPENWEATHER_BASE_URL)
        return OpenMeteoProvider()

    @staticmethod
    async def fetch_and_store_weather(db: Session, field_id: str) -> WeatherResponse:
        field = db.query(Field).filter(Field.field_id == field_id.strip()).first()
        if not field:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Field '{field_id}' not found.",
            )

        farmer = db.query(Farmer).filter(Farmer.farmer_id == field.farmer_id).first()
        provider = WeatherService._get_provider()

        try:
            weather_record, hourly_items, daily_items, loc_source, status_msg = await provider.get_weather(
                db, field, farmer
            )
        except HTTPException:
            raise
        except httpx.TimeoutException as exc:
            logger.error("Weather API timeout for field %s: %s", field_id, exc)
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Weather service request timed out. Please retry shortly.",
            )
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            logger.error("Weather API HTTP %s for field %s: %s", code, field_id, exc)
            if code == 401:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Weather provider authentication failed (HTTP 401). Verify OPENWEATHER_API_KEY.",
                )
            if code == 429:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Weather provider rate limit exceeded (HTTP 429). Please retry in a moment.",
                )
            if code == 400:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid location coordinates supplied to weather provider.",
                )
            if code == 404:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Weather location for '{field.field_name}' could not be found.",
                )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"External weather service returned HTTP {code}.",
            )
        except httpx.RequestError as exc:
            logger.error("Weather API network error for field %s: %s", field_id, exc)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Weather service is temporarily unavailable. Check network connectivity and retry.",
            )

        db.add(weather_record)
        db.commit()
        db.refresh(weather_record)

        # Compute agronomic rain-delay intelligence from real precipitation forecast
        current_pop = float(weather_record.rainfall_probability or 0.0)
        next_24h_rain_mm = float(weather_record.expected_precipitation_mm or 0.0)
        max_pop = current_pop
        if hourly_items:
            max_pop = max(max_pop, max(float(item.rainfall_probability or 0.0) for item in hourly_items))
        if daily_items:
            max_pop = max(max_pop, float(daily_items[0].rainfall_probability or 0.0))
            next_24h_rain_mm = max(next_24h_rain_mm, float(daily_items[0].expected_precipitation_mm or 0.0))

        et0_val = float(
            weather_record.et0_mm
            if weather_record.et0_mm is not None
            else compute_fao_et0(weather_record.temperature, weather_record.humidity, weather_record.wind_speed)
        )

        if (max_pop >= 60.0 and next_24h_rain_mm >= 4.0) or max_pop >= 70.0:
            should_delay = True
            rec = "Postpone Irrigation (Significant Rain Expected)"
            explanation = (
                f"Forecast shows {max_pop:.0f}% rain probability with ~{next_24h_rain_mm:.1f} mm expected rainfall. "
                f"Delay scheduled irrigation to prevent root-zone waterlogging and conserve water."
            )
        elif max_pop >= 45.0 and next_24h_rain_mm >= 2.0:
            should_delay = True
            rec = "Moderate Rain Risk: Reduce or Defer Watering"
            explanation = (
                f"Moderate precipitation risk ({max_pop:.0f}%, ~{next_24h_rain_mm:.1f} mm). "
                f"Reduce irrigation volume or defer until rainfall passes."
            )
        elif weather_record.temperature >= 33.0 or et0_val >= 5.5:
            should_delay = False
            rec = "High Evaporative Demand: Irrigate Early Morning / Evening"
            explanation = (
                f"High ambient temperature ({weather_record.temperature}°C) and ET₀ ({et0_val} mm/day) with only "
                f"{max_pop:.0f}% rain probability ({next_24h_rain_mm:.1f} mm). Schedule drip/sprinkler cycle during low-evaporation hours."
            )
        else:
            should_delay = False
            rec = "Proceed with Planned Irrigation"
            explanation = (
                f"Low rainfall ({max_pop:.0f}% probability, {next_24h_rain_mm:.1f} mm expected) at "
                f"{weather_record.temperature}°C and {weather_record.humidity}% RH (ET₀ {et0_val} mm/day). "
                f"Proceed with moisture-driven irrigation schedule."
            )

        return WeatherResponse(
            weather_id=weather_record.weather_id,
            field_id=field.field_id,
            field_name=field.field_name,
            location_resolved=weather_record.location_name or f"{field.district}, {field.state}",
            location_source=loc_source,
            latitude=weather_record.latitude,
            longitude=weather_record.longitude,
            temperature=weather_record.temperature,
            feels_like=weather_record.feels_like,
            temp_min=weather_record.temp_min,
            temp_max=weather_record.temp_max,
            humidity=weather_record.humidity,
            rainfall_probability=weather_record.rainfall_probability,
            wind_speed=weather_record.wind_speed,
            weather_condition=weather_record.weather_condition,
            weather_icon=weather_record.weather_icon,
            sunrise=weather_record.sunrise,
            sunset=weather_record.sunset,
            et0_mm=et0_val,
            forecast_timestamp=weather_record.forecast_timestamp,
            created_at=weather_record.created_at,
            provider=weather_record.provider,
            is_live=weather_record.is_live,
            status_message=status_msg,
            expected_precipitation_mm=round(next_24h_rain_mm, 1),
            irrigation_recommendation=rec,
            delay_explanation=explanation,
            should_delay_irrigation=should_delay,
            upcoming_forecast=hourly_items,
            hourly_forecast=hourly_items,
            daily_forecast=daily_items,
        )

    @staticmethod
    async def ensure_fresh_weather_for_field(
        db: Session,
        field: Field,
        max_age_minutes: int = 20,
    ) -> Optional[WeatherData]:
        """Returns recent live weather for a field, refreshing from API if stale or missing."""
        latest = (
            db.query(WeatherData)
            .filter(WeatherData.field_id == field.field_id, WeatherData.is_live.is_(True))
            .order_by(WeatherData.created_at.desc())
            .first()
        )
        now_utc = datetime.now(timezone.utc)
        if latest and latest.created_at:
            created = latest.created_at
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            age_mins = (now_utc - created).total_seconds() / 60.0
            # Verify stored weather matches current field coordinates if coordinates exist
            coords_match = True
            target_lat = field.gps_latitude if field.gps_latitude is not None else field.latitude
            target_lon = field.gps_longitude if field.gps_longitude is not None else field.longitude
            if target_lat is not None and target_lon is not None and latest.latitude is not None and latest.longitude is not None:
                coords_match = abs(latest.latitude - target_lat) < 0.05 and abs(latest.longitude - target_lon) < 0.05
            if age_mins <= max_age_minutes and coords_match:
                return latest

        try:
            await WeatherService.fetch_and_store_weather(db, field.field_id)
            return (
                db.query(WeatherData)
                .filter(WeatherData.field_id == field.field_id)
                .order_by(WeatherData.created_at.desc())
                .first()
            )
        except Exception as exc:
            logger.warning("Could not refresh live weather for field %s during ML inference: %s", field.field_id, exc)
            return (
                db.query(WeatherData)
                .filter(WeatherData.field_id == field.field_id)
                .order_by(WeatherData.created_at.desc())
                .first()
            )
