import uuid
from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models.field import Field
from app.models.sensor import SensorReading, Sensor

client = TestClient(app)


def test_health_check():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"


def test_field_registration_sensor_ingestion_weather_and_cleanup():
    unique_suffix = uuid.uuid4().hex[:6]
    test_sensor_id = f"SENS-TEST-{unique_suffix}".upper()
    test_email = f"test_{unique_suffix}@krishijal.in"
    test_mobile = f"9876{str(uuid.uuid4().int)[:6]}"

    # 1. Register Field + Inline Farmer + Sensor
    field_payload = {
        "farmer_name": "Test Farmer",
        "mobile_number": test_mobile,
        "email": test_email,
        "farm_name": "Test Organic Farm",
        "field_name": f"Test Plot {unique_suffix}",
        "location": "North Sector",
        "state": "Karnataka",
        "district": "Dharwad",
        "village": "Navalgund",
        "area_acres": 2.5,
        "soil_type": "Black Soil",
        "crop_type": "Wheat",
        "crop_variety": "Sharbati",
        "sowing_date": "2026-11-01",
        "growth_stage": "Seedling",
        "sensor_id": test_sensor_id,
        "sensor_type": "Capacitive Probe",
        "sensor_installation_date": "2026-11-01",
        "sensor_location": "Center",
    }
    res = client.post("/api/fields/", json=field_payload)
    assert res.status_code == 201, res.text
    field_data = res.json()
    field_id = field_data["field_id"]
    assert field_data["field_name"] == field_payload["field_name"]
    assert len(field_data["sensors"]) == 1
    assert field_data["sensors"][0]["sensor_id"] == test_sensor_id

    try:
        # 2. Get all fields and single field
        list_res = client.get("/api/fields/")
        assert list_res.status_code == 200
        assert any(f["field_id"] == field_id for f in list_res.json())

        get_res = client.get(f"/api/fields/{field_id}")
        assert get_res.status_code == 200
        assert get_res.json()["field_id"] == field_id

        # 3. Update field
        put_res = client.put(f"/api/fields/{field_id}", json={"growth_stage": "Vegetative", "area_acres": 3.0})
        assert put_res.status_code == 200
        assert put_res.json()["growth_stage"] == "Vegetative"
        assert put_res.json()["area_acres"] == 3.0

        # 4. Sensor Data Validation: Reject invalid moisture (>100)
        bad_moisture = client.post(
            "/api/sensors/data",
            json={
                "sensor_id": test_sensor_id,
                "soil_moisture": 125.0,
                "reading_timestamp": "2026-11-12T10:30:00Z",
            },
        )
        assert bad_moisture.status_code == 422

        # 5. Sensor Data Validation: Reject invalid pH (>14)
        bad_ph = client.post(
            "/api/sensors/data",
            json={
                "sensor_id": test_sensor_id,
                "soil_moisture": 45.0,
                "soil_ph": 16.5,
                "reading_timestamp": "2026-11-12T10:30:00Z",
            },
        )
        assert bad_ph.status_code == 422

        # 6. Sensor Data Validation: Reject malformed timestamp
        bad_ts = client.post(
            "/api/sensors/data",
            json={
                "sensor_id": test_sensor_id,
                "soil_moisture": 45.0,
                "reading_timestamp": "not-a-timestamp",
            },
        )
        assert bad_ts.status_code == 422

        # 7. Sensor Data Validation: Reject unregistered sensor_id
        unknown_sensor = client.post(
            "/api/sensors/data",
            json={
                "sensor_id": "SENS-NON-EXISTENT-999",
                "soil_moisture": 45.0,
                "reading_timestamp": "2026-11-12T10:30:00Z",
            },
        )
        assert unknown_sensor.status_code == 404

        # 8. Valid Sensor Reading #1 (with lowercase sensor_id to test normalization)
        r1 = client.post(
            "/api/sensors/data",
            json={
                "sensor_id": test_sensor_id.lower(),
                "field_id": field_id,
                "soil_moisture": 42.5,
                "soil_temperature": 27.5,
                "air_temperature": 31.0,
                "soil_ph": 6.5,
                "reading_timestamp": "2026-11-12T10:30:00Z",
                "is_simulated": True,
            },
        )
        assert r1.status_code == 201, r1.text
        assert r1.json()["reading"]["sensor_id"] == test_sensor_id
        assert r1.json()["reading"]["field_id"] == field_id
        assert r1.json()["is_simulated"] is True

        # 9. Duplicate submission at exact same timestamp should return 409 Conflict
        dup = client.post(
            "/api/sensors/data",
            json={
                "sensor_id": test_sensor_id,
                "soil_moisture": 42.5,
                "reading_timestamp": "2026-11-12T10:30:00Z",
            },
        )
        assert dup.status_code == 409

        # 10. Valid Sensor Reading #2 (preserves historical reading #1)
        r2 = client.post(
            "/api/sensors/data",
            json={
                "sensor_id": test_sensor_id,
                "soil_moisture": 48.0,
                "soil_temperature": 26.8,
                "reading_timestamp": "2026-11-12T11:30:00Z",
            },
        )
        assert r2.status_code == 201

        # 11. Retrieve historical readings for sensor & field, and latest reading
        hist_sensor = client.get(f"/api/sensors/data/{test_sensor_id}")
        assert hist_sensor.status_code == 200
        assert len(hist_sensor.json()) == 2

        hist_field = client.get(f"/api/fields/{field_id}/sensor-readings")
        assert hist_field.status_code == 200
        assert len(hist_field.json()) == 2

        latest_res = client.get(f"/api/sensors/latest/{field_id}")
        assert latest_res.status_code == 200
        assert latest_res.json()["soil_moisture"] == 48.0

        # 12. Weather Forecast Endpoint
        weather_res = client.get(f"/api/weather/{field_id}")
        assert weather_res.status_code == 200, weather_res.text
        w_data = weather_res.json()
        assert w_data["field_id"] == field_id
        assert "temperature" in w_data
        assert "humidity" in w_data
        assert "rainfall_probability" in w_data
        assert "wind_speed" in w_data
        assert "weather_condition" in w_data
        assert "provider" in w_data
    finally:
        # 13. Safe Field Deletion (cascade deletes sensors, readings, weather)
        del_res = client.delete(f"/api/fields/{field_id}")
        assert del_res.status_code == 200
        assert del_res.json()["status"] == "deleted"


def test_sensor_validation_and_field_association():
    # Test sensor belonging to wrong field ID
    res = client.post(
        "/api/sensors/data",
        json={
            "sensor_id": "SENS-RICE-01",
            "field_id": "fld-02",  # SENS-RICE-01 belongs to fld-01, not fld-02!
            "soil_moisture": 45.0,
            "reading_timestamp": "2026-11-13T09:00:00Z",
        },
    )
    assert res.status_code == 400
    assert "belongs to field 'fld-01'" in res.json()["detail"]

    # Test missing optional measurements: does not silently default to 0
    unique_ts = datetime.now(timezone.utc).isoformat()
    res_optional = client.post(
        "/api/sensors/data",
        json={
            "sensor_id": "SENS-RICE-01",
            "soil_moisture": 62.0,
            "reading_timestamp": unique_ts,
            # soil_temperature, air_temperature, soil_ph omitted
        },
    )
    assert res_optional.status_code == 201
    reading_data = res_optional.json()["reading"]
    assert reading_data["soil_temperature"] is None
    assert reading_data["air_temperature"] is None
    assert reading_data["soil_ph"] is None

    # Test duplicate reading rejection (409 Conflict)
    res_dup = client.post(
        "/api/sensors/data",
        json={
            "sensor_id": "SENS-RICE-01",
            "soil_moisture": 62.0,
            "reading_timestamp": unique_ts,
        },
    )
    assert res_dup.status_code == 409
    assert "Duplicate reading" in res_dup.json()["detail"]

    # Test historical reading retrieval with date range filters
    range_res = client.get(
        "/api/fields/fld-01/sensor-readings?start_date=2026-11-01T00:00:00Z&end_date=2026-11-13T23:59:59Z&limit=50"
    )
    assert range_res.status_code == 200
    readings = range_res.json()
    assert len(readings) > 0
    for r in readings:
        assert r["field_id"] == "fld-01"


def test_weather_endpoints_and_fallback():
    # Valid existing field
    res = client.get("/api/weather/fld-01")
    assert res.status_code == 200
    data = res.json()
    assert data["field_id"] == "fld-01"
    assert len(data["upcoming_forecast"]) > 0
    assert "status_message" in data

    # Non-existent field returns 404
    bad_field_res = client.get("/api/weather/fld-non-existent-999")
    assert bad_field_res.status_code == 404

    # Weather history retrieval
    hist_res = client.get("/api/weather/fld-01/history")
    assert hist_res.status_code == 200
    assert isinstance(hist_res.json(), list)


def test_ml_dataset_pipeline_and_endpoints():
    # 1. Dataset summary
    sum_res = client.get("/api/ml/dataset/summary")
    assert sum_res.status_code == 200
    summary = sum_res.json()
    assert summary["total_records"] > 0
    assert "target_class_distribution" in summary
    assert "feature_statistics" in summary
    assert "column_definitions" in summary
    assert summary["target_variable"] == "irrigation_required_heuristic"

    # 2. Dataset preview
    prev_res = client.get("/api/ml/dataset/preview?limit=5")
    assert prev_res.status_code == 200
    rows = prev_res.json()
    assert len(rows) > 0
    sample = rows[0]
    expected_cols = [
        "reading_id", "sensor_id", "field_id", "soil_moisture_pct",
        "crop_type", "weather_temperature_c", "irrigation_required_heuristic",
        "days_since_sowing", "moisture_lag_1"
    ]
    for col in expected_cols:
        assert col in sample, f"Expected feature '{col}' missing from ML dataset preview."

    # Verify target variable is binary (0 or 1)
    for r in rows:
        assert r["irrigation_required_heuristic"] in (0, 1)

    # 3. Trigger rebuild
    build_res = client.post("/api/ml/dataset/build")
    assert build_res.status_code == 200
    assert build_res.json()["status"] == "success"

    # 4. Download CSV
    dl_res = client.get("/api/ml/dataset/download")
    assert dl_res.status_code == 200
    assert "text/csv" in dl_res.headers.get("content-type", "")
    assert b"irrigation_required_heuristic" in dl_res.content


def test_historical_analytics_endpoint():
    # Test retrieving historical analytics across all fields
    res = client.get("/api/analytics/historical?date_range=30d")
    assert res.status_code == 200
    data = res.json()

    assert "statistics" in data
    assert "time_series" in data
    assert "daily_activity" in data
    assert "available_fields" in data
    assert "available_sensors" in data
    assert "metadata" in data

    stats = data["statistics"]
    assert stats["total_readings"] > 0
    assert stats["avg_moisture"] > 0
    assert stats["min_moisture"] <= stats["max_moisture"]
    assert stats["latest_reading_moisture"] is not None

    time_series = data["time_series"]
    assert len(time_series) > 0
    first_pt = time_series[0]
    assert "soil_moisture" in first_pt
    assert "formatted_time" in first_pt
    assert "field_name" in first_pt

    # Test filtering by specific field
    res_fld = client.get("/api/analytics/historical?field_id=fld-01&date_range=all")
    assert res_fld.status_code == 200
    fld_data = res_fld.json()
    assert fld_data["statistics"]["total_readings"] > 0
    for pt in fld_data["time_series"]:
        assert pt["field_id"] == "fld-01"

    # Test raw readings list endpoint
    res_raw = client.get("/api/sensors/readings?limit=20")
    assert res_raw.status_code == 200
    assert len(res_raw.json()) > 0

