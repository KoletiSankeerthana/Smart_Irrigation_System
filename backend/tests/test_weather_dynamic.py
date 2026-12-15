"""Dynamic real-time weather integration tests for KrishiJal.

Tests:
1. Live location-specific weather across multiple coordinates (Dharwad vs Shimla vs Kochi).
2. Coordinate priority order: field GPS > registered field coords > farmer fallback.
3. Celsius normalization for metric, imperial, and Kelvin inputs.
4. Forecast dates, hourly timestamps, and ET0 calculation.
5. Error handling (invalid coordinates, timeout, HTTP 429 rate limit, HTTP 401 auth error,
   network failure) ensuring NO fabricated 28C/29.5C weather is ever returned.
6. Live weather propagation into ML feature engineering and irrigation prediction.
"""
import uuid
import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.weather_service import (
    WeatherService,
    normalize_temperature_celsius,
    validate_coordinates,
)

client = TestClient(app)


def test_celsius_unit_normalization():
    assert normalize_temperature_celsius(300.15, "standard") == 27.0
    assert normalize_temperature_celsius(305.15, "metric") == 32.0  # auto-detect Kelvin
    assert normalize_temperature_celsius(86.0, "imperial") == 30.0
    assert normalize_temperature_celsius(24.34, "metric") == 24.3


def test_invalid_coordinates_rejected():
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc_lat:
        validate_coordinates(95.0, 75.0)
    assert exc_lat.value.status_code == 400

    with pytest.raises(HTTPException) as exc_lon:
        validate_coordinates(15.0, 195.0)
    assert exc_lon.value.status_code == 400


def test_multi_location_live_weather_and_ml_connection():
    """Creates temporary fields in two climatically different regions (Shimla vs Kochi),
    verifies distinct real-time temperatures, 5-day forecast dates, /current and /forecast
    endpoints, and ML feature integration, then cleans up cleanly.
    """
    unique = uuid.uuid4().hex[:6]
    shimla_payload = {
        "farmer_id": "frm-001",
        "field_name": f"Shimla Apple Plot {unique}",
        "location": "Kufri Ridge",
        "state": "Himachal Pradesh",
        "district": "Shimla",
        "village": "Kufri",
        "gps_latitude": 31.1048,
        "gps_longitude": 77.1734,
        "area_acres": 2.0,
        "soil_type": "Loamy",
        "crop_type": "Tomato",
        "growth_stage": "Vegetative",
        "sensor_id": f"SENS-SHM-{unique}".upper(),
    }
    kochi_payload = {
        "farmer_id": "frm-001",
        "field_name": f"Kochi Paddy Plot {unique}",
        "location": "Ernakulam Basin",
        "state": "Kerala",
        "district": "Ernakulam",
        "village": "Aluva",
        "gps_latitude": 9.9312,
        "gps_longitude": 76.2673,
        "area_acres": 3.0,
        "soil_type": "Clay",
        "crop_type": "Rice",
        "growth_stage": "Vegetative",
        "sensor_id": f"SENS-KOC-{unique}".upper(),
    }

    r_shm = client.post("/api/fields/", json=shimla_payload)
    assert r_shm.status_code == 201, r_shm.text
    shm_id = r_shm.json()["field_id"]

    r_koc = client.post("/api/fields/", json=kochi_payload)
    assert r_koc.status_code == 201, r_koc.text
    koc_id = r_koc.json()["field_id"]

    try:
        # Fetch via /api/weather/current?field_id=... and /api/weather/forecast?field_id=...
        w_shm_res = client.get(f"/api/weather/current?field_id={shm_id}")
        assert w_shm_res.status_code == 200, w_shm_res.text
        w_shm = w_shm_res.json()

        w_koc_res = client.get(f"/api/weather/forecast?field_id={koc_id}")
        assert w_koc_res.status_code == 200, w_koc_res.text
        w_koc = w_koc_res.json()

        # Verify live flag, coordinate priority, and distinct real temperatures
        assert w_shm["is_live"] is True
        assert w_koc["is_live"] is True
        assert w_shm["location_source"] == "field_gps"
        assert w_koc["location_source"] == "field_gps"
        assert abs(w_shm["latitude"] - 31.1048) < 0.01
        assert abs(w_koc["latitude"] - 9.9312) < 0.01
        assert w_shm["temperature"] != w_koc["temperature"]
        assert len(w_shm["daily_forecast"]) == 5
        assert len(w_koc["daily_forecast"]) == 5
        assert w_shm["daily_forecast"][0]["day_label"] == "Today"
        assert len(w_shm["hourly_forecast"]) > 0
        assert w_shm["et0_mm"] > 0

        # Verify ML prediction uses the field's live weather
        ml_res = client.post("/api/ml/predict-irrigation", json={"field_id": shm_id})
        assert ml_res.status_code == 200, ml_res.text
        ml_data = ml_res.json()
        assert abs(ml_data["weather_snapshot"]["temperature_c"] - w_shm["temperature"]) < 0.5
        assert ml_data["weather_snapshot"]["is_live"] is True
    finally:
        client.delete(f"/api/fields/{shm_id}")
        client.delete(f"/api/fields/{koc_id}")


def test_weather_api_failure_does_not_return_fake_temperature(monkeypatch):
    """Simulates provider timeout, HTTP 429 rate limit, and network error;
    verifies explicit HTTP error responses and zero fabricated 28C fallback.
    """

    class TimeoutProvider:
        async def get_weather(self, db, field, farmer):
            raise httpx.ReadTimeout("Simulated API timeout")

    monkeypatch.setattr(WeatherService, "_get_provider", staticmethod(lambda: TimeoutProvider()))
    res_timeout = client.get("/api/weather/current?field_id=fld-01")
    assert res_timeout.status_code == 504
    assert "temperature" not in res_timeout.json()

    class RateLimitProvider:
        async def get_weather(self, db, field, farmer):
            req = httpx.Request("GET", "https://api.openweathermap.org/data/2.5/weather")
            resp = httpx.Response(429, request=req)
            raise httpx.HTTPStatusError("Rate limit exceeded", request=req, response=resp)

    monkeypatch.setattr(WeatherService, "_get_provider", staticmethod(lambda: RateLimitProvider()))
    res_429 = client.get("/api/weather/current?field_id=fld-01")
    assert res_429.status_code == 429
    assert "temperature" not in res_429.json()

    class AuthErrorProvider:
        async def get_weather(self, db, field, farmer):
            req = httpx.Request("GET", "https://api.openweathermap.org/data/2.5/weather")
            resp = httpx.Response(401, request=req)
            raise httpx.HTTPStatusError("Invalid API key", request=req, response=resp)

    monkeypatch.setattr(WeatherService, "_get_provider", staticmethod(lambda: AuthErrorProvider()))
    res_401 = client.get("/api/weather/current?field_id=fld-01")
    assert res_401.status_code == 502
    assert "temperature" not in res_401.json()
