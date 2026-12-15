"""Stage 6 tests: Field sensor timelines, irrigation history, water usage analytics, and security isolation."""
from datetime import datetime, timedelta, timezone
import random
import uuid
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import IrrigationHistory
from app.models.sensor import Sensor, SensorReading


def _register_farmer(client: TestClient, tag: str):
    unique = uuid.uuid4().hex[:6]
    mobile = f"9{''.join(str(random.randint(0, 9)) for _ in range(9))}"
    res = client.post(
        "/api/auth/register",
        json={
            "farmer_name": f"Stage6 {tag} {unique}",
            "email": f"stage6.{tag}.{unique}@example.com",
            "mobile_number": mobile,
            "password": "Password@123",
            "confirm_password": "Password@123",
            "state": "Karnataka",
            "district": "Mandya",
            "preferred_language": "en",
        },
    )
    assert res.status_code in (200, 201), res.text
    data = res.json()
    return data["farmer"]["farmer_id"], {"Authorization": f"Bearer {data['access_token']}"}


def _create_field(client: TestClient, headers: dict, farmer_id: str, name: str, crop: str, sensor_id: str):
    res = client.post(
        "/api/fields/",
        headers=headers,
        json={
            "farmer_id": farmer_id,
            "field_name": name,
            "location": "Sector East",
            "state": "Karnataka",
            "district": "Mandya",
            "area_acres": 2.5,
            "crop_type": crop,
            "growth_stage": "Vegetative",
            "soil_type": "Alluvial",
            "irrigation_method": "Drip",
            "sensor_id": sensor_id,
            "sensor_type": "Capacitive Moisture Probe",
            "moisture_threshold_min": 35.0,
            "moisture_threshold_max": 75.0,
        },
    )
    assert res.status_code in (200, 201), res.text
    return res.json()["field_id"]


def _cleanup_farmer(farmer_id: str):
    db = SessionLocal()
    try:
        fields = db.query(Field).filter(Field.farmer_id == farmer_id).all()
        fids = [f.field_id for f in fields]
        db.query(IrrigationHistory).filter(IrrigationHistory.farmer_id == farmer_id).delete(synchronize_session=False)
        if fids:
            db.query(SensorReading).filter(SensorReading.field_id.in_(fids)).delete(synchronize_session=False)
            db.query(Sensor).filter(Sensor.field_id.in_(fids)).delete(synchronize_session=False)
            db.query(Field).filter(Field.field_id.in_(fids)).delete(synchronize_session=False)
        db.query(Farmer).filter(Farmer.farmer_id == farmer_id).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_stage6_auth_ownership_and_query_validation():
    with TestClient(app) as client:
        # 1. Unauthenticated requests rejected with 401
        assert client.get("/api/analytics/historical").status_code == 401
        assert client.get("/api/analytics/water-usage").status_code == 401
        assert client.get("/api/irrigation/history").status_code == 401
        assert client.get("/api/sensors/readings").status_code == 401

        fa_id, ha = _register_farmer(client, "ownerA")
        fb_id, hb = _register_farmer(client, "ownerB")
        s_a = f"S6A-{uuid.uuid4().hex[:5]}".upper()
        s_b = f"S6B-{uuid.uuid4().hex[:5]}".upper()

        try:
            field_a = _create_field(client, ha, fa_id, "Plot Alpha", "Rice", s_a)
            field_b = _create_field(client, hb, fb_id, "Plot Beta", "Wheat", s_b)

            # 2. Cross-tenant isolation (Farmer A cannot access Farmer B's field/sensor analytics or irrigation)
            assert client.get(f"/api/analytics/historical?field_id={field_b}", headers=ha).status_code == 403
            assert client.get(f"/api/analytics/water-usage?field_id={field_b}", headers=ha).status_code == 403
            assert client.get(f"/api/irrigation/history?field_id={field_b}", headers=ha).status_code == 403
            assert client.get(f"/api/sensors/readings?field_id={field_b}", headers=ha).status_code == 403
            assert client.get(f"/api/irrigation/valve/status/{field_b}", headers=ha).status_code == 403
            assert (
                client.post(
                    "/api/irrigation/valve/trigger",
                    headers=ha,
                    json={"field_id": field_b, "action": "start", "duration_minutes": 15},
                ).status_code
                == 403
            )
            assert client.get(f"/api/fields/{field_b}/sensor-readings", headers=ha).status_code == 404
            assert client.get(f"/api/sensors/data/{s_b}", headers=ha).status_code == 404

            # Default analytics for Farmer A never exposes field_b
            hist_a = client.get("/api/analytics/historical", headers=ha)
            assert hist_a.status_code == 200
            assert all(f["field_id"] != field_b for f in hist_a.json()["available_fields"])

            # 3. Date range and period validation -> 400 Bad Request
            bad_dates = "start_date=2026-12-10T00:00:00Z&end_date=2026-12-01T00:00:00Z"
            assert client.get(f"/api/analytics/historical?{bad_dates}", headers=ha).status_code == 400
            assert client.get(f"/api/analytics/water-usage?{bad_dates}", headers=ha).status_code == 400
            assert client.get(f"/api/irrigation/history?{bad_dates}", headers=ha).status_code == 400
            assert client.get(f"/api/sensors/readings?{bad_dates}", headers=ha).status_code == 400

            assert client.get("/api/analytics/water-usage?period=quarterly", headers=ha).status_code == 400
            assert client.get("/api/irrigation/history?period=yearly", headers=ha).status_code == 400
            assert client.get("/api/analytics/historical?date_range=decade", headers=ha).status_code == 400
        finally:
            _cleanup_farmer(fa_id)
            _cleanup_farmer(fb_id)


def test_stage6_sensor_timeline_actual_vs_simulated_and_stale_detection():
    with TestClient(app) as client:
        farmer_id, headers = _register_farmer(client, "sensor")
        sensor_id = f"S6TL-{uuid.uuid4().hex[:5]}".upper()

        try:
            field_id = _create_field(client, headers, farmer_id, "Timeline Plot", "Maize", sensor_id)
            now = datetime.now(timezone.utc)
            stale_ts = (now - timedelta(hours=10)).isoformat()
            old_ts = (now - timedelta(days=20)).isoformat()

            # Stale physical reading (10h ago) + old simulated reading (20d ago)
            r1 = client.post(
                "/api/sensors/data",
                headers=headers,
                json={
                    "sensor_id": sensor_id,
                    "field_id": field_id,
                    "soil_moisture": 44.5,
                    "soil_temperature": 25.0,
                    "reading_timestamp": stale_ts,
                    "is_simulated": False,
                },
            )
            assert r1.status_code == 201, r1.text

            # Duplicate timestamp rejected with 409
            dup = client.post(
                "/api/sensors/data",
                headers=headers,
                json={
                    "sensor_id": sensor_id,
                    "field_id": field_id,
                    "soil_moisture": 44.5,
                    "reading_timestamp": stale_ts,
                    "is_simulated": False,
                },
            )
            assert dup.status_code == 409

            r2 = client.post(
                "/api/sensors/data",
                headers=headers,
                json={
                    "sensor_id": sensor_id,
                    "field_id": field_id,
                    "soil_moisture": 39.0,
                    "reading_timestamp": old_ts,
                    "is_simulated": True,
                },
            )
            assert r2.status_code == 201, r2.text

            # All time check: 1 physical + 1 simulated, stale warning triggered (>6h old)
            all_res = client.get(
                f"/api/analytics/historical?field_id={field_id}&date_range=all",
                headers=headers,
            )
            assert all_res.status_code == 200
            body = all_res.json()
            stats = body["statistics"]
            assert stats["total_readings"] == 2
            assert stats["actual_readings_count"] == 1
            assert stats["simulated_readings_count"] == 1
            assert stats["latest_reading_is_stale"] is True
            assert stats["stale_warning"] is not None

            # Daily filter excludes 20-day-old point
            daily_res = client.get(
                f"/api/analytics/historical?field_id={field_id}&date_range=daily",
                headers=headers,
            )
            assert daily_res.status_code == 200
            assert daily_res.json()["statistics"]["total_readings"] == 1
        finally:
            _cleanup_farmer(farmer_id)


def test_stage6_irrigation_history_and_water_usage_missing_vs_recorded():
    with TestClient(app) as client:
        farmer_id, headers = _register_farmer(client, "water")
        s1 = f"S6W1-{uuid.uuid4().hex[:5]}".upper()
        s2 = f"S6W2-{uuid.uuid4().hex[:5]}".upper()

        try:
            f1 = _create_field(client, headers, farmer_id, "North Canal Field", "Rice", s1)
            f2 = _create_field(client, headers, farmer_id, "South Drip Field", "Cotton", s2)

            # 1. Trigger valve WITHOUT target_liters -> water_volume_liters MUST stay None (never estimated)
            trig = client.post(
                "/api/irrigation/valve/trigger",
                headers=headers,
                json={"field_id": f1, "action": "start", "duration_minutes": 25},
            )
            assert trig.status_code == 200, trig.text
            assert trig.json()["water_volume_liters"] is None

            # Stop active cycle
            stop = client.post(
                "/api/irrigation/valve/trigger",
                headers=headers,
                json={"field_id": f1, "action": "stop"},
            )
            assert stop.status_code == 200

            # Water usage should explicitly report unavailable metered data
            unmetered = client.get("/api/analytics/water-usage?period=weekly", headers=headers)
            assert unmetered.status_code == 200
            u_json = unmetered.json()
            assert u_json["recorded_cycles_count"] == 1
            assert u_json["has_recorded_water_data"] is False
            assert u_json["total_water_liters"] == 0.0
            assert "unavailable" in u_json["data_availability_note"].lower()

            # 2. Insert actual metered records at 2h ago, 3d ago, and 20d ago for period filter verification
            now = datetime.now(timezone.utc)
            db = SessionLocal()
            try:
                db.add_all([
                    IrrigationHistory(
                        id=f"irr-test-{uuid.uuid4().hex[:8]}",
                        field_id=f1,
                        farmer_id=farmer_id,
                        field_name="North Canal Field",
                        crop_name="Rice",
                        valve_zone="Zone #1",
                        action="start",
                        mode="physical_iot",
                        hardware_controller_id="ESP32-FLOW-01",
                        hardware_connected=True,
                        status="Completed",
                        duration_minutes=40,
                        water_volume_liters=450.0,
                        trigger_type="IoT Flow Meter",
                        started_at=now - timedelta(hours=2),
                    ),
                    IrrigationHistory(
                        id=f"irr-test-{uuid.uuid4().hex[:8]}",
                        field_id=f2,
                        farmer_id=farmer_id,
                        field_name="South Drip Field",
                        crop_name="Cotton",
                        valve_zone="Zone #2",
                        action="start",
                        mode="simulation",
                        hardware_connected=False,
                        status="Completed",
                        duration_minutes=30,
                        water_volume_liters=320.0,
                        trigger_type="Scheduled Drip",
                        started_at=now - timedelta(days=3),
                    ),
                    IrrigationHistory(
                        id=f"irr-test-{uuid.uuid4().hex[:8]}",
                        field_id=f2,
                        farmer_id=farmer_id,
                        field_name="South Drip Field",
                        crop_name="Cotton",
                        valve_zone="Zone #2",
                        action="start",
                        mode="simulation",
                        hardware_connected=False,
                        status="Completed",
                        duration_minutes=20,
                        water_volume_liters=200.0,
                        trigger_type="Manual Valve",
                        started_at=now - timedelta(days=20),
                    ),
                ])
                db.commit()
            finally:
                db.close()

            # History period filters: daily / weekly / monthly
            h_daily = client.get("/api/irrigation/history?period=daily", headers=headers)
            h_weekly = client.get("/api/irrigation/history?period=weekly", headers=headers)
            h_monthly = client.get("/api/irrigation/history?period=monthly", headers=headers)
            assert h_daily.status_code == 200 and len(h_daily.json()) == 2  # trigger + 2h ago
            assert h_weekly.status_code == 200 and len(h_weekly.json()) == 3
            assert h_monthly.status_code == 200 and len(h_monthly.json()) == 4
            assert any("Physical IoT Valve" in (row.get("source_label") or "") for row in h_daily.json())

            # Water usage aggregation across daily, weekly, monthly + field breakdown
            for period in ("daily", "weekly", "monthly"):
                w_res = client.get(f"/api/analytics/water-usage?period={period}", headers=headers)
                assert w_res.status_code == 200
                w_data = w_res.json()
                assert w_data["has_recorded_water_data"] is True
                assert w_data["total_water_liters"] == 970.0
                assert w_data["recorded_cycles_count"] == 4
                assert len(w_data["buckets"]) >= 1
                by_field = {b["field_id"]: b["total_liters"] for b in w_data["field_breakdown"]}
                assert by_field[f1] == 450.0
                assert by_field[f2] == 520.0
        finally:
            _cleanup_farmer(farmer_id)
