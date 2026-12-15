"""Tests for authenticated farmer profile email updates, duplicate checks, data preservation, and login."""
from datetime import datetime, timezone
import random
import uuid

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models.alert import Alert
from app.models.farmer import Farmer
from app.models.irrigation import IrrigationHistory
from app.models.notification import PushSubscription
from app.models.sensor import SensorReading


def _register_test_farmer(client: TestClient, tag: str):
    unique = uuid.uuid4().hex[:8]
    mobile = f"9{''.join(str(random.randint(0, 9)) for _ in range(9))}"
    email = f"profile.{tag}.{unique}@example.com"
    password = "TestPassword@123"
    res = client.post(
        "/api/auth/register",
        json={
            "farmer_name": f"Profile Tester {unique}",
            "email": email,
            "mobile_number": mobile,
            "password": password,
            "confirm_password": password,
            "state": "Karnataka",
            "district": "Dharwad",
            "preferred_language": "en",
        },
    )
    assert res.status_code in (200, 201), res.text
    payload = res.json()
    return (
        payload["farmer"]["farmer_id"],
        email,
        mobile,
        password,
        {"Authorization": f"Bearer {payload['access_token']}"},
    )


def test_profile_email_update_duplicate_preservation_and_login():
    with TestClient(app) as client:
        f1_id, f1_old_email, f1_mobile, f1_pass, h1 = _register_test_farmer(client, "owner")
        f2_id, f2_email, _, _, _ = _register_test_farmer(client, "other")

        # Create field, sensor reading, irrigation history, alert, and push subscription for farmer 1
        sensor_id = f"SENS-PROF-{uuid.uuid4().hex[:6].upper()}"
        r_field = client.post(
            "/api/fields/",
            headers=h1,
            json={
                "farmer_id": f1_id,
                "field_name": "Profile Check Field",
                "location": "North Sector",
                "state": "Karnataka",
                "district": "Dharwad",
                "crop_type": "Rice",
                "growth_stage": "Vegetative",
                "area_acres": 2.0,
                "soil_type": "Clay",
                "irrigation_type": "Drip",
                "sensor_id": sensor_id,
                "moisture_threshold_min": 40.0,
                "moisture_threshold_max": 75.0,
            },
        )
        assert r_field.status_code in (200, 201), r_field.text
        field_id = r_field.json()["field_id"]

        db = SessionLocal()
        try:
            db.add(
                SensorReading(
                    reading_id=f"rd-{uuid.uuid4().hex[:10]}",
                    field_id=field_id,
                    sensor_id=sensor_id,
                    soil_moisture=55.0,
                    air_temperature=28.0,
                    is_simulated=False,
                    reading_timestamp=datetime.now(timezone.utc),
                )
            )
            db.add(
                IrrigationHistory(
                    id=f"act-{uuid.uuid4().hex[:8]}",
                    field_id=field_id,
                    farmer_id=f1_id,
                    crop_name="Rice",
                    duration_minutes=20,
                    water_volume_liters=800.0,
                    mode="physical_iot",
                    status="Completed",
                    started_at=datetime.now(timezone.utc),
                )
            )
            db.add(
                Alert(
                    id=f"alt-{uuid.uuid4().hex[:10]}",
                    dedup_key=f"{field_id}:low_moisture",
                    field_id=field_id,
                    farmer_id=f1_id,
                    alert_type="low_moisture",
                    category="low_moisture",
                    severity="medium",
                    title="Profile Preservation Check Alert",
                    message="Moisture warning",
                    status="active",
                )
            )
            db.add(
                PushSubscription(
                    id=str(uuid.uuid4()),
                    farmer_id=f1_id,
                    endpoint=f"https://push.example.invalid/{uuid.uuid4().hex}",
                    p256dh="BOr_test_key_placeholder",
                    auth="auth_test_placeholder",
                )
            )
            db.commit()
        finally:
            db.close()

        # Unauthenticated request must fail with 401
        r_unauth = client.put("/api/auth/profile", json={"email": f"unauth.{uuid.uuid4().hex[:6]}@example.com"})
        assert r_unauth.status_code == 401

        # Duplicate email belonging to farmer 2 must fail with 409 (case-insensitive)
        r_dup = client.put("/api/auth/profile", headers=h1, json={"email": f2_email.upper()})
        assert r_dup.status_code == 409

        # Valid update ignores any client-supplied farmer_id and updates only authenticated farmer 1
        new_email = f"Profile.Updated.{uuid.uuid4().hex[:6]}@example.com"
        r_upd = client.put(
            "/api/auth/profile",
            headers=h1,
            json={"farmer_id": f2_id, "email": f"  {new_email}  "},
        )
        assert r_upd.status_code == 200, r_upd.text
        updated = r_upd.json()
        assert updated["farmer_id"] == f1_id
        assert updated["email"] == new_email.lower()

        # Other farmer's email must be completely unchanged
        db_check = SessionLocal()
        try:
            f1_db = db_check.query(Farmer).filter(Farmer.farmer_id == f1_id).first()
            f2_db = db_check.query(Farmer).filter(Farmer.farmer_id == f2_id).first()
            assert f1_db is not None and f1_db.email == new_email.lower()
            assert f2_db is not None and f2_db.email == f2_email
            assert db_check.query(SensorReading).filter(SensorReading.field_id == field_id).count() == 1
            assert db_check.query(IrrigationHistory).filter(IrrigationHistory.field_id == field_id).count() == 1
            assert db_check.query(Alert).filter(Alert.farmer_id == f1_id).count() == 1
            assert db_check.query(PushSubscription).filter(PushSubscription.farmer_id == f1_id).count() == 1
        finally:
            db_check.close()

        # Existing token remains valid via authenticated /api/auth/me and reflects updated email
        r_me = client.get("/api/auth/me", headers=h1)
        assert r_me.status_code == 200
        assert r_me.json()["email"] == new_email.lower()

        # Notification email preferences read the updated database email
        r_pref = client.get("/api/notifications/email/preferences", headers=h1)
        assert r_pref.status_code == 200
        assert r_pref.json()["email_address"] == new_email.lower()

        # Login succeeds with new email + existing password AND mobile + existing password; fails with old email
        r_login_new = client.post("/api/auth/login", json={"identifier": new_email.lower(), "password": f1_pass})
        assert r_login_new.status_code == 200, r_login_new.text
        assert r_login_new.json()["farmer"]["farmer_id"] == f1_id

        r_login_mob = client.post("/api/auth/login", json={"identifier": f1_mobile, "password": f1_pass})
        assert r_login_mob.status_code == 200, r_login_mob.text
        assert r_login_mob.json()["farmer"]["farmer_id"] == f1_id

        r_login_old = client.post("/api/auth/login", json={"identifier": f1_old_email, "password": f1_pass})
        assert r_login_old.status_code == 401
