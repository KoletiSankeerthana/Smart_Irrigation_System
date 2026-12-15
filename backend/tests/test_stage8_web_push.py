"""Stage 8 Tests (Channel 1): Web Push Notifications (VAPID, PostgreSQL Subscriptions, Event Dispatch & Security)."""
import json
import random
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient
from pywebpush import WebPushException

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models.alert import Alert
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import IrrigationHistory
from app.models.notification import PushSubscription, NotificationDelivery
from app.models.sensor import Sensor, SensorReading


def _register_farmer(client: TestClient, tag: str, lang: str = "en"):
    unique = uuid.uuid4().hex[:6]
    mobile = f"9{''.join(str(random.randint(0, 9)) for _ in range(9))}"
    res = client.post(
        "/api/auth/register",
        json={
            "farmer_name": f"Stage8 {tag} {unique}",
            "email": f"stage8.{tag}.{unique}@example.com",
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
    min_t: float = 40.0,
    max_t: float = 75.0,
):
    res = client.post(
        "/api/fields/",
        headers=headers,
        json={
            "farmer_id": farmer_id,
            "field_name": name,
            "location": "Sector Push Test",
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


def _sample_subscription_payload(suffix: str):
    return {
        "endpoint": f"https://fcm.googleapis.com/fcm/send/krishijal-test-{suffix}",
        "keys": {
            "p256dh": "BOr3n7X2p5oV8hG1W0kLmPqRsTuVwXyZ0123456789abcdefghijklmnopqrstuvwxyzAB",
            "auth": "k8mN2pQrStUvWxYz123456",
        },
        "expirationTime": None,
        "user_agent": "pytest-chrome-push-agent",
        "device_label": "Pytest Chrome",
    }


def test_stage8_vapid_public_key_and_secret_protection():
    with TestClient(app) as client:
        unauth = client.get("/api/notifications/vapid-public-key")
        assert unauth.status_code == 401

        fid, headers = _register_farmer(client, "vapid")
        try:
            res = client.get("/api/notifications/vapid-public-key", headers=headers)
            assert res.status_code == 200, res.text
            body = res.json()
            assert body["configured"] is True
            assert body["public_key"] == settings.VAPID_PUBLIC_KEY
            assert len(body["public_key"]) >= 64
            assert settings.VAPID_PRIVATE_KEY
            assert settings.VAPID_PRIVATE_KEY not in res.text
            assert "private_key" not in res.text.lower()
        finally:
            _cleanup_farmer(fid)


def test_stage8_subscription_crud_validation_and_farmer_isolation():
    with TestClient(app) as client:
        assert client.get("/api/notifications/push/subscriptions").status_code == 401
        assert client.post("/api/notifications/push/subscribe", json=_sample_subscription_payload("unauth")).status_code == 401

        fid_a, hdr_a = _register_farmer(client, "subA")
        fid_b, hdr_b = _register_farmer(client, "subB")
        try:
            # Invalid non-HTTPS remote URL & whitespace key validation
            bad_url = _sample_subscription_payload("bad")
            bad_url["endpoint"] = "http://push.example.com/non-https"
            assert client.post("/api/notifications/push/subscribe", headers=hdr_a, json=bad_url).status_code == 422

            bad_key = _sample_subscription_payload("badkey")
            bad_key["keys"]["auth"] = "has space"
            assert client.post("/api/notifications/push/subscribe", headers=hdr_a, json=bad_key).status_code == 422

            # Create Farmer A subscription
            sub_payload = _sample_subscription_payload(uuid.uuid4().hex[:8])
            res_create = client.post("/api/notifications/push/subscribe", headers=hdr_a, json=sub_payload)
            assert res_create.status_code == 201, res_create.text
            created = res_create.json()
            assert created["farmer_id"] == fid_a
            assert created["is_active"] is True
            sub_id = created["id"]

            # Re-subscribing same endpoint refreshes cleanly without creating duplicates
            res_refresh = client.post("/api/notifications/push/subscribe", headers=hdr_a, json=sub_payload)
            assert res_refresh.status_code == 201
            assert res_refresh.json()["id"] == sub_id

            list_a = client.get("/api/notifications/push/subscriptions", headers=hdr_a)
            assert list_a.status_code == 200
            assert list_a.json()["total"] == 1

            # Cross-farmer isolation: Farmer B sees 0 subscriptions and gets 403 deleting Farmer A's
            list_b = client.get("/api/notifications/push/subscriptions", headers=hdr_b)
            assert list_b.status_code == 200
            assert list_b.json()["total"] == 0

            del_by_b_id = client.delete(f"/api/notifications/push/subscriptions/{sub_id}", headers=hdr_b)
            assert del_by_b_id.status_code == 403

            del_by_b_ep = client.request(
                "DELETE",
                "/api/notifications/push/subscribe",
                headers=hdr_b,
                json={"endpoint": sub_payload["endpoint"]},
            )
            assert del_by_b_ep.status_code == 403

            # Farmer A deletes own subscription cleanly
            del_ok = client.request(
                "DELETE",
                "/api/notifications/push/subscribe",
                headers=hdr_a,
                json={"endpoint": sub_payload["endpoint"]},
            )
            assert del_ok.status_code == 200
            assert client.get("/api/notifications/push/subscriptions", headers=hdr_a).json()["total"] == 0
        finally:
            _cleanup_farmer(fid_a)
            _cleanup_farmer(fid_b)


def test_stage8_push_dispatch_on_new_alert_only_and_no_get_side_effects():
    with TestClient(app) as client:
        fid, hdr = _register_farmer(client, "dispatch", lang="en")
        sensor_id = f"SEN-S8-{uuid.uuid4().hex[:6].upper()}"
        try:
            field_id = _create_field(client, hdr, fid, "Push Plot Alpha", "Tomato", sensor_id, min_t=40.0, max_t=75.0)
            sub_payload = _sample_subscription_payload(uuid.uuid4().hex[:8])
            assert client.post("/api/notifications/push/subscribe", headers=hdr, json=sub_payload).status_code == 201

            sent_calls = []

            def fake_webpush(subscription_info, data, vapid_private_key, vapid_claims, ttl=3600):
                sent_calls.append({
                    "endpoint": subscription_info["endpoint"],
                    "payload": json.loads(data),
                    "has_priv_key": bool(vapid_private_key),
                    "claims": vapid_claims,
                })

            with patch("app.services.webpush_service.webpush", side_effect=fake_webpush):
                # 1. GET endpoints MUST NEVER trigger push notifications
                res_get_active = client.get("/api/alerts/active", headers=hdr)
                assert res_get_active.status_code == 200
                res_get_all = client.get("/api/alerts?status=all", headers=hdr)
                assert res_get_all.status_code == 200
                assert len(sent_calls) == 0

                # 2. POST telemetry dropping below threshold triggers NEW drought alert -> dispatches push
                now_utc = datetime.now(timezone.utc)
                r1 = client.post(
                    "/api/sensors/data",
                    headers=hdr,
                    json={
                        "sensor_id": sensor_id,
                        "field_id": field_id,
                        "soil_moisture": 19.0,
                        "soil_temperature": 31.0,
                        "reading_timestamp": (now_utc).isoformat(),
                        "sensor_status": "Online",
                        "is_simulated": False,
                    },
                )
                assert r1.status_code == 201, r1.text
                drought_pushes = [c for c in sent_calls if c["payload"].get("alert_type") == "low_moisture"]
                assert len(drought_pushes) == 1
                p = drought_pushes[0]["payload"]
                assert "Push Plot Alpha" in p["body"] or "Push Plot Alpha" in p["title"]
                assert p["field_id"] == field_id
                assert p["severity"] in ("critical", "high", "medium")
                assert p["recommended_action"]
                assert p["timestamp"]
                assert p["url"].startswith(f"/alerts?alert_id={p['alert_id']}")
                assert settings.VAPID_PRIVATE_KEY not in json.dumps(p)

                count_after_first = len(sent_calls)

                # 3. Second POST continuing same drought condition updates existing alert, NO duplicate push
                r2 = client.post(
                    "/api/sensors/data",
                    headers=hdr,
                    json={
                        "sensor_id": sensor_id,
                        "field_id": field_id,
                        "soil_moisture": 17.5,
                        "soil_temperature": 31.5,
                        "reading_timestamp": (now_utc.replace(microsecond=0)).isoformat().replace("+00:00", ".500000+00:00"),
                        "sensor_status": "Online",
                        "is_simulated": False,
                    },
                )
                assert r2.status_code == 201, r2.text
                assert len(sent_calls) == count_after_first

                # 4. Explicit test push works cleanly
                res_test = client.post("/api/notifications/push/test", headers=hdr, json={"field_id": field_id})
                assert res_test.status_code == 200
                assert res_test.json()["sent"] == 1
                assert len(sent_calls) == count_after_first + 1
        finally:
            _cleanup_farmer(fid)


def test_stage8_multilingual_push_payloads_hi_and_kn():
    with TestClient(app) as client:
        for lang, expected_marker in [("hi", "कृषिजल अलर्ट"), ("kn", "ಕೃಷಿಜಲ ಎಚ್ಚರಿಕೆ")]:
            fid, hdr = _register_farmer(client, f"lang-{lang}", lang=lang)
            sensor_id = f"SEN-L8-{lang.upper()}-{uuid.uuid4().hex[:4].upper()}"
            try:
                field_id = _create_field(client, hdr, fid, f"Field {lang.upper()}", "Rice", sensor_id, min_t=45.0, max_t=80.0)
                sub_payload = _sample_subscription_payload(f"{lang}-{uuid.uuid4().hex[:6]}")
                assert client.post("/api/notifications/push/subscribe", headers=hdr, json=sub_payload).status_code == 201

                sent_payloads = []

                def fake_webpush(subscription_info, data, vapid_private_key, vapid_claims, ttl=3600):
                    sent_payloads.append(json.loads(data))

                with patch("app.services.webpush_service.webpush", side_effect=fake_webpush):
                    res = client.post(
                        "/api/sensors/data",
                        headers=hdr,
                        json={
                            "sensor_id": sensor_id,
                            "field_id": field_id,
                            "soil_moisture": 22.0,
                            "reading_timestamp": datetime.now(timezone.utc).isoformat(),
                            "sensor_status": "Online",
                            "is_simulated": False,
                        },
                    )
                    assert res.status_code == 201
                    assert len(sent_payloads) >= 1
                    assert any(expected_marker in p["title"] and p["language"] == lang for p in sent_payloads)
            finally:
                _cleanup_farmer(fid)


def test_stage8_expired_410_subscription_pruned_and_failure_isolated():
    with TestClient(app) as client:
        fid, hdr = _register_farmer(client, "prune", lang="en")
        sensor_id = f"SEN-P8-{uuid.uuid4().hex[:6].upper()}"
        try:
            field_id = _create_field(client, hdr, fid, "Prune Field", "Maize", sensor_id, min_t=38.0, max_t=75.0)
            sub_payload = _sample_subscription_payload(f"gone-{uuid.uuid4().hex[:6]}")
            sub_res = client.post("/api/notifications/push/subscribe", headers=hdr, json=sub_payload)
            assert sub_res.status_code == 201
            sub_id = sub_res.json()["id"]

            # 1. Transient provider 500 error MUST NOT crash test push or ingestion
            err_500 = WebPushException("Push service error", response=SimpleNamespace(status_code=500, text="Server Error"))
            with patch("app.services.webpush_service.webpush", side_effect=err_500):
                r_ingest = client.post(
                    "/api/sensors/data",
                    headers=hdr,
                    json={
                        "sensor_id": sensor_id,
                        "field_id": field_id,
                        "soil_moisture": 18.0,
                        "reading_timestamp": datetime.now(timezone.utc).isoformat(),
                        "sensor_status": "Online",
                        "is_simulated": False,
                    },
                )
                assert r_ingest.status_code == 201
                assert client.get("/api/notifications/push/subscriptions", headers=hdr).json()["total"] == 1

            # 2. Permanent 410 Gone removes expired subscription cleanly from PostgreSQL
            err_410 = WebPushException("Gone", response=SimpleNamespace(status_code=410, text="Gone"))
            with patch("app.services.webpush_service.webpush", side_effect=err_410):
                res_test = client.post("/api/notifications/push/test", headers=hdr)
                assert res_test.status_code == 200
                assert res_test.json()["removed_invalid"] == 1
                assert client.get("/api/notifications/push/subscriptions", headers=hdr).json()["total"] == 0

            db = SessionLocal()
            try:
                logs = (
                    db.query(NotificationDelivery)
                    .filter(NotificationDelivery.farmer_id == fid, NotificationDelivery.subscription_id == sub_id)
                    .all()
                )
                assert any(l.status == "expired_removed" and l.provider_status_code == 410 for l in logs)
            finally:
                db.close()
        finally:
            _cleanup_farmer(fid)
