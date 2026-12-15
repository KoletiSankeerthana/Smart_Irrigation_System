"""Stage 10 Tests: Resend Email Notification System (HTTPS API Config, Auth/Isolation, Alert Engine, Retries, Localization, Preferences & Coexistence)."""
from datetime import datetime, timedelta, timezone
import random
import uuid
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models.alert import Alert
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import IrrigationHistory
from app.models.notification import NotificationDelivery, PushSubscription
from app.models.sensor import Sensor, SensorReading
from app.services.email_service import (
    build_alert_email_content,
    dispatch_email_for_alerts,
    dispatch_irrigation_update_email,
    validate_resend_config,
    wait_for_pending_emails,
)


def _register_farmer(client: TestClient, tag: str, lang: str = "en"):
    unique = uuid.uuid4().hex[:6]
    mobile = f"9{''.join(str(random.randint(0, 9)) for _ in range(9))}"
    email = f"resend.{tag}.{unique}@example.com"
    res = client.post(
        "/api/auth/register",
        json={
            "farmer_name": f"ResendFarmer {tag} {unique}",
            "email": email,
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
    return d["farmer"]["farmer_id"], email, {"Authorization": f"Bearer {d['access_token']}"}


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
            "location": "Sector Resend Test",
            "state": "Karnataka",
            "district": "Dharwad",
            "area_acres": 2.0,
            "crop_type": crop,
            "growth_stage": "Vegetative",
            "soil_type": "Loam",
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
    wait_for_pending_emails(timeout=5.0)
    db = SessionLocal()
    try:
        db.query(NotificationDelivery).filter(NotificationDelivery.farmer_id == farmer_id).delete(synchronize_session=False)
        db.query(PushSubscription).filter(PushSubscription.farmer_id == farmer_id).delete(synchronize_session=False)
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


class _FakeResendResponse:
    def __init__(self, status_code: int, json_body: dict):
        self.status_code = status_code
        self._json_body = json_body
        self.text = str(json_body)

    def json(self):
        return self._json_body


class _FakeResendTransport:
    def __init__(self, outcomes):
        self._outcomes = list(outcomes)
        self.calls = []

    def __call__(self, payload, headers, timeout):
        self.calls.append({"payload": payload, "headers": headers, "timeout": timeout})
        item = self._outcomes.pop(0) if len(self._outcomes) > 1 else self._outcomes[0]
        if isinstance(item, Exception):
            raise item
        return item


def _resend_ok(msg_id: str = "re_msg_test_001"):
    return _FakeResendResponse(200, {"id": msg_id})


def _resend_err(status_code: int, message: str):
    return _FakeResendResponse(status_code, {"statusCode": status_code, "message": message})


def test_1_resend_config_validation():
    with (
        patch.object(settings, "RESEND_API_KEY", ""),
        patch.object(settings, "RESEND_FROM_EMAIL", "alerts@krishijal.example"),
    ):
        ok, msg = validate_resend_config()
        assert ok is False
        assert "RESEND_API_KEY" in (msg or "")

    with (
        patch.object(settings, "RESEND_API_KEY", "your_resend_api_key_here"),
        patch.object(settings, "RESEND_FROM_EMAIL", "alerts@krishijal.example"),
    ):
        ok, _ = validate_resend_config()
        assert ok is False

    with (
        patch.object(settings, "RESEND_API_KEY", "re_dummy_token_123456"),
        patch.object(settings, "RESEND_FROM_EMAIL", "alerts@yourdomain.com"),
    ):
        ok, msg = validate_resend_config()
        assert ok is False
        assert "placeholder domain" in (msg or "")

    with (
        patch.object(settings, "RESEND_API_KEY", "re_dummy_token_123456"),
        patch.object(settings, "RESEND_FROM_EMAIL", "not-an-email"),
    ):
        ok, _ = validate_resend_config()
        assert ok is False

    with (
        patch.object(settings, "RESEND_API_KEY", "re_dummy_token_123456"),
        patch.object(settings, "RESEND_FROM_EMAIL", "alerts@krishijal.in"),
    ):
        ok, msg = validate_resend_config()
        assert ok is True
        assert msg is None


def test_2_missing_api_key_and_graceful_sensor_ingestion():
    client = TestClient(app)
    fid, _, headers = _register_farmer(client, "nocfg", lang="en")
    try:
        sensor_id = f"SEN-RE-NC-{uuid.uuid4().hex[:5].upper()}"
        field_id = _create_field(client, headers, fid, "NoCfg Plot", "Rice", sensor_id, min_t=45.0, max_t=80.0)

        with (
            patch.object(settings, "RESEND_API_KEY", ""),
            patch.object(settings, "RESEND_FROM_EMAIL", ""),
        ):
            pref = client.get("/api/notifications/email/preferences", headers=headers)
            assert pref.status_code == 200
            pdata = pref.json()
            assert pdata["resend_configured"] is False
            assert "RESEND_API_KEY" in (pdata["configuration_issue"] or "")

            test_res = client.post("/api/notifications/email/test", headers=headers, json={})
            assert test_res.status_code == 503

            # Sensor ingestion must NEVER fail when Resend is unconfigured
            ingest = client.post(
                "/api/sensors/data",
                headers=headers,
                json={
                    "sensor_id": sensor_id,
                    "field_id": field_id,
                    "soil_moisture": 12.0,
                    "soil_temperature": 31.0,
                    "air_temperature": 35.0,
                    "humidity": 42.0,
                    "soil_ph": 6.6,
                    "is_simulated": False,
                    "reading_timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )
            assert ingest.status_code == 201, ingest.text
            wait_for_pending_emails(timeout=5.0)
    finally:
        _cleanup_farmer(fid)


def test_3_auth_isolation_preferences_and_never_trust_client_email():
    client = TestClient(app)
    fid_a, email_a, headers_a = _register_farmer(client, "isoA", lang="en")
    fid_b, _, headers_b = _register_farmer(client, "isoB", lang="hi")
    try:
        assert client.get("/api/notifications/email/preferences").status_code == 401
        assert client.put("/api/notifications/email/preferences", json={"email_notifications_enabled": False}).status_code == 401
        assert client.get("/api/notifications/email/deliveries").status_code == 401
        assert client.post("/api/notifications/email/test", json={}).status_code == 401

        fake_resend = _FakeResendTransport([_resend_ok("re_iso_a_001")])
        with (
            patch.object(settings, "RESEND_API_KEY", "re_dummy_secret_key_999"),
            patch.object(settings, "RESEND_FROM_EMAIL", "alerts@krishijal.in"),
            patch("app.services.email_service.post_resend_email", side_effect=fake_resend),
        ):
            res_test = client.post(
                "/api/notifications/email/test",
                headers=headers_a,
                json={"email": "attacker@evil.example", "farmer_id": fid_b},
            )
            assert res_test.status_code == 200, res_test.text
            assert res_test.json()["sent"] == 1
            assert len(fake_resend.calls) == 1
            sent_to = fake_resend.calls[0]["payload"]["to"]
            assert sent_to == [email_a]
            assert "attacker@evil.example" not in str(sent_to)
            assert fake_resend.calls[0]["headers"]["Authorization"] == "Bearer re_dummy_secret_key_999"

        dlv_a = client.get("/api/notifications/email/deliveries", headers=headers_a).json()
        assert dlv_a["total"] == 1
        assert dlv_a["deliveries"][0]["provider_message_id"] == "re_iso_a_001"
        assert "re_dummy_secret_key_999" not in str(dlv_a)

        dlv_b = client.get("/api/notifications/email/deliveries", headers=headers_b).json()
        assert dlv_b["total"] == 0

        put_off = client.put(
            "/api/notifications/email/preferences",
            headers=headers_a,
            json={"email_notifications_enabled": False},
        )
        assert put_off.status_code == 200
        assert put_off.json()["email_notifications_enabled"] is False

        with (
            patch.object(settings, "RESEND_API_KEY", "re_dummy_secret_key_999"),
            patch.object(settings, "RESEND_FROM_EMAIL", "alerts@krishijal.in"),
        ):
            disabled_test = client.post("/api/notifications/email/test", headers=headers_a, json={})
            assert disabled_test.status_code == 400
    finally:
        _cleanup_farmer(fid_a)
        _cleanup_farmer(fid_b)


def test_4_alert_engine_integration_dedup_and_no_email_on_get():
    client = TestClient(app)
    fid, email, headers = _register_farmer(client, "alert", lang="en")
    try:
        sensor_id = f"SEN-RE-AL-{uuid.uuid4().hex[:5].upper()}"
        field_id = _create_field(client, headers, fid, "Alert Plot", "Maize", sensor_id, min_t=40.0, max_t=75.0)
        fake_resend = _FakeResendTransport([_resend_ok("re_drought_1"), _resend_ok("re_ow_1"), _resend_ok("re_ml_1")])

        with (
            patch.object(settings, "RESEND_API_KEY", "re_dummy_alert_key_123"),
            patch.object(settings, "RESEND_FROM_EMAIL", "alerts@krishijal.in"),
            patch.object(settings, "RESEND_ALLOW_SIMULATED_ALERTS", False),
            patch("app.services.email_service.post_resend_email", side_effect=fake_resend),
            patch("app.services.webpush_service.dispatch_webpush_for_alerts", return_value=None),
        ):
            # 1) Simulated reading skipped by default
            t_sim = (datetime.now(timezone.utc) - timedelta(minutes=20)).isoformat()
            r_sim = client.post(
                "/api/sensors/data",
                headers=headers,
                json={
                    "sensor_id": sensor_id,
                    "field_id": field_id,
                    "soil_moisture": 10.0,
                    "soil_temperature": 33.0,
                    "air_temperature": 37.0,
                    "humidity": 38.0,
                    "soil_ph": 6.4,
                    "is_simulated": True,
                    "reading_timestamp": t_sim,
                },
            )
            assert r_sim.status_code == 201
            wait_for_pending_emails(timeout=5.0)
            assert len(fake_resend.calls) == 0

            # Clear simulated alert
            t_sim_ok = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat()
            client.post(
                "/api/sensors/data",
                headers=headers,
                json={
                    "sensor_id": sensor_id,
                    "field_id": field_id,
                    "soil_moisture": 58.0,
                    "soil_temperature": 28.0,
                    "air_temperature": 30.0,
                    "humidity": 55.0,
                    "soil_ph": 6.5,
                    "is_simulated": True,
                    "reading_timestamp": t_sim_ok,
                },
            )
            wait_for_pending_emails(timeout=5.0)

            # 2) Physical critical drought telemetry triggers 1 email
            t1 = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
            r1 = client.post(
                "/api/sensors/data",
                headers=headers,
                json={
                    "sensor_id": sensor_id,
                    "field_id": field_id,
                    "soil_moisture": 14.5,
                    "soil_temperature": 34.0,
                    "air_temperature": 38.0,
                    "humidity": 35.0,
                    "soil_ph": 6.5,
                    "is_simulated": False,
                    "reading_timestamp": t1,
                },
            )
            assert r1.status_code == 201
            wait_for_pending_emails(timeout=5.0)
            assert len(fake_resend.calls) == 1
            msg_payload = fake_resend.calls[0]["payload"]
            assert msg_payload["to"] == [email]
            assert "Alert Plot" in msg_payload["text"]
            assert "14.5%" in msg_payload["text"]

            # 3) Repeated identical low reading + GET /api/alerts/active do NOT duplicate emails
            t2 = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
            r2 = client.post(
                "/api/sensors/data",
                headers=headers,
                json={
                    "sensor_id": sensor_id,
                    "field_id": field_id,
                    "soil_moisture": 15.0,
                    "soil_temperature": 34.0,
                    "air_temperature": 38.0,
                    "humidity": 35.0,
                    "soil_ph": 6.5,
                    "is_simulated": False,
                    "reading_timestamp": t2,
                },
            )
            assert r2.status_code == 201
            for _ in range(3):
                assert client.get("/api/alerts/active", headers=headers).status_code == 200
            wait_for_pending_emails(timeout=5.0)
            assert len(fake_resend.calls) == 1

            # 4) Overwatering & valid ML alerts dispatch; incomplete ML alert skipped
            db = SessionLocal()
            try:
                farmer = db.query(Farmer).filter(Farmer.farmer_id == fid).first()
                now_dt = datetime.now(timezone.utc)
                overwater = Alert(
                    id=f"alt-ow-{uuid.uuid4().hex[:6]}",
                    dedup_key=f"{field_id}:overwatering_risk",
                    farmer_id=fid,
                    field_id=field_id,
                    field_name="Alert Plot",
                    sensor_id=sensor_id,
                    alert_type="overwatering_risk",
                    category="overwatering_warning",
                    severity="high",
                    source="rule",
                    title="Overwatering Detected",
                    message="Moisture at 89% above 75% threshold.",
                    recommended_action="Halt drip irrigation.",
                    current_moisture=89.0,
                    threshold_max=75.0,
                    status="active",
                    detected_at=now_dt,
                    last_detected_at=now_dt,
                    last_trigger_signature="ow",
                    created_at=now_dt,
                    updated_at=now_dt,
                )
                ml_alert = Alert(
                    id=f"alt-ml-{uuid.uuid4().hex[:6]}",
                    dedup_key=f"{field_id}:ml_irrigation_risk",
                    farmer_id=fid,
                    field_id=field_id,
                    field_name="Alert Plot",
                    sensor_id=sensor_id,
                    alert_type="ml_irrigation_risk",
                    category="irrigation_recommendation",
                    severity="high",
                    source="ml",
                    title="ML Irrigation Urgent",
                    message="RandomForest predicts immediate irrigation need.",
                    recommended_action="Irrigate 22 mm today.",
                    ml_model_name="RandomForest",
                    ml_confidence_pct=91.4,
                    ml_probability=0.914,
                    status="active",
                    detected_at=now_dt,
                    last_detected_at=now_dt,
                    last_trigger_signature="ml",
                    created_at=now_dt,
                    updated_at=now_dt,
                )
                ml_invalid = Alert(
                    id=f"alt-mlbad-{uuid.uuid4().hex[:6]}",
                    dedup_key=f"{field_id}:ml_invalid",
                    farmer_id=fid,
                    field_id=field_id,
                    field_name="Alert Plot",
                    alert_type="ml_irrigation_risk",
                    category="irrigation_recommendation",
                    severity="high",
                    source="ml",
                    title="Incomplete ML",
                    message="Missing model metrics.",
                    status="active",
                    detected_at=now_dt,
                    last_detected_at=now_dt,
                    last_trigger_signature="mlbad",
                    created_at=now_dt,
                    updated_at=now_dt,
                )
                db.add_all([overwater, ml_alert, ml_invalid])
                db.commit()

                s1 = dispatch_email_for_alerts(db, farmer, [overwater, ml_alert, ml_invalid])
                assert s1.sent == 2
                assert s1.skipped_ineligible == 1

                s2 = dispatch_email_for_alerts(db, farmer, [overwater, ml_alert])
                assert s2.sent == 0
                assert s2.skipped_duplicate == 2
            finally:
                db.close()
    finally:
        _cleanup_farmer(fid)


def test_5_controlled_retries_single_delivery_row_and_permanent_403_no_secret_leak():
    client = TestClient(app)
    fid, _, headers = _register_farmer(client, "retry", lang="en")
    try:
        sensor_id = f"SEN-RE-RT-{uuid.uuid4().hex[:5].upper()}"
        field_id = _create_field(client, headers, fid, "Retry Plot", "Wheat", sensor_id)

        db = SessionLocal()
        try:
            farmer = db.query(Farmer).filter(Farmer.farmer_id == fid).first()
            now_dt = datetime.now(timezone.utc)
            a_transient = Alert(
                id=f"alt-tr-{uuid.uuid4().hex[:6]}",
                dedup_key=f"{field_id}:offline_sensor",
                farmer_id=fid,
                field_id=field_id,
                field_name="Retry Plot",
                sensor_id=sensor_id,
                alert_type="offline_sensor",
                category="sensor_disconnected",
                severity="critical",
                source="rule",
                title="Sensor Offline",
                message="No readings in 18 hours.",
                recommended_action="Inspect sensor battery.",
                status="active",
                detected_at=now_dt,
                last_detected_at=now_dt,
                last_trigger_signature="off",
                created_at=now_dt,
                updated_at=now_dt,
            )
            a_perm = Alert(
                id=f"alt-pm-{uuid.uuid4().hex[:6]}",
                dedup_key=f"{field_id}:invalid_sensor",
                farmer_id=fid,
                field_id=field_id,
                field_name="Retry Plot",
                sensor_id=sensor_id,
                alert_type="invalid_sensor",
                category="sensor_disconnected",
                severity="critical",
                source="rule",
                title="Invalid Sensor Telemetry",
                message="Corrupted payload received.",
                recommended_action="Check probe wiring.",
                status="active",
                detected_at=now_dt,
                last_detected_at=now_dt,
                last_trigger_signature="inv",
                created_at=now_dt,
                updated_at=now_dt,
            )
            db.add_all([a_transient, a_perm])
            db.commit()

            secret_key = "re_SECRET_KEY_MUST_NOT_LEAK_12345"
            transient_transport = _FakeResendTransport([
                _resend_err(429, "Rate limit exceeded"),
                _resend_ok("re_retry_success_1"),
            ])
            with (
                patch.object(settings, "RESEND_API_KEY", secret_key),
                patch.object(settings, "RESEND_FROM_EMAIL", "alerts@krishijal.in"),
                patch("app.services.email_service.post_resend_email", side_effect=transient_transport),
                patch("app.services.email_service.time.sleep", return_value=None),
            ):
                res_tr = dispatch_email_for_alerts(db, farmer, [a_transient])
                assert res_tr.sent == 1

            rows_tr = (
                db.query(NotificationDelivery)
                .filter(NotificationDelivery.alert_id == a_transient.id, NotificationDelivery.channel == "email")
                .all()
            )
            assert len(rows_tr) == 1
            assert rows_tr[0].status == "sent"
            assert rows_tr[0].attempt_count == 2
            assert rows_tr[0].provider_message_sid == "re_retry_success_1"

            perm_transport = _FakeResendTransport([
                _resend_err(403, f"Sender domain unverified with key {secret_key}"),
            ])
            with (
                patch.object(settings, "RESEND_API_KEY", secret_key),
                patch.object(settings, "RESEND_FROM_EMAIL", "alerts@krishijal.in"),
                patch("app.services.email_service.post_resend_email", side_effect=perm_transport),
            ):
                res_pm1 = dispatch_email_for_alerts(db, farmer, [a_perm])
                assert res_pm1.failed == 1
                assert len(perm_transport.calls) == 1

                perm_transport2 = _FakeResendTransport([_resend_ok("re_recovered_perm")])
                with patch("app.services.email_service.post_resend_email", side_effect=perm_transport2):
                    res_pm2 = dispatch_email_for_alerts(db, farmer, [a_perm])
                    assert res_pm2.sent == 1

            rows_pm = (
                db.query(NotificationDelivery)
                .filter(NotificationDelivery.alert_id == a_perm.id, NotificationDelivery.channel == "email")
                .all()
            )
            assert len(rows_pm) == 1
            assert rows_pm[0].attempt_count == 2
            assert rows_pm[0].status == "sent"
            assert secret_key not in (rows_pm[0].error_message or "")
        finally:
            db.close()
    finally:
        _cleanup_farmer(fid)


def test_6_multilingual_templates_irrigation_updates_and_webpush_coexistence():
    client = TestClient(app)
    fid, _, headers = _register_farmer(client, "i18n", lang="hi")
    try:
        sensor_id = f"SEN-RE-ML-{uuid.uuid4().hex[:5].upper()}"
        field_id = _create_field(client, headers, fid, "Kaveri <Plot>", "Rice", sensor_id)

        db = SessionLocal()
        try:
            farmer = db.query(Farmer).filter(Farmer.farmer_id == fid).first()
            now_dt = datetime(2026, 12, 11, 14, 30, tzinfo=timezone.utc)
            alert = Alert(
                id=f"alt-lang-{uuid.uuid4().hex[:6]}",
                dedup_key=f"{field_id}:low_moisture",
                farmer_id=fid,
                field_id=field_id,
                field_name="Kaveri <Plot>",
                sensor_id=sensor_id,
                alert_type="low_moisture",
                category="low_moisture",
                severity="critical",
                source="rule",
                title="Critical Moisture",
                message="Drop detected",
                recommended_action="Irrigate 25 mm immediately.",
                current_moisture=None,
                status="active",
                detected_at=now_dt,
                last_detected_at=now_dt,
                last_trigger_signature="lm",
                created_at=now_dt,
                updated_at=now_dt,
            )

            en = build_alert_email_content(alert, farmer, is_simulated=False, language="en")
            hi = build_alert_email_content(alert, farmer, is_simulated=True, language="hi")
            kn = build_alert_email_content(alert, farmer, is_simulated=False, language="kn")

            assert "[KrishiJal]" in en["subject"]
            assert "Unavailable" in en["plain_text"]
            assert "2026-12-11 14:30 UTC" in en["plain_text"]
            assert "&lt;Plot&gt;" in en["html"]
            assert "http://localhost:3000/alerts" in en["html"]

            assert "[SIMULATED]" in hi["subject"]
            assert "गंभीर कम मृदा नमी / सूखा चेतावनी" in hi["subject"]
            assert "उपलब्ध नहीं" in hi["plain_text"]

            assert "ಗಂಭೀರ ಕಡಿಮೆ ಮಣ್ಣಿನ ತೇವಾಂಶ / ಬರ ಎಚ್ಚರಿಕೆ" in kn["subject"]
            assert "ಲಭ್ಯವಿಲ್ಲ" in kn["plain_text"]

            rec_sim = IrrigationHistory(
                field_id=field_id,
                farmer_id=fid,
                field_name="Kaveri <Plot>",
                crop_name="Rice",
                duration_minutes=15,
                water_volume_liters=120.0,
                status="Stopped",
                mode="simulation",
                started_at=now_dt,
                created_at=now_dt,
            )
            rec_real = IrrigationHistory(
                field_id=field_id,
                farmer_id=fid,
                field_name="Kaveri <Plot>",
                crop_name="Rice",
                duration_minutes=25,
                water_volume_liters=310.0,
                status="Running",
                mode="physical_iot",
                started_at=now_dt,
                created_at=now_dt,
            )
            fld = db.query(Field).filter(Field.field_id == field_id).first()
            db.add_all([rec_sim, rec_real])
            db.commit()
            db.refresh(rec_sim)
            db.refresh(rec_real)

            fake_resend = _FakeResendTransport([_resend_ok("re_irr_1")])
            with (
                patch.object(settings, "RESEND_API_KEY", "re_dummy_irr_key_123"),
                patch.object(settings, "RESEND_FROM_EMAIL", "alerts@krishijal.in"),
                patch.object(settings, "RESEND_ALLOW_SIMULATED_ALERTS", False),
                patch("app.services.email_service.post_resend_email", side_effect=fake_resend),
            ):
                s_sim = dispatch_irrigation_update_email(db, farmer, rec_sim, fld)
                assert s_sim.skipped_simulated == 1
                assert len(fake_resend.calls) == 0

                s_real = dispatch_irrigation_update_email(db, farmer, rec_real, fld)
                assert s_real.sent == 1
                assert len(fake_resend.calls) == 1
                assert "310" in fake_resend.calls[0]["payload"]["text"]

            with (
                patch.object(settings, "RESEND_API_KEY", "re_dummy_coexist_key_123"),
                patch.object(settings, "RESEND_FROM_EMAIL", "alerts@krishijal.in"),
                patch("app.services.email_service.post_resend_email", side_effect=_FakeResendTransport([_resend_ok("re_coex")])),
                patch("app.services.webpush_service.dispatch_webpush_for_alerts") as mock_push,
            ):
                client.post(
                    "/api/sensors/data",
                    headers=headers,
                    json={
                        "sensor_id": sensor_id,
                        "field_id": field_id,
                        "soil_moisture": 11.0,
                        "soil_temperature": 31.0,
                        "air_temperature": 36.0,
                        "humidity": 38.0,
                        "soil_ph": 6.5,
                        "is_simulated": False,
                        "reading_timestamp": datetime.now(timezone.utc).isoformat(),
                    },
                )
                wait_for_pending_emails(timeout=5.0)
                assert mock_push.called
        finally:
            db.close()
    finally:
        _cleanup_farmer(fid)
