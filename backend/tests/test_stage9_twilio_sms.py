"""Stage 9 Tests: Twilio SMS & Twilio Verify OTP Integration, Lifecycle, Security, and Localization."""
from datetime import datetime, timedelta, timezone
import random
from types import SimpleNamespace
from unittest.mock import patch
import uuid

from fastapi.testclient import TestClient
import pytest
from twilio.base.exceptions import TwilioRestException
from twilio.request_validator import RequestValidator

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models.alert import Alert
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import IrrigationHistory
from app.models.notification import NotificationDelivery, PushSubscription
from app.models.sensor import Sensor, SensorReading
from app.services import sms_service


def _register_farmer(client: TestClient, tag: str, lang: str = "en"):
    unique = uuid.uuid4().hex[:6]
    mobile = f"9{''.join(str(random.randint(0, 9)) for _ in range(9))}"
    res = client.post(
        "/api/auth/register",
        json={
            "farmer_name": f"Stage9 {tag} {unique}",
            "email": f"stage9.{tag}.{unique}@example.com",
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
    return d["farmer"]["farmer_id"], {"Authorization": f"Bearer {d['access_token']}"}, mobile


def _create_field(
    client: TestClient,
    headers: dict,
    farmer_id: str,
    name: str,
    crop: str,
    sensor_id: str,
    min_t: float = 45.0,
    max_t: float = 75.0,
    sensor_status: str = "Online",
):
    res = client.post(
        "/api/fields/",
        headers=headers,
        json={
            "farmer_id": farmer_id,
            "field_name": name,
            "location": "Sector SMS Test",
            "state": "Karnataka",
            "district": "Dharwad",
            "area_acres": 2.0,
            "crop_type": crop,
            "growth_stage": "Vegetative",
            "soil_type": "Clay",
            "irrigation_method": "Drip",
            "sensor_id": sensor_id,
            "sensor_type": "Capacitive Probe",
            "sensor_status": sensor_status,
            "moisture_threshold_min": min_t,
            "moisture_threshold_max": max_t,
        },
    )
    assert res.status_code in (200, 201), res.text
    return res.json()["field_id"]


def _cleanup_farmer(farmer_id: str):
    sms_service.wait_for_pending_sms(timeout=5.0)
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


class _FakeTwilioMessages:
    def __init__(self, handler):
        self._handler = handler

    def create(self, **kwargs):
        return self._handler(**kwargs)


class _FakeVerifyServiceContext:
    def __init__(self, send_handler, check_handler):
        self.verifications = SimpleNamespace(create=send_handler)
        self.verification_checks = SimpleNamespace(create=check_handler)


class _FakeTwilioClient:
    def __init__(self, msg_handler=None, verify_send_handler=None, verify_check_handler=None):
        self.messages = _FakeTwilioMessages(msg_handler or (lambda **kw: SimpleNamespace(sid="SM-FAKE-123")))
        self.verify = SimpleNamespace(
            v2=SimpleNamespace(
                services=lambda sid: _FakeVerifyServiceContext(
                    verify_send_handler or (lambda **kw: SimpleNamespace(status="pending")),
                    verify_check_handler or (lambda **kw: SimpleNamespace(status="approved", valid=True)),
                )
            )
        )


def test_stage9_phone_formatting_and_masking():
    assert sms_service.format_indian_e164("9876543210") == "+919876543210"
    assert sms_service.format_indian_e164("919876543210") == "+919876543210"
    assert sms_service.format_indian_e164("+91-98765-43210") == "+919876543210"
    assert sms_service.mask_phone_number("+919876543210") == "+91******3210"

    for bad in ("", "12345", "0123456789", "5123456789", "+14155551234"):
        with pytest.raises(ValueError):
            sms_service.format_indian_e164(bad)


def test_stage9_auth_isolation_and_missing_twilio_config():
    with TestClient(app) as client:
        assert client.get("/api/notifications/sms/preferences").status_code == 401
        assert client.put("/api/notifications/sms/preferences", json={"sms_notifications_enabled": True}).status_code == 401
        assert client.post("/api/notifications/sms/verify/send").status_code == 401
        assert client.post("/api/notifications/sms/verify/confirm", json={"code": "123456"}).status_code == 401
        assert client.get("/api/notifications/sms/deliveries").status_code == 401
        assert client.post("/api/notifications/sms/test").status_code == 401

        fid, hdr, _ = _register_farmer(client, "noconfig")
        try:
            with patch.object(settings, "TWILIO_ACCOUNT_SID", ""), patch.object(
                settings, "TWILIO_AUTH_TOKEN", ""
            ), patch.object(settings, "TWILIO_PHONE_NUMBER", ""), patch.object(
                settings, "TWILIO_VERIFY_SERVICE_SID", ""
            ):
                prefs = client.get("/api/notifications/sms/preferences", headers=hdr)
                assert prefs.status_code == 200
                body = prefs.json()
                assert body["twilio_sms_configured"] is False
                assert body["twilio_verify_configured"] is False
                assert body["mobile_verified"] is False
                assert body["sms_notifications_enabled"] is False

                # Missing Twilio config -> clean 503 without crash
                otp_res = client.post("/api/notifications/sms/verify/send", headers=hdr)
                assert otp_res.status_code == 503
        finally:
            _cleanup_farmer(fid)


def test_stage9_twilio_verify_otp_lifecycle_rate_limits_and_profile_reset():
    with TestClient(app) as client:
        fid, hdr, mobile = _register_farmer(client, "otp")
        try:
            with patch.object(settings, "TWILIO_ACCOUNT_SID", "AC-TEST-SID"), patch.object(
                settings, "TWILIO_AUTH_TOKEN", "test-auth-token-secret"
            ), patch.object(settings, "TWILIO_PHONE_NUMBER", "+15005550006"), patch.object(
                settings, "TWILIO_VERIFY_SERVICE_SID", "VA-TEST-SID"
            ):
                # Cannot enable SMS before mobile verification
                pre_enable = client.put("/api/notifications/sms/preferences", headers=hdr, json={"sms_notifications_enabled": True})
                assert pre_enable.status_code == 400
                assert "verify" in pre_enable.text.lower()

                sent_calls = []

                def fake_send(**kw):
                    sent_calls.append(kw)
                    return SimpleNamespace(status="pending")

                def fake_check(**kw):
                    if kw["code"] == "999999":
                        return SimpleNamespace(status="approved", valid=True)
                    return SimpleNamespace(status="pending", valid=False)

                fake_client = _FakeTwilioClient(verify_send_handler=fake_send, verify_check_handler=fake_check)
                with patch("app.services.sms_service.get_twilio_client", return_value=fake_client):
                    r_send = client.post("/api/notifications/sms/verify/send", headers=hdr)
                    assert r_send.status_code == 200, r_send.text
                    assert r_send.json()["status"] == "pending"
                    assert sent_calls[0]["to"] == f"+91{mobile}"

                    # Immediate resend blocked by 60s cooldown
                    r_cooldown = client.post("/api/notifications/sms/verify/send", headers=hdr)
                    assert r_cooldown.status_code == 429

                    # Wrong OTP increments attempt counter & rejects
                    r_bad = client.post("/api/notifications/sms/verify/confirm", headers=hdr, json={"code": "111111"})
                    assert r_bad.status_code == 400

                    # Expired OTP check (>10 min)
                    db = SessionLocal()
                    try:
                        f_row = db.query(Farmer).filter(Farmer.farmer_id == fid).first()
                        f_row.otp_last_sent_at = datetime.now(timezone.utc) - timedelta(minutes=11)
                        db.commit()
                    finally:
                        db.close()

                    r_exp = client.post("/api/notifications/sms/verify/confirm", headers=hdr, json={"code": "999999"})
                    assert r_exp.status_code == 400
                    assert "expired" in r_exp.text.lower()

                    # Fresh OTP -> valid code succeeds
                    db = SessionLocal()
                    try:
                        f_row = db.query(Farmer).filter(Farmer.farmer_id == fid).first()
                        f_row.otp_last_sent_at = datetime.now(timezone.utc)
                        db.commit()
                    finally:
                        db.close()

                    r_ok = client.post("/api/notifications/sms/verify/confirm", headers=hdr, json={"code": "999999"})
                    assert r_ok.status_code == 200, r_ok.text
                    assert r_ok.json()["verified"] is True

                    # Now enabling SMS preferences succeeds!
                    r_en = client.put("/api/notifications/sms/preferences", headers=hdr, json={"sms_notifications_enabled": True})
                    assert r_en.status_code == 200
                    assert r_en.json()["sms_notifications_enabled"] is True

                    # Changing mobile number via profile MUST reset mobile_verified to False
                    new_mob = f"9{''.join(str(random.randint(0, 9)) for _ in range(9))}"
                    r_prof = client.put("/api/auth/profile", headers=hdr, json={"mobile_number": new_mob})
                    assert r_prof.status_code == 200, r_prof.text
                    assert r_prof.json()["mobile_verified"] is False
        finally:
            _cleanup_farmer(fid)


def test_stage9_critical_alert_sms_dispatch_dedup_webpush_coexistence_and_isolation():
    with TestClient(app) as client:
        fid_a, hdr_a, mob_a = _register_farmer(client, "alertA", lang="en")
        fid_b, hdr_b, _ = _register_farmer(client, "alertB", lang="en")
        sen_drought = f"SEN-S9D-{uuid.uuid4().hex[:5].upper()}"
        sen_off = f"SEN-S9O-{uuid.uuid4().hex[:5].upper()}"
        try:
            # Verify & enable Farmer A directly in DB for alert integration test
            db = SessionLocal()
            try:
                f_a = db.query(Farmer).filter(Farmer.farmer_id == fid_a).first()
                f_a.mobile_verified = True
                f_a.mobile_verified_at = datetime.now(timezone.utc)
                f_a.sms_notifications_enabled = True
                db.commit()
            finally:
                db.close()

            fld_drought = _create_field(client, hdr_a, fid_a, "Cotton Plot North", "Cotton", sen_drought, min_t=45.0, max_t=75.0)
            sub_res = client.post(
                "/api/notifications/push/subscribe",
                headers=hdr_a,
                json={
                    "endpoint": f"https://fcm.googleapis.com/fcm/send/s9-{uuid.uuid4().hex[:8]}",
                    "keys": {
                        "p256dh": "BOr3n7X2p5oV8hG1W0kLmPqRsTuVwXyZ0123456789abcdefghijklmnopqrstuvwxyzAB",
                        "auth": "k8mN2pQrStUvWxYz123456",
                    },
                },
            )
            assert sub_res.status_code == 201

            sent_sms = []
            sent_push = []

            def fake_sms(**kw):
                sent_sms.append(kw)
                return SimpleNamespace(sid=f"SM-TEST-{len(sent_sms)}")

            def fake_push(subscription_info, data, vapid_private_key, vapid_claims, ttl=3600):
                sent_push.append(data)

            fake_client = _FakeTwilioClient(msg_handler=fake_sms)
            with patch.object(settings, "TWILIO_ACCOUNT_SID", "AC-TEST-SID"), patch.object(
                settings, "TWILIO_AUTH_TOKEN", "test-auth-token-secret"
            ), patch.object(settings, "TWILIO_PHONE_NUMBER", "+15005550006"), patch(
                "app.services.sms_service.get_twilio_client", return_value=fake_client
            ), patch("app.services.webpush_service.webpush", side_effect=fake_push):
                # 1. GET alerts must NEVER trigger SMS or Push
                assert client.get("/api/alerts/active", headers=hdr_a).status_code == 200
                sms_service.wait_for_pending_sms(timeout=5.0)
                assert len(sent_sms) == 0
                assert len(sent_push) == 0

                # 2. Ordinary moisture reading (below min slightly -> high, not critical) does NOT send SMS
                now = datetime.now(timezone.utc)
                assert client.post(
                    "/api/sensors/data",
                    headers=hdr_a,
                    json={
                        "sensor_id": sen_drought,
                        "field_id": fld_drought,
                        "soil_moisture": 42.0,
                        "reading_timestamp": (now - timedelta(minutes=20)).isoformat(),
                        "sensor_status": "Online",
                        "is_simulated": False,
                    },
                ).status_code == 201
                sms_service.wait_for_pending_sms(timeout=5.0)
                assert len(sent_sms) == 0

                # 3. Critical drought reading (deficit >= 5%) -> creates new critical alert -> sends SMS + Web Push
                fld_crit = _create_field(client, hdr_a, fid_a, "Critical Paddy Plot", "Rice", sen_off, min_t=50.0, max_t=80.0)
                assert client.post(
                    "/api/sensors/data",
                    headers=hdr_a,
                    json={
                        "sensor_id": sen_off,
                        "field_id": fld_crit,
                        "soil_moisture": 22.0,
                        "reading_timestamp": (now - timedelta(minutes=10)).isoformat(),
                        "sensor_status": "Online",
                        "is_simulated": False,
                    },
                ).status_code == 201
                sms_service.wait_for_pending_sms(timeout=5.0)
                assert len(sent_sms) == 1
                assert len(sent_push) >= 1
                assert sent_sms[0]["to"] == f"+91{mob_a}"
                assert "Critical Paddy Plot" in sent_sms[0]["body"]
                assert "22.0%" in sent_sms[0]["body"]

                # 4. Duplicate prevention: second reading continuing drought does NOT re-send SMS
                assert client.post(
                    "/api/sensors/data",
                    headers=hdr_a,
                    json={
                        "sensor_id": sen_off,
                        "field_id": fld_crit,
                        "soil_moisture": 21.0,
                        "reading_timestamp": (now - timedelta(minutes=5)).isoformat(),
                        "sensor_status": "Online",
                        "is_simulated": False,
                    },
                ).status_code == 201
                sms_service.wait_for_pending_sms(timeout=5.0)
                assert len(sent_sms) == 1

                # 5. Farmer B cannot view Farmer A's SMS deliveries
                deliv_a = client.get("/api/notifications/sms/deliveries", headers=hdr_a)
                deliv_b = client.get("/api/notifications/sms/deliveries", headers=hdr_b)
                assert deliv_a.status_code == 200 and deliv_a.json()["total"] == 1
                assert deliv_a.json()["deliveries"][0]["status"] == "accepted"
                assert deliv_a.json()["deliveries"][0]["provider_message_sid"] == "SM-TEST-1"
                assert mob_a not in deliv_a.text  # masked recipient only
                assert deliv_b.status_code == 200 and deliv_b.json()["total"] == 0

                # 6. Alert lifecycle (acknowledge) still works cleanly
                alerts_a = client.get(f"/api/alerts?field_id={fld_crit}&status=active", headers=hdr_a).json()["alerts"]
                low_alert = next(a for a in alerts_a if a["alertType"] == "low_moisture")
                assert client.post(f"/api/alerts/{low_alert['id']}/acknowledge", headers=hdr_a).status_code == 200
        finally:
            _cleanup_farmer(fid_a)
            _cleanup_farmer(fid_b)


def test_stage9_sms_preference_disabled_missing_phone_and_multilingual_messages():
    with TestClient(app) as client:
        for lang, expected_tag in [("en", "[KrishiJal]"), ("hi", "[कृषिजल]"), ("kn", "[ಕೃಷಿಜಲ]")]:
            fid, hdr, _ = _register_farmer(client, f"msg-{lang}", lang=lang)
            try:
                db = SessionLocal()
                try:
                    f = db.query(Farmer).filter(Farmer.farmer_id == fid).first()
                    alert = Alert(
                        id=f"alt-msg-{lang}",
                        dedup_key=f"alt-low-fld-{lang}",
                        farmer_id=fid,
                        field_id=f"fld-{lang}",
                        field_name="Plot Green",
                        alert_type="low_moisture",
                        category="low_moisture",
                        severity="critical",
                        source="rule",
                        title="Critical Drought",
                        message="Low moisture",
                        recommended_action="Start drip irrigation",
                        current_moisture=24.5,
                        status="active",
                    )
                    built = sms_service.build_sms_body(alert, f)
                    assert expected_tag in built["body"]
                    assert "Plot Green" in built["body"]
                    assert "24.5%" in built["body"]
                finally:
                    db.close()
            finally:
                _cleanup_farmer(fid)

        # Disabled preference & missing phone checks
        fid2, hdr2, _ = _register_farmer(client, "disabled")
        try:
            db = SessionLocal()
            try:
                f2 = db.query(Farmer).filter(Farmer.farmer_id == fid2).first()
                f2.mobile_verified = True
                f2.sms_notifications_enabled = False
                a = Alert(
                    id="alt-dis-1",
                    dedup_key="alt-low-dis",
                    farmer_id=fid2,
                    field_id="fld-dis",
                    field_name="Dry Plot",
                    alert_type="low_moisture",
                    category="low_moisture",
                    severity="critical",
                    source="rule",
                    title="Critical Drought",
                    message="Dry",
                    current_moisture=19.0,
                    status="active",
                )
                res_disabled = sms_service.dispatch_sms_for_alerts(db, f2, [a])
                assert res_disabled.accepted == 0
                assert "disabled" in res_disabled.message.lower()

                f2.sms_notifications_enabled = True
                f2.mobile_number = ""
                res_missing = sms_service.dispatch_sms_for_alerts(db, f2, [a])
                assert res_missing.accepted == 0
                assert "mobile number" in res_missing.message.lower()
            finally:
                db.close()
        finally:
            _cleanup_farmer(fid2)


def test_stage9_twilio_error_handling_retries_and_status_callback():
    with TestClient(app) as client:
        fid, hdr, _ = _register_farmer(client, "errcb")
        sen_id = f"SEN-S9E-{uuid.uuid4().hex[:5].upper()}"
        try:
            db = SessionLocal()
            try:
                f = db.query(Farmer).filter(Farmer.farmer_id == fid).first()
                f.mobile_verified = True
                f.sms_notifications_enabled = True
                db.commit()
            finally:
                db.close()

            fld_id = _create_field(client, hdr, fid, "Err Plot", "Maize", sen_id, sensor_status="Offline")

            # 1. Invalid credentials (20003) -> permanent, zero retry, no secret leaked
            calls_perm = []

            def fail_20003(**kw):
                calls_perm.append(kw)
                raise TwilioRestException(status=401, uri="/Messages", msg="Authenticate AC-SECRET-TEST", code=20003)

            with patch.object(settings, "TWILIO_ACCOUNT_SID", "AC-SECRET-TEST"), patch.object(
                settings, "TWILIO_AUTH_TOKEN", "super-secret-token"
            ), patch.object(settings, "TWILIO_PHONE_NUMBER", "+15005550006"), patch(
                "app.services.sms_service.get_twilio_client",
                return_value=_FakeTwilioClient(msg_handler=fail_20003),
            ):
                res_test = client.post("/api/notifications/sms/test", headers=hdr)
                assert res_test.status_code == 200
                assert res_test.json()["failed"] == 1
                assert len(calls_perm) == 1  # No retry for permanent 20003
                assert "AC-SECRET-TEST" not in res_test.text
                assert "super-secret-token" not in res_test.text

            # 2. Permanent 21608 (trial unverified destination) -> no retry
            calls_21608 = []

            def fail_21608(**kw):
                calls_21608.append(kw)
                raise TwilioRestException(status=400, uri="/Messages", msg="Unverified number", code=21608)

            with patch.object(settings, "TWILIO_ACCOUNT_SID", "AC-TEST"), patch.object(
                settings, "TWILIO_AUTH_TOKEN", "super-secret-token"
            ), patch.object(settings, "TWILIO_PHONE_NUMBER", "+15005550006"), patch(
                "app.services.sms_service.get_twilio_client",
                return_value=_FakeTwilioClient(msg_handler=fail_21608),
            ):
                res_21608 = client.post("/api/notifications/sms/test", headers=hdr)
                assert res_21608.json()["failed"] == 1
                assert len(calls_21608) == 1

            # 3. Temporary timeout -> retries once and succeeds!
            attempts = []

            def transient_then_ok(**kw):
                attempts.append(1)
                if len(attempts) == 1:
                    raise TimeoutError("Temporary network timeout")
                return SimpleNamespace(sid="SM-RETRY-OK-99")

            with patch.object(settings, "TWILIO_ACCOUNT_SID", "AC-TEST"), patch.object(
                settings, "TWILIO_AUTH_TOKEN", "super-secret-token"
            ), patch.object(settings, "TWILIO_PHONE_NUMBER", "+15005550006"), patch(
                "app.services.sms_service.get_twilio_client",
                return_value=_FakeTwilioClient(msg_handler=transient_then_ok),
            ):
                res_retry = client.post("/api/notifications/sms/test", headers=hdr, json={"field_id": fld_id})
                assert res_retry.status_code == 200
                assert res_retry.json()["accepted"] == 1
                assert len(attempts) == 2

                # 4. Twilio Status Callback updates delivery status + rejects invalid signature
                cb_params = {"MessageSid": "SM-RETRY-OK-99", "MessageStatus": "delivered"}
                cb_url = "http://testserver/api/notifications/sms/status-callback"

                bad_cb = client.post(
                    "/api/notifications/sms/status-callback",
                    data=cb_params,
                    headers={"X-Twilio-Signature": "invalid-sig"},
                )
                assert bad_cb.status_code == 403

                valid_sig = RequestValidator("super-secret-token").compute_signature(cb_url, cb_params)
                ok_cb = client.post(
                    "/api/notifications/sms/status-callback",
                    data=cb_params,
                    headers={"X-Twilio-Signature": valid_sig},
                )
                assert ok_cb.status_code == 200, ok_cb.text
                assert ok_cb.json()["delivery_status"] == "delivered"

                hist = client.get("/api/notifications/sms/deliveries", headers=hdr).json()
                matched = next(d for d in hist["deliveries"] if d["provider_message_sid"] == "SM-RETRY-OK-99")
                assert matched["status"] == "delivered"
        finally:
            _cleanup_farmer(fid)
