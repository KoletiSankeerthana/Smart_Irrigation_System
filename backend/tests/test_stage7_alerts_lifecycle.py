"""Stage 7 Tests: Intelligent Rule-Based & ML Alert Engine + Lifecycle Management."""
from datetime import datetime, timedelta, timezone
import random
import uuid
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models.alert import Alert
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
            "farmer_name": f"Stage7 {tag} {unique}",
            "email": f"stage7.{tag}.{unique}@example.com",
            "mobile_number": mobile,
            "password": "Password@123",
            "confirm_password": "Password@123",
            "state": "Karnataka",
            "district": "Mysuru",
            "preferred_language": "en",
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
    min_t: float = 40.0,
    max_t: float = 75.0,
):
    res = client.post(
        "/api/fields/",
        headers=headers,
        json={
            "farmer_id": farmer_id,
            "field_name": name,
            "location": "Sector West",
            "state": "Karnataka",
            "district": "Mysuru",
            "area_acres": 2.5,
            "crop_type": crop,
            "growth_stage": "Vegetative",
            "soil_type": "Clay",
            "irrigation_method": "Drip",
            "sensor_id": sensor_id,
            "sensor_type": "Capacitive Moisture Probe",
            "moisture_threshold_min": min_t,
            "moisture_threshold_max": max_t,
        },
    )
    assert res.status_code in (200, 201), res.text
    return res.json()["field_id"]


def _cleanup_farmer(farmer_id: str):
    db = SessionLocal()
    try:
        db.query(Alert).filter(Alert.farmer_id == farmer_id).delete(synchronize_session=False)
        db.query(IrrigationHistory).filter(IrrigationHistory.farmer_id == farmer_id).delete(synchronize_session=False)
        fields = db.query(Field).filter(Field.farmer_id == farmer_id).all()
        fids = [f.field_id for f in fields]
        if fids:
            db.query(SensorReading).filter(SensorReading.field_id.in_(fids)).delete(synchronize_session=False)
            db.query(Sensor).filter(Sensor.field_id.in_(fids)).delete(synchronize_session=False)
            db.query(Field).filter(Field.field_id.in_(fids)).delete(synchronize_session=False)
        db.query(Farmer).filter(Farmer.farmer_id == farmer_id).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_stage7_auth_isolation_and_field_ownership():
    with TestClient(app) as client:
        # 1. Authentication enforced on all alert endpoints
        assert client.get("/api/alerts/active").status_code == 401
        assert client.get("/api/alerts").status_code == 401
        assert client.post("/api/alerts/alt-fake/acknowledge").status_code == 401
        assert client.post("/api/alerts/alt-fake/resolve").status_code == 401
        assert client.post("/api/alerts/alt-fake/dismiss").status_code == 401

        fa_id, ha = _register_farmer(client, "ownerA")
        fb_id, hb = _register_farmer(client, "ownerB")
        sa = f"S7A-{uuid.uuid4().hex[:5]}".upper()
        sb = f"S7B-{uuid.uuid4().hex[:5]}".upper()

        try:
            field_a = _create_field(client, ha, fa_id, "Alpha Field", "Rice", sa, min_t=50.0, max_t=80.0)
            field_b = _create_field(client, hb, fb_id, "Beta Field", "Wheat", sb, min_t=40.0, max_t=70.0)

            # Generate Farmer B alert
            res_b = client.get(f"/api/alerts/active?field_id={field_b}", headers=hb)
            assert res_b.status_code == 200
            assert len(res_b.json()["alerts"]) >= 1
            alert_b_id = res_b.json()["alerts"][0]["id"]

            # Farmer A cannot read or mutate Farmer B's field or alerts -> 403 Forbidden
            assert client.get(f"/api/alerts/active?field_id={field_b}", headers=ha).status_code == 403
            assert client.get(f"/api/alerts?field_id={field_b}", headers=ha).status_code == 403
            assert client.post(f"/api/alerts/{alert_b_id}/acknowledge", headers=ha).status_code == 403
            assert client.post(f"/api/alerts/{alert_b_id}/resolve", headers=ha).status_code == 403
            assert client.post(f"/api/alerts/{alert_b_id}/dismiss", headers=ha).status_code == 403

            # Invalid query filters -> 400
            assert client.get("/api/alerts?status=invalid_state", headers=ha).status_code == 400
            assert client.get("/api/alerts/active?severity=extreme", headers=ha).status_code == 400

            # Farmer A default listing excludes Farmer B's field
            res_a = client.get("/api/alerts", headers=ha)
            assert res_a.status_code == 200
            assert all(a["fieldId"] != field_b for a in res_a.json()["alerts"])
            assert field_a
        finally:
            _cleanup_farmer(fa_id)
            _cleanup_farmer(fb_id)


def test_stage7_rules_drought_overwatering_sensor_failures_and_ml_fallback():
    with TestClient(app) as client:
        farmer_id, headers = _register_farmer(client, "rules")
        s_drought = f"S7D-{uuid.uuid4().hex[:4]}".upper()
        s_over = f"S7O-{uuid.uuid4().hex[:4]}".upper()
        s_miss = f"S7M-{uuid.uuid4().hex[:4]}".upper()
        s_bad = f"S7X-{uuid.uuid4().hex[:4]}".upper()

        try:
            f_drought = _create_field(client, headers, farmer_id, "Drought Field", "Rice", s_drought, min_t=50.0, max_t=80.0)
            f_over = _create_field(client, headers, farmer_id, "Wet Field", "Cotton", s_over, min_t=35.0, max_t=60.0)
            f_miss = _create_field(client, headers, farmer_id, "NoProbe Field", "Maize", s_miss, min_t=35.0, max_t=65.0)
            f_bad = _create_field(client, headers, farmer_id, "Corrupt Field", "Wheat", s_bad, min_t=38.0, max_t=65.0)

            now = datetime.now(timezone.utc)

            # 1. Drought persistence (> 6h span) + stale latest reading (> 6h)
            for hrs_ago, val in [(14, 48.0), (10, 47.5), (7, 47.0)]:
                r = client.post(
                    "/api/sensors/data",
                    headers=headers,
                    json={
                        "sensor_id": s_drought,
                        "field_id": f_drought,
                        "soil_moisture": val,
                        "reading_timestamp": (now - timedelta(hours=hrs_ago)).isoformat(),
                        "is_simulated": False,
                    },
                )
                assert r.status_code == 201

            drought_res = client.get(f"/api/alerts/active?field_id={f_drought}", headers=headers)
            assert drought_res.status_code == 200
            d_alerts = {a["alertType"]: a for a in drought_res.json()["alerts"]}
            assert "low_moisture" in d_alerts
            assert d_alerts["low_moisture"]["severity"] == "critical"  # Escalated due to >= 6h / 3 readings persistence
            assert "stale_sensor" in d_alerts
            if "ml_irrigation_risk" in d_alerts:
                assert d_alerts["ml_irrigation_risk"]["source"] == "ml"
                assert d_alerts["ml_irrigation_risk"]["mlConfidencePct"] is not None

            # 2. Overwatering WITHOUT recorded irrigation -> must NOT claim irrigation happened
            r_over = client.post(
                "/api/sensors/data",
                headers=headers,
                json={
                    "sensor_id": s_over,
                    "field_id": f_over,
                    "soil_moisture": 84.0,
                    "reading_timestamp": now.isoformat(),
                    "is_simulated": False,
                },
            )
            assert r_over.status_code == 201
            over_res = client.get(f"/api/alerts/active?field_id={f_over}", headers=headers)
            over_alert = next(a for a in over_res.json()["alerts"] if a["alertType"] == "overwatering_risk")
            assert "no recent irrigation cycle is recorded" in over_alert["message"].lower()

            # Add recorded irrigation evidence -> severity/message cites recorded cycle
            trig = client.post(
                "/api/irrigation/valve/trigger",
                headers=headers,
                json={"field_id": f_over, "action": "start", "duration_minutes": 20},
            )
            assert trig.status_code == 200
            over_after = client.get(f"/api/alerts/active?field_id={f_over}", headers=headers)
            over_alert2 = next(a for a in over_after.json()["alerts"] if a["alertType"] == "overwatering_risk")
            assert over_alert2["severity"] == "critical"
            assert "recorded irrigation cycle" in over_alert2["message"].lower()

            # 3. Missing sensor -> missing_sensor ONLY, NOT low_moisture drought and NOT ML
            miss_res = client.get(f"/api/alerts/active?field_id={f_miss}", headers=headers)
            miss_types = {a["alertType"] for a in miss_res.json()["alerts"]}
            assert "missing_sensor" in miss_types
            assert "low_moisture" not in miss_types
            assert "ml_irrigation_risk" not in miss_types

            # 4. Invalid sensor measurement: rejected at API (422) AND detected if corrupted in DB
            bad_post = client.post(
                "/api/sensors/data",
                headers=headers,
                json={
                    "sensor_id": s_bad,
                    "field_id": f_bad,
                    "soil_moisture": 145.0,
                    "reading_timestamp": now.isoformat(),
                },
            )
            assert bad_post.status_code == 422

            db = SessionLocal()
            try:
                db.add(SensorReading(
                    reading_id=f"rdg-bad-{uuid.uuid4().hex[:6]}",
                    sensor_id=s_bad,
                    field_id=f_bad,
                    soil_moisture=-12.0,
                    reading_timestamp=now,
                    is_simulated=False,
                ))
                db.commit()
            finally:
                db.close()

            bad_res = client.get(f"/api/alerts/active?field_id={f_bad}", headers=headers)
            bad_types = {a["alertType"] for a in bad_res.json()["alerts"]}
            assert "invalid_sensor" in bad_types
            assert "low_moisture" not in bad_types
            assert "ml_irrigation_risk" not in bad_types

            # 5. ML model unavailable fallback -> rule-based alerts retained cleanly
            with patch("app.ml.predict.predict_for_field", side_effect=RuntimeError("Model artifact missing")):
                fb_res = client.get(f"/api/alerts/active?field_id={f_drought}", headers=headers)
                assert fb_res.status_code == 200
                fb_json = fb_res.json()
                assert fb_json["ml_available"] is False
                assert any(a["alertType"] == "low_moisture" for a in fb_json["alerts"])
        finally:
            _cleanup_farmer(farmer_id)


def test_stage7_lifecycle_dedup_acknowledge_autoresolve_and_dismiss():
    with TestClient(app) as client:
        farmer_id, headers = _register_farmer(client, "life")
        sensor_id = f"S7L-{uuid.uuid4().hex[:5]}".upper()

        try:
            field_id = _create_field(client, headers, farmer_id, "Lifecycle Plot", "Tomato", sensor_id, min_t=45.0, max_t=75.0)
            now = datetime.now(timezone.utc)

            # Insert low moisture -> active alert
            r1 = client.post(
                "/api/sensors/data",
                headers=headers,
                json={
                    "sensor_id": sensor_id,
                    "field_id": field_id,
                    "soil_moisture": 36.0,
                    "reading_timestamp": (now - timedelta(minutes=20)).isoformat(),
                    "is_simulated": False,
                },
            )
            assert r1.status_code == 201

            # Poll twice -> duplicate prevention keeps single active low_moisture alert
            client.get(f"/api/alerts/active?field_id={field_id}", headers=headers)
            poll2 = client.get(f"/api/alerts?field_id={field_id}&status=active", headers=headers)
            low_alerts = [a for a in poll2.json()["alerts"] if a["alertType"] == "low_moisture"]
            assert len(low_alerts) == 1
            alert_id = low_alerts[0]["id"]

            # Acknowledge -> status becomes acknowledged with timestamp preserved
            ack = client.post(f"/api/alerts/{alert_id}/acknowledge", headers=headers)
            assert ack.status_code == 200
            assert ack.json()["status"] == "acknowledged"
            assert ack.json()["acknowledged_at"] is not None

            # Re-evaluate while condition persists -> stays acknowledged (not duplicated)
            poll_ack = client.get(f"/api/alerts?field_id={field_id}&status=acknowledged", headers=headers)
            assert any(a["alertType"] == "low_moisture" and a["status"] == "acknowledged" for a in poll_ack.json()["alerts"])

            # Moisture recovers to 60% -> automatic resolution preserves alert in history
            r2 = client.post(
                "/api/sensors/data",
                headers=headers,
                json={
                    "sensor_id": sensor_id,
                    "field_id": field_id,
                    "soil_moisture": 60.0,
                    "reading_timestamp": (now - timedelta(minutes=10)).isoformat(),
                    "is_simulated": False,
                },
            )
            assert r2.status_code == 201

            resolved_res = client.get(f"/api/alerts?field_id={field_id}&status=resolved", headers=headers)
            assert resolved_res.status_code == 200
            resolved_low = [a for a in resolved_res.json()["alerts"] if a["alertType"] == "low_moisture"]
            assert len(resolved_low) == 1
            assert resolved_low[0]["resolvedAt"] is not None

            # Drop moisture again -> creates new episode alert, then dismiss it
            r3 = client.post(
                "/api/sensors/data",
                headers=headers,
                json={
                    "sensor_id": sensor_id,
                    "field_id": field_id,
                    "soil_moisture": 34.0,
                    "reading_timestamp": (now - timedelta(minutes=2)).isoformat(),
                    "is_simulated": False,
                },
            )
            assert r3.status_code == 201

            active_new = client.get(f"/api/alerts?field_id={field_id}&status=active", headers=headers)
            new_low = [a for a in active_new.json()["alerts"] if a["alertType"] == "low_moisture"]
            assert len(new_low) == 1
            new_id = new_low[0]["id"]

            dis = client.post(f"/api/alerts/{new_id}/dismiss", headers=headers)
            assert dis.status_code == 200
            assert dis.json()["status"] == "dismissed"

            # Polling again while still at 34% does NOT recreate active duplicate; historical resolved + dismissed both preserved
            all_hist = client.get(f"/api/alerts?field_id={field_id}&status=all", headers=headers).json()["alerts"]
            low_hist = [a for a in all_hist if a["alertType"] == "low_moisture"]
            statuses = {a["status"] for a in low_hist}
            assert "resolved" in statuses
            assert "dismissed" in statuses
            assert "active" not in statuses
        finally:
            _cleanup_farmer(farmer_id)
