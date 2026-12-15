"""Stage 17 Tests: Advanced Water Conservation & Sustainability Analytics."""
from datetime import datetime, timedelta, timezone
import random
import uuid

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import (
    IrrigationHistory,
    IrrigationScheduleRecord,
    ValveCommandRecord,
)
from app.models.sensor import Sensor, SensorReading
from app.models.weather import WeatherData


def _register_farmer(client: TestClient, tag: str, lang: str = "en"):
    unique = uuid.uuid4().hex[:6]
    mobile = f"9{''.join(str(random.randint(0, 9)) for _ in range(9))}"
    res = client.post(
        "/api/auth/register",
        json={
            "farmer_name": f"SusFarmer {tag} {unique}",
            "email": f"sus.{tag}.{unique}@example.com",
            "mobile_number": mobile,
            "password": "Password@123",
            "confirm_password": "Password@123",
            "state": "Karnataka",
            "district": "Dharwad",
            "preferred_language": lang,
        },
    )
    assert res.status_code in (200, 201), res.text
    d = res.json()
    return d["farmer"]["farmer_id"], {"Authorization": f"Bearer {d['access_token']}"}


def _create_field(
    client: TestClient,
    headers: dict,
    farmer_id: str,
    name: str,
    crop: str,
    sensor_id: str,
    area_acres: float = 2.0,
):
    res = client.post(
        "/api/fields/",
        headers=headers,
        json={
            "farmer_id": farmer_id,
            "field_name": name,
            "location": "Sector S17",
            "state": "Karnataka",
            "district": "Dharwad",
            "area_acres": area_acres,
            "crop_type": crop,
            "growth_stage": "Vegetative",
            "soil_type": "Loam",
            "irrigation_method": "Drip",
            "sensor_id": sensor_id,
            "sensor_type": "Capacitive Moisture Probe",
            "moisture_threshold_min": 40.0,
            "moisture_threshold_max": 75.0,
        },
    )
    assert res.status_code in (200, 201), res.text
    return res.json()["field_id"]


def _cleanup_farmer(farmer_id: str):
    db = SessionLocal()
    try:
        db.query(ValveCommandRecord).filter(ValveCommandRecord.farmer_id == farmer_id).delete(synchronize_session=False)
        db.query(IrrigationScheduleRecord).filter(IrrigationScheduleRecord.farmer_id == farmer_id).delete(synchronize_session=False)
        db.query(IrrigationHistory).filter(IrrigationHistory.farmer_id == farmer_id).delete(synchronize_session=False)
        fields = db.query(Field).filter(Field.farmer_id == farmer_id).all()
        fids = [f.field_id for f in fields]
        if fids:
            db.query(WeatherData).filter(WeatherData.field_id.in_(fids)).delete(synchronize_session=False)
            db.query(SensorReading).filter(SensorReading.field_id.in_(fids)).delete(synchronize_session=False)
            db.query(Sensor).filter(Sensor.field_id.in_(fids)).delete(synchronize_session=False)
            db.query(Field).filter(Field.field_id.in_(fids)).delete(synchronize_session=False)
        db.query(Farmer).filter(Farmer.farmer_id == farmer_id).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_1_auth_isolation_and_query_validation():
    client = TestClient(app)
    assert client.get("/api/analytics/sustainability").status_code == 401

    f1_id, h1 = _register_farmer(client, "iso1")
    f2_id, h2 = _register_farmer(client, "iso2")
    try:
        fid2 = _create_field(client, h2, f2_id, "F2 Rice", "Rice", f"SEN-S17-{uuid.uuid4().hex[:6]}")

        # Cross-farmer field access denied
        res_iso = client.get(f"/api/analytics/sustainability?field_id={fid2}", headers=h1)
        assert res_iso.status_code in (403, 404), res_iso.text

        # Invalid period / date_range / reversed dates return 400
        assert client.get("/api/analytics/sustainability?period=hourly", headers=h1).status_code == 400
        assert client.get("/api/analytics/sustainability?date_range=5y", headers=h1).status_code == 400
        assert (
            client.get(
                "/api/analytics/sustainability?start_date=2026-12-10&end_date=2026-12-01",
                headers=h1,
            ).status_code
            == 400
        )

        # Clean empty state works without fabricating water usage
        res_empty = client.get("/api/analytics/sustainability", headers=h1)
        assert res_empty.status_code == 200, res_empty.text
        body = res_empty.json()
        assert body["is_verified_measured_savings"] is False
        assert body["actual_recorded_water_liters"] is None
        assert body["availability_status"] == "no_records"
        assert body["total_irrigation_cycles"] == 0
    finally:
        _cleanup_farmer(f1_id)
        _cleanup_farmer(f2_id)


def test_2_actual_vs_unmetered_and_no_fabricated_savings():
    client = TestClient(app)
    f_id, headers = _register_farmer(client, "metered")
    try:
        sen_m = f"SEN-S17M-{uuid.uuid4().hex[:6].upper()}"
        sen_u = f"SEN-S17U-{uuid.uuid4().hex[:6].upper()}"
        sen_x = f"SEN-S17X-{uuid.uuid4().hex[:6].upper()}"
        fid_metered = _create_field(client, headers, f_id, "South Rice Plot", "Rice", sen_m)
        fid_unmetered = _create_field(client, headers, f_id, "North Maize Plot", "Maize", sen_u)
        fid_missing = _create_field(client, headers, f_id, "West Wheat Missing", "Wheat", sen_x)
        now = datetime.now(timezone.utc)

        db = SessionLocal()
        try:
            # Fresh sensor reading on South Rice Plot (below threshold -> positive estimated req)
            db.add(
                SensorReading(
                    sensor_id=sen_m,
                    field_id=fid_metered,
                    soil_moisture=32.0,
                    air_temperature=29.0,
                    humidity=62.0,
                    is_simulated=False,
                    reading_timestamp=now - timedelta(minutes=20),
                )
            )
            # Stale reading on North Maize Plot (> 6 hours old) + only unmetered cycle
            db.add(
                SensorReading(
                    sensor_id=sen_u,
                    field_id=fid_unmetered,
                    soil_moisture=48.0,
                    air_temperature=27.0,
                    humidity=60.0,
                    is_simulated=True,
                    reading_timestamp=now - timedelta(hours=12),
                )
            )
            # Metered irrigation on South Rice Plot
            db.add(
                IrrigationHistory(
                    field_id=fid_metered,
                    farmer_id=f_id,
                    field_name="South Rice Plot",
                    crop_name="Rice",
                    mode="physical_iot",
                    status="Completed",
                    duration_minutes=40,
                    water_volume_liters=1250.0,
                    started_at=now - timedelta(days=1),
                )
            )
            # Unmetered irrigation on North Maize Plot (water_volume_liters=None)
            db.add(
                IrrigationHistory(
                    field_id=fid_unmetered,
                    farmer_id=f_id,
                    field_name="North Maize Plot",
                    crop_name="Maize",
                    mode="simulation",
                    status="Completed",
                    duration_minutes=30,
                    water_volume_liters=None,
                    started_at=now - timedelta(days=1),
                )
            )
            # Persisted ML schedule record for South Rice Plot
            db.add(
                IrrigationScheduleRecord(
                    farmer_id=f_id,
                    field_id=fid_metered,
                    field_name="South Rice Plot",
                    crop_type="Rice",
                    area_acres=2.0,
                    scheduled_date=now.strftime("%Y-%m-%d"),
                    time_slot="05:30 - 07:30",
                    recommended_start_time="06:00 AM",
                    duration_minutes=35,
                    status="scheduled",
                    action="SCHEDULED_TODAY",
                    urgency="MEDIUM",
                    irrigation_required=True,
                    estimated_requirement_liters=1000.0,
                    ml_predicted_volume_liters=920.0,
                    recommended_volume_liters=950.0,
                    water_conserved_liters=50.0,
                    explanation="ML ensemble schedule optimization based on low soil moisture.",
                    created_at=now - timedelta(hours=1),
                )
            )
            # Weather forecast with rainfall on North Maize Plot
            db.add(
                WeatherData(
                    field_id=fid_unmetered,
                    temperature=26.5,
                    humidity=82.0,
                    rainfall_probability=80.0,
                    expected_precipitation_mm=14.5,
                    wind_speed=8.0,
                    weather_condition="Rain expected",
                    forecast_timestamp=now + timedelta(hours=3),
                    is_live=True,
                )
            )
            db.commit()
        finally:
            db.close()

        res = client.get("/api/analytics/sustainability?period=weekly&date_range=30d", headers=headers)
        assert res.status_code == 200, res.text
        d = res.json()

        # Exact metered accounting; unmetered excluded from actual liters
        assert d["actual_recorded_water_liters"] == 1250.0
        assert d["metered_cycles_count"] == 1
        assert d["unmetered_cycles_count"] == 1
        assert d["total_irrigation_cycles"] == 2
        assert d["water_completeness_pct"] == 50.0
        assert d["availability_status"] == "partial_metered"
        assert d["is_verified_measured_savings"] is False

        # Stale / unmetered / missing detection + localization keys
        assert d["fresh_telemetry_fields_count"] == 1
        assert d["stale_or_missing_fields_count"] == 2
        assert len(d["limitations"]) >= 2
        for lim in d["limitations"]:
            assert {"en", "hi", "kn"}.issubset(lim.keys())

        # Per-field assertions
        by_field = {fc["field_id"]: fc for fc in d["field_comparisons"]}
        rice = by_field[fid_metered]
        maize = by_field[fid_unmetered]
        wheat_missing = by_field[fid_missing]

        assert rice["actual_recorded_water_liters"] == 1250.0
        assert rice["estimated_requirement_liters"] is not None and rice["estimated_requirement_liters"] > 0
        assert rice["ml_predicted_volume_liters"] == 920.0
        expected_diff = round(1250.0 - rice["estimated_requirement_liters"], 1)
        assert rice["actual_vs_estimated_diff_liters"] == expected_diff
        assert rice["efficiency_indicator_pct"] is not None
        assert rice["is_stale_sensor"] is False

        # Unmetered + stale maize field MUST NOT fabricate actual water or estimated ETc
        assert maize["actual_recorded_water_liters"] is None
        assert maize["estimated_requirement_liters"] is None
        assert maize["actual_vs_estimated_diff_liters"] is None
        assert maize["efficiency_indicator_pct"] is None
        assert maize["is_stale_sensor"] is True
        assert maize["unmetered_cycles"] == 1

        # Missing-telemetry wheat field MUST flag has_missing_data and avoid fabrication
        assert wheat_missing["has_missing_data"] is True
        assert wheat_missing["actual_recorded_water_liters"] is None
        assert wheat_missing["estimated_requirement_liters"] is None

        # Check recommendations localization & keys
        rec_keys = {r["key"] for r in d["recommendations"]}
        assert "unmetered_fields" in rec_keys
        assert "stale_or_missing_sensors" in rec_keys
        assert "rain_deferral_opportunity" in rec_keys
        for rec in d["recommendations"]:
            assert {"en", "hi", "kn"}.issubset(rec["title_i18n"].keys())
            assert {"en", "hi", "kn"}.issubset(rec["description_i18n"].keys())

        # Crop-only filter on Maize verifies pure unmetered state
        res_maize = client.get("/api/analytics/sustainability?crop_type=Maize", headers=headers)
        assert res_maize.status_code == 200
        dm = res_maize.json()
        assert dm["actual_recorded_water_liters"] is None
        assert dm["availability_status"] == "unmetered"
        assert len(dm["field_comparisons"]) == 1
        assert dm["field_comparisons"][0]["crop_type"] == "Maize"

        # Period aggregation variants: daily, monthly, seasonal
        for p in ("daily", "monthly", "seasonal"):
            rp = client.get(f"/api/analytics/sustainability?period={p}", headers=headers)
            assert rp.status_code == 200, rp.text
            assert rp.json()["period"] == p
            assert len(rp.json()["time_series"]) >= 1
    finally:
        _cleanup_farmer(f_id)


def test_3_sustainability_pdf_report_multilingual_and_isolation():
    client = TestClient(app)
    f1_id, h1 = _register_farmer(client, "pdf1", lang="hi")
    f2_id, h2 = _register_farmer(client, "pdf2", lang="en")
    try:
        sen_p = f"SEN-S17P-{uuid.uuid4().hex[:6].upper()}"
        sen_o = f"SEN-S17O-{uuid.uuid4().hex[:6].upper()}"
        fid1 = _create_field(client, h1, f1_id, "Dharwad Tomato", "Tomato", sen_p)
        fid2 = _create_field(client, h2, f2_id, "Other Cotton", "Cotton", sen_o)
        now = datetime.now(timezone.utc)

        db = SessionLocal()
        try:
            db.add(
                SensorReading(
                    sensor_id=sen_p,
                    field_id=fid1,
                    soil_moisture=38.0,
                    air_temperature=28.0,
                    humidity=64.0,
                    is_simulated=False,
                    reading_timestamp=now - timedelta(minutes=15),
                )
            )
            db.add(
                IrrigationHistory(
                    field_id=fid1,
                    farmer_id=f1_id,
                    field_name="Dharwad Tomato",
                    crop_name="Tomato",
                    mode="physical_iot",
                    status="Completed",
                    duration_minutes=25,
                    water_volume_liters=640.0,
                    started_at=now - timedelta(hours=4),
                )
            )
            db.commit()
        finally:
            db.close()

        types_res = client.get("/api/reports/types", headers=h1)
        assert types_res.status_code == 200
        assert "sustainability_analytics" in types_res.json()["report_types"]

        for lang in ("en", "hi", "kn"):
            pdf_res = client.get(
                f"/api/reports/pdf?report_type=sustainability_analytics&field_id={fid1}&language={lang}",
                headers=h1,
            )
            assert pdf_res.status_code == 200, pdf_res.text
            assert pdf_res.headers["content-type"].startswith("application/pdf")
            assert pdf_res.content.startswith(b"%PDF-")
            assert len(pdf_res.content) > 1500

        # Cross-farmer PDF export blocked
        blocked = client.get(
            f"/api/reports/pdf?report_type=sustainability_analytics&field_id={fid2}",
            headers=h1,
        )
        assert blocked.status_code in (403, 404)
    finally:
        _cleanup_farmer(f1_id)
        _cleanup_farmer(f2_id)
