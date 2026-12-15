"""Stage 9 Tests: Automatic Background Alert Monitoring Worker.

Covers:
1. Worker startup, shutdown, disable toggle, duplicate-start prevention, and FastAPI lifespan wiring.
2. Scheduled execution independently of dashboard API requests.
3. Low moisture detection.
4. Drought detection (persistence escalation + weather high heat).
5. Overwatering detection with recorded IrrigationHistory evidence.
6. Stale (>6h) and offline sensor detection.
7. Invalid telemetry detection.
8. Duplicate alert prevention across repeated monitoring cycles.
9. Automatic alert resolution on recovery + lifecycle preservation (acknowledged/dismissed/resolved).
10. Farmer-level isolation (alerts & Web Push scoped strictly to owning farmer).
11. Web Push dispatch ONLY for newly created alerts, expired 410 pruning, zero SMS/Email coupling.
12. Worker failure recovery per field, Web Push exception isolation, and non-overlapping cycle guard.
"""
from datetime import datetime, timedelta, timezone
import json
import random
import threading
import time
import uuid
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from pywebpush import WebPushException

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models.alert import Alert, MonitorCycleRun, MonitorFarmerCycleSummary
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import IrrigationHistory
from app.models.notification import NotificationDelivery, PushSubscription
from app.models.sensor import Sensor, SensorReading
from app.models.weather import WeatherData
from app.services.alert_monitor import (
    AlertMonitorWorker,
    get_alert_monitor,
    stop_alert_monitor,
)


def _register_farmer(client: TestClient, tag: str, lang: str = "en"):
    unique = uuid.uuid4().hex[:6]
    mobile = f"9{''.join(str(random.randint(0, 9)) for _ in range(9))}"
    res = client.post(
        "/api/auth/register",
        json={
            "farmer_name": f"BgMon {tag} {unique}",
            "email": f"bgmon.{tag}.{unique}@example.com",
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
            "location": "Sector BgMon",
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
        db.query(MonitorFarmerCycleSummary).filter(MonitorFarmerCycleSummary.farmer_id == farmer_id).delete(synchronize_session=False)
        db.query(NotificationDelivery).filter(NotificationDelivery.farmer_id == farmer_id).delete(synchronize_session=False)
        db.query(PushSubscription).filter(PushSubscription.farmer_id == farmer_id).delete(synchronize_session=False)
        db.query(Alert).filter(Alert.farmer_id == farmer_id).delete(synchronize_session=False)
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


def _sample_sub_payload(suffix: str):
    return {
        "endpoint": f"https://fcm.googleapis.com/fcm/send/krishijal-bgmon-{suffix}",
        "keys": {
            "p256dh": "BOr3n7X2p5oV8hG1W0kLmPqRsTuVwXyZ0123456789abcdefghijklmnopqrstuvwxyzAB",
            "auth": "k8mN2pQrStUvWxYz123456",
        },
        "expirationTime": None,
        "user_agent": "pytest-bgmon",
        "device_label": "Pytest Device",
    }


def _insert_persisted_reading(
    sensor_id: str,
    field_id: str,
    moisture: float,
    ts: datetime,
    soil_temp: float = 27.0,
    air_temp: float = 30.0,
    ph: float = 6.5,
    is_simulated: bool = False,
):
    db = SessionLocal()
    try:
        row = SensorReading(
            reading_id=f"rdg-{uuid.uuid4().hex[:10]}",
            sensor_id=sensor_id,
            field_id=field_id,
            soil_moisture=moisture,
            soil_temperature=soil_temp,
            air_temperature=air_temp,
            soil_ph=ph,
            reading_timestamp=ts,
            is_simulated=is_simulated,
        )
        db.add(row)
        db.commit()
    finally:
        db.close()


def test_1_worker_startup_shutdown_disable_and_duplicate_guard():
    # Isolated worker startup, duplicate-start guard, disabled config, and clean shutdown
    worker = AlertMonitorWorker(interval_seconds=0.1, initial_delay_seconds=0.5)
    assert worker.start(enabled=False) is False
    assert worker.get_status()["running"] is False

    assert worker.start(enabled=True) is True
    assert worker.get_status()["running"] is True
    # Duplicate start must be blocked while already running
    assert worker.start(enabled=True) is False

    assert worker.stop(timeout=3.0) is True
    assert worker.get_status()["running"] is False

    # FastAPI lifespan automatically starts and stops singleton monitor + endpoint auth
    stop_alert_monitor(timeout=3.0)
    with patch.object(settings, "ALERT_MONITOR_INITIAL_DELAY_SECONDS", 30.0):
        with TestClient(app) as client:
            health = client.get("/health")
            assert health.status_code == 200
            h_body = health.json()
            assert h_body["alert_monitor"]["running"] is True

            # Monitor status endpoint requires auth
            assert client.get("/api/alerts/monitor/status").status_code == 401
            fid, hdr = _register_farmer(client, "stat")
            try:
                st = client.get("/api/alerts/monitor/status", headers=hdr)
                assert st.status_code == 200
                assert st.json()["running"] is True
            finally:
                _cleanup_farmer(fid)

        # Cleanly stopped on FastAPI lifespan exit
        assert get_alert_monitor().get_status()["running"] is False


def test_2_scheduled_execution_and_conditions_independent_of_dashboard():
    client = TestClient(app)
    fid, hdr = _register_farmer(client, "sched", lang="en")
    try:
        s_low = f"SEN-BM-LM-{uuid.uuid4().hex[:5].upper()}"
        s_ow = f"SEN-BM-OW-{uuid.uuid4().hex[:5].upper()}"
        s_stale = f"SEN-BM-ST-{uuid.uuid4().hex[:5].upper()}"
        s_off = f"SEN-BM-OF-{uuid.uuid4().hex[:5].upper()}"
        s_inv = f"SEN-BM-IN-{uuid.uuid4().hex[:5].upper()}"

        f_low = _create_field(client, hdr, fid, "Plot Drought", "Rice", s_low, min_t=45.0, max_t=80.0)
        f_ow = _create_field(client, hdr, fid, "Plot Wet", "Sugarcane", s_ow, min_t=40.0, max_t=70.0)
        f_stale = _create_field(client, hdr, fid, "Plot Stale", "Wheat", s_stale, min_t=35.0, max_t=70.0)
        f_off = _create_field(client, hdr, fid, "Plot Offline", "Maize", s_off, min_t=35.0, max_t=70.0)
        f_inv = _create_field(client, hdr, fid, "Plot Invalid", "Cotton", s_inv, min_t=35.0, max_t=70.0)

        now = datetime.now(timezone.utc)
        # 1) Drought persistence (3 low readings over 7h -> critical low_moisture + high heat drought_risk)
        _insert_persisted_reading(s_low, f_low, 25.0, now - timedelta(hours=7))
        _insert_persisted_reading(s_low, f_low, 22.0, now - timedelta(hours=3))
        _insert_persisted_reading(s_low, f_low, 19.5, now - timedelta(minutes=5))

        # 2) Overwatering with persisted IrrigationHistory evidence
        _insert_persisted_reading(s_ow, f_ow, 88.0, now - timedelta(minutes=5))
        db = SessionLocal()
        try:
            db.add(
                IrrigationHistory(
                    id=f"act-ow-{uuid.uuid4().hex[:6]}",
                    field_id=f_ow,
                    farmer_id=fid,
                    field_name="Plot Wet",
                    crop_name="Sugarcane",
                    action="start",
                    mode="physical_iot",
                    status="Running",
                    duration_minutes=30,
                    water_volume_liters=250.0,
                    started_at=now - timedelta(minutes=20),
                )
            )
            # High heat weather triggers weather_heat drought advisory on Plot Drought
            db.add(
                WeatherData(
                    field_id=f_low,
                    temperature=41.2,
                    humidity=24.0,
                    rainfall_probability=5.0,
                    expected_precipitation_mm=0.0,
                    wind_speed=12.0,
                    weather_condition="Clear Hot",
                    forecast_timestamp=now,
                )
            )
            # 3) Stale reading (> 6h old)
            db.add(
                SensorReading(
                    reading_id=f"rdg-{uuid.uuid4().hex[:10]}",
                    sensor_id=s_stale,
                    field_id=f_stale,
                    soil_moisture=55.0,
                    soil_temperature=25.0,
                    air_temperature=28.0,
                    soil_ph=6.5,
                    reading_timestamp=now - timedelta(hours=9),
                    is_simulated=False,
                )
            )
            # 4) Offline sensor connectivity + healthy old reading so sensor_offline fires
            off_sensor = db.query(Sensor).filter(Sensor.sensor_id == s_off).first()
            off_sensor.sensor_status = "Offline"
            off_sensor.last_heartbeat = now - timedelta(hours=2)
            db.add(
                SensorReading(
                    reading_id=f"rdg-{uuid.uuid4().hex[:10]}",
                    sensor_id=s_off,
                    field_id=f_off,
                    soil_moisture=55.0,
                    soil_temperature=25.0,
                    air_temperature=28.0,
                    soil_ph=6.5,
                    reading_timestamp=now - timedelta(minutes=10),
                    is_simulated=False,
                )
            )
            # 5) Invalid sensor telemetry directly stored (out of valid 0-100 range)
            db.add(
                SensorReading(
                    reading_id=f"rdg-{uuid.uuid4().hex[:10]}",
                    sensor_id=s_inv,
                    field_id=f_inv,
                    soil_moisture=142.0,
                    soil_temperature=25.0,
                    air_temperature=28.0,
                    soil_ph=6.5,
                    reading_timestamp=now - timedelta(minutes=2),
                    is_simulated=False,
                )
            )
            db.commit()
        finally:
            db.close()

        # Run scheduled background worker WITHOUT calling any /api/alerts dashboard endpoint!
        push_calls = []

        def _fake_push(db_sess, farmer, created):
            push_calls.append((farmer.farmer_id, [a.alert_type for a in created]))
            return SimpleNamespace(sent=len(created))

        worker = AlertMonitorWorker(
            interval_seconds=0.1,
            initial_delay_seconds=0.0,
            webpush_dispatcher=_fake_push,
            email_dispatcher=lambda d, f, c: SimpleNamespace(sent=0, failed=0, skipped_duplicate=0, skipped_ineligible=0, skipped_simulated=0),
        )
        assert worker.start(enabled=True) is True
        deadline = time.monotonic() + 5.0
        while worker.get_status()["cycles_completed"] < 2 and time.monotonic() < deadline:
            time.sleep(0.05)
        worker.stop(timeout=3.0)

        status_snap = worker.get_status()
        assert status_snap["cycles_completed"] >= 2

        # Verify persisted PostgreSQL alerts directly in DB
        db = SessionLocal()
        try:
            persisted = (
                db.query(Alert)
                .filter(Alert.farmer_id == fid, Alert.status == "active")
                .all()
            )
            by_field_type = {(a.field_id, a.alert_type): a for a in persisted}
            assert (f_low, "low_moisture") in by_field_type
            assert by_field_type[(f_low, "low_moisture")].severity == "critical"
            assert (f_low, "weather_heat") in by_field_type
            assert (f_ow, "overwatering_risk") in by_field_type
            assert by_field_type[(f_ow, "overwatering_risk")].severity == "critical"
            assert (f_stale, "stale_sensor") in by_field_type
            assert (f_off, "offline_sensor") in by_field_type
            assert (f_inv, "invalid_sensor") in by_field_type
        finally:
            db.close()

        # Verify zero duplicate Web Push calls across cycle 2+ for the same active alerts
        flattened_types = [t for _, types in push_calls for t in types]
        assert flattened_types.count("low_moisture") == 1
        assert flattened_types.count("overwatering_risk") == 1
        assert flattened_types.count("stale_sensor") == 1
        assert flattened_types.count("offline_sensor") == 1
        assert flattened_types.count("invalid_sensor") == 1
    finally:
        _cleanup_farmer(fid)


def test_3_dedup_recovery_lifecycle_and_ml_fallback():
    client = TestClient(app)
    fid, hdr = _register_farmer(client, "life", lang="en")
    try:
        s_id = f"SEN-BM-LF-{uuid.uuid4().hex[:5].upper()}"
        f_id = _create_field(client, hdr, fid, "Plot Recovery", "Rice", s_id, min_t=40.0, max_t=75.0)
        t0 = datetime.now(timezone.utc)
        _insert_persisted_reading(s_id, f_id, 22.0, t0 - timedelta(minutes=2))

        worker = AlertMonitorWorker(
            webpush_dispatcher=lambda d, f, c: SimpleNamespace(sent=0),
            email_dispatcher=lambda d, f, c: SimpleNamespace(sent=0, failed=0, skipped_duplicate=0, skipped_ineligible=0, skipped_simulated=0),
        )

        # Simulate ML model unavailability fallback on Cycle 1: rule-based low_moisture still works!
        with patch("app.ml.predict.predict_for_field", side_effect=RuntimeError("ML unavailable")):
            c1 = worker.run_cycle(now=t0)
            assert c1["errors"] == 0
            worker.run_cycle(now=t0 + timedelta(seconds=30))

        db = SessionLocal()
        try:
            active_rows = db.query(Alert).filter(Alert.field_id == f_id, Alert.alert_type == "low_moisture").all()
            assert len(active_rows) == 1
            alert_id = active_rows[0].id
            assert active_rows[0].status == "active"
        finally:
            db.close()

        # Valid ML prediction -> creates ml_irrigation_risk alert automatically
        ml_valid = {
            "prediction": 1,
            "confidence_pct": 88.5,
            "model_used": "RandomForest",
            "probabilities": {"requires_irrigation": 0.885},
            "recommended_volume_liters": 240.0,
            "recommended_start_time": "06:00",
        }
        with patch("app.ml.predict.predict_for_field", return_value=ml_valid):
            worker.run_cycle(now=t0 + timedelta(seconds=45))
            # Acknowledge rule alert, ensure next cycle keeps it acknowledged and does not duplicate ML alert
            ack = client.post(f"/api/alerts/{alert_id}/acknowledge", headers=hdr)
            assert ack.status_code == 200
            worker.run_cycle(now=t0 + timedelta(seconds=60))

        db = SessionLocal()
        try:
            ml_rows = db.query(Alert).filter(Alert.field_id == f_id, Alert.alert_type == "ml_irrigation_risk").all()
            assert len(ml_rows) == 1
            assert ml_rows[0].source == "ml"
            assert ml_rows[0].ml_model_name == "RandomForest"
            assert ml_rows[0].ml_confidence_pct == 88.5
        finally:
            db.close()

        # Recover soil moisture into optimal range (58%) -> next cycle resolves open alerts cleanly & keeps history
        _insert_persisted_reading(s_id, f_id, 58.0, t0 + timedelta(minutes=1))
        with patch("app.ml.predict.predict_for_field", return_value={"prediction": 0, "confidence_pct": 91.0, "probabilities": {"requires_irrigation": 0.09}}):
            worker.run_cycle(now=t0 + timedelta(minutes=2))

        db = SessionLocal()
        try:
            hist_rows = db.query(Alert).filter(Alert.id == alert_id).all()
            assert len(hist_rows) == 1
            assert hist_rows[0].status == "resolved"
            assert hist_rows[0].acknowledged_at is not None
            assert hist_rows[0].resolved_at is not None
            ml_after = db.query(Alert).filter(Alert.field_id == f_id, Alert.alert_type == "ml_irrigation_risk").first()
            assert ml_after is not None and ml_after.status == "resolved"
        finally:
            db.close()
    finally:
        _cleanup_farmer(fid)


def test_4_farmer_isolation_webpush_only_and_expired_subscription_pruning():
    client = TestClient(app)
    fid_a, hdr_a = _register_farmer(client, "isoA", lang="hi")
    fid_b, hdr_b = _register_farmer(client, "isoB", lang="en")
    try:
        sub_a = client.post("/api/notifications/push/subscribe", headers=hdr_a, json=_sample_sub_payload("a"))
        sub_b = client.post("/api/notifications/push/subscribe", headers=hdr_b, json=_sample_sub_payload("b"))
        assert sub_a.status_code == 201 and sub_b.status_code == 201
        sub_a_id = sub_a.json()["id"]

        s_a = f"SEN-BM-A-{uuid.uuid4().hex[:5].upper()}"
        s_b = f"SEN-BM-B-{uuid.uuid4().hex[:5].upper()}"
        f_a = _create_field(client, hdr_a, fid_a, "FarmerA Rice", "Rice", s_a, min_t=45.0, max_t=75.0)
        f_b = _create_field(client, hdr_b, fid_b, "FarmerB Wheat", "Wheat", s_b, min_t=40.0, max_t=75.0)

        now = datetime.now(timezone.utc)
        _insert_persisted_reading(s_a, f_a, 16.0, now - timedelta(minutes=1))  # Low moisture on A
        _insert_persisted_reading(s_b, f_b, 58.0, now - timedelta(minutes=1))  # Healthy on B

        sent_to_endpoints = []
        sent_emails = []

        def _mock_webpush(sub_info, payload_json):
            sent_to_endpoints.append((sub_info["endpoint"], json.loads(payload_json)))

        def _mock_resend(payload, headers, timeout):
            sent_emails.append(payload)
            return httpx.Response(200, json={"id": f"re_bg_{len(sent_emails)}"})

        worker = AlertMonitorWorker()
        with (
            patch.object(settings, "VAPID_PUBLIC_KEY", "test_vapid_pub"),
            patch.object(settings, "VAPID_PRIVATE_KEY", "test_vapid_priv"),
            patch.object(settings, "RESEND_API_KEY", "re_test_bgmon_key_123"),
            patch.object(settings, "RESEND_FROM_EMAIL", "alerts@krishijal.in"),
            patch("app.services.webpush_service._default_webpush_sender", side_effect=_mock_webpush),
            patch("app.services.email_service.post_resend_email", side_effect=_mock_resend),
            patch("app.services.sms_service.dispatch_sms_for_alerts_async") as sms_spy,
        ):
            r1 = worker.run_cycle(now=now)
            assert r1["pushes_sent"] >= 1
            assert r1["emails_sent"] >= 1
            # Repeat cycle must NOT re-notify Web Push or Email for unchanged active alert
            count_after_first = len(sent_to_endpoints)
            emails_after_first = len(sent_emails)
            worker.run_cycle(now=now + timedelta(seconds=15))
            assert len(sent_to_endpoints) == count_after_first
            assert len(sent_emails) == emails_after_first
            # Must NEVER trigger SMS in background monitor
            assert not sms_spy.called
            # Hindi localization honored in Resend email sent to Farmer A
            assert any("FarmerA Rice" in (e.get("subject") or "") and "नमस्ते" in (e.get("text") or "") for e in sent_emails)

        # Only Farmer A's endpoint received Web Push (scoped cleanly from test endpoints)
        test_eps = [ep for ep, _ in sent_to_endpoints if "krishijal-bgmon-" in ep]
        assert len(test_eps) >= 1
        assert all("krishijal-bgmon-a" in ep for ep in test_eps)
        assert not any("krishijal-bgmon-b" in ep for ep in test_eps)

        # Verify expired 410 subscription gets pruned without crashing worker
        _insert_persisted_reading(s_a, f_a, 89.0, now + timedelta(minutes=1))
        db = SessionLocal()
        try:
            db.add(
                IrrigationHistory(
                    id=f"act-exp-{uuid.uuid4().hex[:6]}",
                    field_id=f_a,
                    farmer_id=fid_a,
                    field_name="FarmerA Rice",
                    crop_name="Rice",
                    action="start",
                    mode="physical_iot",
                    status="Running",
                    duration_minutes=20,
                    started_at=now,
                )
            )
            db.commit()
        finally:
            db.close()

        resp_410 = SimpleNamespace(status_code=410)
        exc_410 = WebPushException("Subscription expired", response=resp_410)
        with (
            patch.object(settings, "VAPID_PUBLIC_KEY", "test_vapid_pub"),
            patch.object(settings, "VAPID_PRIVATE_KEY", "test_vapid_priv"),
            patch("app.services.webpush_service._default_webpush_sender", side_effect=exc_410),
        ):
            res_exp = worker.run_cycle(now=now + timedelta(minutes=2))
            assert res_exp["errors"] == 0

        db = SessionLocal()
        try:
            assert db.query(PushSubscription).filter(PushSubscription.id == sub_a_id).first() is None
            # Farmer B never got Farmer A's alerts
            assert db.query(Alert).filter(Alert.farmer_id == fid_b, Alert.status == "active").count() == 0
        finally:
            db.close()
    finally:
        _cleanup_farmer(fid_a)
        _cleanup_farmer(fid_b)


def test_5_field_failure_isolation_push_error_recovery_and_overlap_guard():
    client = TestClient(app)
    fid, hdr = _register_farmer(client, "resil", lang="en")
    try:
        s_bad = f"SEN-BM-BD-{uuid.uuid4().hex[:5].upper()}"
        s_good = f"SEN-BM-GD-{uuid.uuid4().hex[:5].upper()}"
        f_bad = _create_field(client, hdr, fid, "Field Boom", "Rice", s_bad, min_t=45.0, max_t=80.0)
        f_good = _create_field(client, hdr, fid, "Field Survives", "Wheat", s_good, min_t=45.0, max_t=80.0)

        now = datetime.now(timezone.utc)
        _insert_persisted_reading(s_bad, f_bad, 15.0, now - timedelta(minutes=1))
        _insert_persisted_reading(s_good, f_good, 15.0, now - timedelta(minutes=1))

        from app.services import alert_service as real_alert_svc

        orig_reconcile = real_alert_svc.reconcile_single_field_alerts

        def _fail_only_bad_field(db, farmer_id, field_id, now=None):
            if field_id == f_bad:
                raise RuntimeError("Simulated DB transient error for Field Boom")
            return orig_reconcile(db, farmer_id, field_id, now=now)

        # Even when f_bad fails AND push fails on f_good, cycle completes and f_good alert persists!
        def _boom_push(*args, **kwargs):
            raise RuntimeError("Simulated WebPush network timeout")

        worker = AlertMonitorWorker(
            webpush_dispatcher=_boom_push,
            email_dispatcher=lambda d, f, c: SimpleNamespace(sent=0, failed=0, skipped_duplicate=0, skipped_ineligible=0, skipped_simulated=0),
        )
        with patch("app.services.alert_monitor.reconcile_single_field_alerts", side_effect=_fail_only_bad_field):
            summary = worker.run_cycle(now=now)
            assert summary["errors"] >= 2  # 1 field error + 1 push error
            assert summary["fields_checked"] >= 1

        db = SessionLocal()
        try:
            good_alert = (
                db.query(Alert)
                .filter(Alert.field_id == f_good, Alert.alert_type == "low_moisture", Alert.status == "active")
                .first()
            )
            assert good_alert is not None
        finally:
            db.close()

        # Non-overlapping cycle guard: second call while _cycle_lock is held returns skipped_overlap=True
        worker._cycle_lock.acquire()
        try:
            overlap_res = worker.run_cycle(now=now)
            assert overlap_res["skipped_overlap"] is True
        finally:
            worker._cycle_lock.release()
    finally:
        _cleanup_farmer(fid)


def test_6_persisted_status_isolation_stopped_and_error_states():
    stop_alert_monitor(timeout=3.0)
    client = TestClient(app)
    fid_a, hdr_a = _register_farmer(client, "statA", lang="en")
    fid_b, hdr_b = _register_farmer(client, "statB", lang="hi")
    try:
        # 1) When worker is stopped, API must NOT falsely claim 'running'
        stopped_a = client.get("/api/alerts/monitor/status", headers=hdr_a)
        assert stopped_a.status_code == 200
        s_body = stopped_a.json()
        assert s_body["running"] is False
        assert s_body["worker_status"] == "stopped"
        assert s_body["next_scheduled_at"] is None

        s_a1 = f"SEN-BM-S1-{uuid.uuid4().hex[:5].upper()}"
        s_a2 = f"SEN-BM-S2-{uuid.uuid4().hex[:5].upper()}"
        s_b1 = f"SEN-BM-SB-{uuid.uuid4().hex[:5].upper()}"
        f_a1 = _create_field(client, hdr_a, fid_a, "MonA Dry", "Rice", s_a1, min_t=45.0, max_t=80.0)
        f_a2 = _create_field(client, hdr_a, fid_a, "MonA Ok", "Wheat", s_a2, min_t=35.0, max_t=80.0)
        f_b1 = _create_field(client, hdr_b, fid_b, "MonB SecretFail", "Cotton", s_b1, min_t=45.0, max_t=80.0)

        now = datetime.now(timezone.utc)
        _insert_persisted_reading(s_a1, f_a1, 18.0, now - timedelta(minutes=2))
        _insert_persisted_reading(s_a2, f_a2, 60.0, now - timedelta(minutes=2))
        _insert_persisted_reading(s_b1, f_b1, 20.0, now - timedelta(minutes=2))

        from app.services import alert_service as real_alert_svc
        orig_reconcile = real_alert_svc.reconcile_single_field_alerts

        def _fail_only_b(db, farmer_id, field_id, now=None, stats_out=None):
            if field_id == f_b1:
                raise RuntimeError("postgresql://secret_user:secret_pass@localhost/db error on MonB")
            return orig_reconcile(db, farmer_id, field_id, now=now, stats_out=stats_out)

        mon = get_alert_monitor()
        with (
            patch("app.services.alert_monitor.reconcile_single_field_alerts", side_effect=_fail_only_b),
            patch("app.services.alert_monitor.dispatch_email_for_alerts", return_value=SimpleNamespace(sent=0, failed=0, skipped_duplicate=0, skipped_ineligible=0, skipped_simulated=0)),
        ):
            mon.run_cycle(now=now)

        # Farmer A sees ONLY Farmer A's 2 fields and zero leakage from Farmer B's error;
        # Farmer A's last_successful_at is populated from Farmer A's own successful summary!
        res_a1 = client.get("/api/alerts/monitor/status", headers=hdr_a).json()
        assert res_a1["has_farmer_history"] is True
        assert res_a1["last_cycle_fields_checked"] == 2
        assert res_a1["last_cycle_alerts_created"] >= 1
        assert res_a1["last_cycle_errors"] == 0
        assert res_a1["last_successful_at"] is not None
        assert res_a1["worker_status"] == "stopped"  # Thread not started
        assert "MonB" not in str(res_a1)
        assert "secret_pass" not in str(res_a1)
        assert len(res_a1["recent_history"]) == 1

        # Farmer B sees error state with credentials sanitized
        res_b1 = client.get("/api/alerts/monitor/status", headers=hdr_b).json()
        assert res_b1["last_cycle_fields_checked"] == 0
        assert res_b1["last_cycle_errors"] >= 1
        assert res_b1["worker_status"] == "error"
        assert "secret_pass" not in str(res_b1)
        assert "[REDACTED]" in (res_b1["last_error"] or "")
        assert "MonA" not in str(res_b1)

        # 2) Recover Farmer A + start worker -> running state, next_scheduled_at populated, resolved count > 0
        _insert_persisted_reading(s_a1, f_a1, 60.0, now + timedelta(minutes=1))
        with (
            patch.object(settings, "ALERT_MONITOR_INITIAL_DELAY_SECONDS", 20.0),
            patch("app.ml.predict.predict_for_field", return_value={"prediction": 0, "confidence_pct": 90.0, "probabilities": {"requires_irrigation": 0.1}}),
            patch("app.services.alert_monitor.dispatch_email_for_alerts", return_value=SimpleNamespace(sent=0, failed=0, skipped_duplicate=0, skipped_ineligible=0, skipped_simulated=0)),
        ):
            assert mon.start(enabled=True) is True
            mon.run_cycle(now=now + timedelta(minutes=2))
            res_a2 = client.get("/api/alerts/monitor/status", headers=hdr_a).json()
            assert res_a2["worker_status"] == "running"
            assert res_a2["running"] is True
            assert res_a2["next_scheduled_at"] is not None
            assert res_a2["last_successful_at"] is not None
            assert res_a2["last_cycle_alerts_resolved"] >= 1
            assert len(res_a2["recent_history"]) == 2
            mon.stop(timeout=3.0)

        # 3) Pre-loop cycle failure reports worker_status == 'error' cleanly without secrets
        with patch.object(mon, "_fetch_eligible_field_targets", side_effect=RuntimeError("postgresql://admin:topsecret@localhost/db down")):
            mon.run_cycle(now=now + timedelta(minutes=3))
        err_view = client.get("/api/alerts/monitor/status", headers=hdr_a).json()
        assert err_view["worker_status"] == "error"
        assert "topsecret" not in str(err_view)
        mon.stop(timeout=3.0)
    finally:
        stop_alert_monitor(timeout=3.0)
        _cleanup_farmer(fid_a)
        _cleanup_farmer(fid_b)


def test_7_worker_email_failure_isolation_orphan_recovery_and_secret_redaction():
    stop_alert_monitor(timeout=3.0)
    client = TestClient(app)
    fid, hdr = _register_farmer(client, "emailfail", lang="en")
    orphan_id = f"mon-orphan-{uuid.uuid4().hex[:8]}"
    try:
        sub = client.post("/api/notifications/push/subscribe", headers=hdr, json=_sample_sub_payload("ef"))
        assert sub.status_code == 201
        s_id = f"SEN-BM-EF-{uuid.uuid4().hex[:5].upper()}"
        f_id = _create_field(client, hdr, fid, "EmailFail Plot", "Rice", s_id, min_t=45.0, max_t=75.0)
        now = datetime.now(timezone.utc)
        _insert_persisted_reading(s_id, f_id, 14.0, now - timedelta(minutes=1))

        # Seed an orphaned 'running' cycle row simulating a mid-cycle process crash
        db = SessionLocal()
        try:
            db.add(
                MonitorCycleRun(
                    id=orphan_id,
                    status="running",
                    interval_seconds=60.0,
                    started_at=now - timedelta(minutes=10),
                    errors_count=0,
                )
            )
            db.commit()
        finally:
            db.close()

        secret_resend_key = "re_SECRET_RESEND_MUST_NOT_LEAK_999"

        def _boom_email(*args, **kwargs):
            raise RuntimeError(f"Resend failure with key {secret_resend_key}")

        mon = AlertMonitorWorker(
            interval_seconds=20.0,
            initial_delay_seconds=20.0,
            webpush_dispatcher=lambda d, f, c: SimpleNamespace(sent=1, failed=0, removed_invalid=0, skipped_duplicate=0),
            email_dispatcher=_boom_email,
        )
        assert mon.start(enabled=True) is True
        try:
            summary = mon.run_cycle(now=now)
            assert summary["alerts_created"] >= 1
            assert summary["pushes_sent"] >= 1
            assert summary["errors"] >= 1

            db_st = SessionLocal()
            try:
                st = mon.get_farmer_status(db_st, fid, history_limit=5)
                assert st["last_cycle_pushes_sent"] == 1
                assert secret_resend_key not in str(st)
                assert "[REDACTED]" in (st["last_error"] or "")
            finally:
                db_st.close()
        finally:
            mon.stop(timeout=3.0)

        db_check = SessionLocal()
        try:
            orphan_row = db_check.query(MonitorCycleRun).filter(MonitorCycleRun.id == orphan_id).first()
            assert orphan_row is not None
            assert orphan_row.status == "aborted"
            assert orphan_row.finished_at is not None
            db_check.query(MonitorCycleRun).filter(MonitorCycleRun.id == orphan_id).delete(synchronize_session=False)
            db_check.commit()
        finally:
            db_check.close()
    finally:
        _cleanup_farmer(fid)
