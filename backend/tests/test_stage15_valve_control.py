"""Stage 15 Tests: IoT-Based Automated Irrigation Valve Control & Execution Management.

Covers all Phase 9 test requirements against PostgreSQL & FastAPI:
1. Authorized & unauthorized commands (JWT and X-Device-Key).
2. Farmer & device cross-tenant isolation.
3. Duplicate command prevention (idempotency_key).
4. Replay protection (duplicate ACK / post-terminal report -> 409).
5. Device offline behavior (farmer OPEN blocked + device poll/ack 403).
6. Command lifecycle: PENDING -> SENT -> ACKNOWLEDGED -> RUNNING -> COMPLETED.
7. Simulated Wokwi provenance (execution_source="wokwi", hardware_connected=False).
8. Execution fail-safe timeout -> TIMEOUT & valve_state="OFF".
9. Emergency stop overriding active/pending commands.
10. Maximum duration enforcement.
11. Stale sensor (>6h) rejection.
12. Rain deferral rejection.
13. Conflicting active irrigation command rejection.
14. Automation disabled by default & explicit opt-in workflow.
15. Manual confirmation enforcement (confirmed=True required).
16. Notification deduplication & EN/HI/KN alert localization (mocked external providers).
17. System Monitoring valve execution telemetry counters.
"""
from datetime import datetime, timedelta, timezone
import random
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import uuid

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models.alert import Alert
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import IrrigationHistory, IrrigationScheduleRecord, ValveCommandRecord
from app.models.notification import NotificationDelivery, PushSubscription
from app.models.sensor import Sensor, SensorReading
from app.models.weather import WeatherData
from app.services.alert_monitor import AlertMonitorWorker
from app.services.valve_control_service import reconcile_expired_valve_commands
from app.utils.security import generate_device_key


def _register_farmer(client: TestClient, tag: str, lang: str = "en"):
    unique = uuid.uuid4().hex[:6]
    mobile = f"9{''.join(str(random.randint(0, 9)) for _ in range(9))}"
    res = client.post(
        "/api/auth/register",
        json={
            "farmer_name": f"Valve {tag} {unique}",
            "email": f"valve.{tag}.{unique}@example.com",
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


def _cleanup_farmer(farmer_id: str) -> None:
    db = SessionLocal()
    try:
        db.query(NotificationDelivery).filter(NotificationDelivery.farmer_id == farmer_id).delete()
        db.query(PushSubscription).filter(PushSubscription.farmer_id == farmer_id).delete()
        db.query(ValveCommandRecord).filter(ValveCommandRecord.farmer_id == farmer_id).delete()
        db.query(Alert).filter(Alert.farmer_id == farmer_id).delete()
        db.query(IrrigationScheduleRecord).filter(IrrigationScheduleRecord.farmer_id == farmer_id).delete()
        db.query(IrrigationHistory).filter(IrrigationHistory.farmer_id == farmer_id).delete()
        f_ids = [r[0] for r in db.query(Field.field_id).filter(Field.farmer_id == farmer_id).all()]
        if f_ids:
            db.query(WeatherData).filter(WeatherData.field_id.in_(f_ids)).delete(synchronize_session=False)
            db.query(SensorReading).filter(SensorReading.field_id.in_(f_ids)).delete(synchronize_session=False)
            db.query(Sensor).filter(Sensor.field_id.in_(f_ids)).delete(synchronize_session=False)
        db.query(Field).filter(Field.farmer_id == farmer_id).delete()
        db.query(Farmer).filter(Farmer.farmer_id == farmer_id).delete()
        db.commit()
    finally:
        db.close()


def _seed_field_with_device(
    farmer_id: str,
    crop: str = "Tomato",
    moisture: float = 30.0,
    age_hours: float = 0.2,
    sensor_status: str = "Online",
    device_source: str = "wokwi",
    rain_prob: float = 10.0,
    precip_mm: float = 0.0,
    max_duration_mins: int = 45,
):
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        field_id = f"fld-{uuid.uuid4().hex[:8]}"
        device_id = f"ESP32_{uuid.uuid4().hex[:6].upper()}"
        raw_key, key_hash, key_prefix = generate_device_key()

        db.add(
            Field(
                field_id=field_id,
                farmer_id=farmer_id,
                field_name=f"{crop} Plot {field_id[-4:]}",
                crop_type=crop,
                growth_stage="Vegetative",
                soil_type="Loam",
                area_acres=2.0,
                irrigation_type="Drip",
                location="Dharwad",
                state="Karnataka",
                district="Dharwad",
                max_irrigation_duration_minutes=max_duration_mins,
                created_at=now,
            )
        )
        db.add(
            Sensor(
                sensor_id=device_id,
                field_id=field_id,
                device_name=f"Wokwi Node {device_id[-4:]}",
                sensor_type="soil_moisture",
                sensor_status=sensor_status,
                device_source=device_source,
                device_key_hash=key_hash,
                device_key_prefix=key_prefix,
                valve_state="OFF",
                valve_gpio_pin=26,
                last_heartbeat=now - timedelta(hours=age_hours),
            )
        )
        db.add(
            SensorReading(
                reading_id=f"rd-{uuid.uuid4().hex[:8]}",
                sensor_id=device_id,
                field_id=field_id,
                soil_moisture=moisture,
                soil_temperature=25.5,
                air_temperature=28.0,
                humidity=55.0,
                is_simulated=True,
                source="wokwi",
                reading_timestamp=now - timedelta(hours=age_hours),
            )
        )
        db.add(
            WeatherData(
                weather_id=f"wt-{uuid.uuid4().hex[:8]}",
                field_id=field_id,
                temperature=28.0,
                humidity=55.0,
                rainfall_probability=rain_prob,
                expected_precipitation_mm=precip_mm,
                wind_speed=8.0,
                weather_condition="Clear" if rain_prob < 50 else "Rain Expected",
                et0_mm=4.2,
                provider="open-meteo",
                is_live=True,
                forecast_timestamp=now,
            )
        )
        db.commit()
        return field_id, device_id, raw_key
    finally:
        db.close()


def test_full_valve_command_lifecycle_wokwi_and_monitoring():
    """Tests 1, 3, 4, 6, 7, 16, 17: Lifecycle, idempotency, replay block, Wokwi provenance, i18n alerts & monitor counts."""
    client = TestClient(app)
    farmer_id, headers = _register_farmer(client, "life", lang="hi")
    try:
        fld_id, dev_id, dev_key = _seed_field_with_device(farmer_id, moisture=29.0)
        dev_headers = {"X-Device-Key": dev_key}

        # Unauthorized check
        assert client.get("/api/irrigation/valve/overview").status_code == 401
        assert client.get(f"/api/iot/commands/pending?device_id={dev_id}", headers={"X-Device-Key": "wrong"}).status_code == 401

        # Create command with idempotency_key (duplicate submission returns exact same command_id)
        idem = f"idem-{uuid.uuid4().hex[:8]}"
        r1 = client.post(
            "/api/irrigation/valve/commands",
            json={
                "field_id": fld_id,
                "command_type": "OPEN",
                "duration_minutes": 15,
                "confirmed": True,
                "idempotency_key": idem,
            },
            headers=headers,
        )
        assert r1.status_code == 201, r1.text
        cmd = r1.json()
        cmd_id = cmd["command_id"]
        assert cmd["status"] == "PENDING"
        assert cmd["execution_source"] == "wokwi"

        r_dup = client.post(
            "/api/irrigation/valve/commands",
            json={
                "field_id": fld_id,
                "command_type": "OPEN",
                "duration_minutes": 15,
                "confirmed": True,
                "idempotency_key": idem,
            },
            headers=headers,
        )
        assert r_dup.status_code == 201
        assert r_dup.json()["command_id"] == cmd_id

        # Device polls pending command -> transitions PENDING -> SENT
        poll = client.get(f"/api/iot/commands/pending?device_id={dev_id}", headers=dev_headers)
        assert poll.status_code == 200, poll.text
        pdata = poll.json()
        assert pdata["has_command"] is True
        assert pdata["command"]["command_id"] == cmd_id
        assert pdata["command"]["command_type"] == "OPEN"

        # Second poll returns no duplicate command
        poll2 = client.get(f"/api/iot/commands/pending?device_id={dev_id}", headers=dev_headers)
        assert poll2.json()["has_command"] is False

        # Device acknowledges command -> ACKNOWLEDGED; duplicate ACK rejected as 409 Replay Blocked
        ack = client.post(
            f"/api/iot/commands/{cmd_id}/ack",
            json={"device_id": dev_id, "accepted": True, "valve_state": "ON", "message": "Relay ready"},
            headers=dev_headers,
        )
        assert ack.status_code == 200, ack.text
        assert ack.json()["status"] == "ACKNOWLEDGED"

        ack_replay = client.post(
            f"/api/iot/commands/{cmd_id}/ack",
            json={"device_id": dev_id, "accepted": True, "valve_state": "ON"},
            headers=dev_headers,
        )
        assert ack_replay.status_code == 409

        # Device reports RUNNING and COMPLETED (with mocked Web Push & Resend)
        with (
            patch("app.services.webpush_service._default_webpush_sender", MagicMock()),
            patch("app.services.email_service.post_resend_email", return_value=SimpleNamespace(status_code=200, json=lambda: {"id": "re_1"})),
        ):
            run_resp = client.post(
                "/api/iot/commands/report",
                json={"device_id": dev_id, "command_id": cmd_id, "event": "RUNNING", "valve_state": "ON", "source": "wokwi"},
                headers=dev_headers,
            )
            assert run_resp.status_code == 200, run_resp.text
            assert run_resp.json()["status"] == "RUNNING"

            done_resp = client.post(
                "/api/iot/commands/report",
                json={
                    "device_id": dev_id,
                    "command_id": cmd_id,
                    "event": "COMPLETED",
                    "valve_state": "OFF",
                    "actual_duration_seconds": 900,
                    "source": "wokwi",
                    "message": "Cycle finished",
                },
                headers=dev_headers,
            )
            assert done_resp.status_code == 200, done_resp.text
            assert done_resp.json()["status"] == "COMPLETED"
            assert done_resp.json()["actual_duration_seconds"] == 900

        # Post-terminal replay rejected 409
        replay_done = client.post(
            "/api/iot/commands/report",
            json={"device_id": dev_id, "command_id": cmd_id, "event": "COMPLETED", "valve_state": "OFF"},
            headers=dev_headers,
        )
        assert replay_done.status_code == 409

        # Verify Hindi completion alert, simulated IgnitionHistory, and Monitoring counters
        db = SessionLocal()
        try:
            alerts = db.query(Alert).filter(Alert.farmer_id == farmer_id, Alert.alert_type == "valve_completed").all()
            assert len(alerts) == 1
            assert any("\u0900" <= ch <= "\u097f" for ch in alerts[0].title)
            hist = db.query(IrrigationHistory).filter(IrrigationHistory.field_id == fld_id).all()
            assert len(hist) == 1
            assert hist[0].mode == "simulation" and hist[0].hardware_connected is False
        finally:
            db.close()

        mon = client.get("/api/alerts/monitor/status", headers=headers)
        assert mon.status_code == 200
        mdata = mon.json()
        assert mdata["valve_commands_sent"] == 1
        assert mdata["valve_commands_acknowledged"] == 1
        assert mdata["valve_commands_completed"] == 1
    finally:
        _cleanup_farmer(farmer_id)


def test_safety_validation_gates_and_automation_default_off():
    """Tests 5, 10, 11, 12, 13, 14, 15: Offline, max duration, stale sensor, rain, conflict, automation opt-in, confirm."""
    client = TestClient(app)
    farmer_id, headers = _register_farmer(client, "safety", lang="kn")
    try:
        ok_fld, ok_dev, _ = _seed_field_with_device(farmer_id, moisture=28.0, max_duration_mins=30)
        stale_fld, _, _ = _seed_field_with_device(farmer_id, moisture=28.0, age_hours=8.0)
        offline_fld, off_dev, off_key = _seed_field_with_device(farmer_id, moisture=28.0, sensor_status="Offline")
        rain_fld, _, _ = _seed_field_with_device(farmer_id, moisture=28.0, rain_prob=80.0, precip_mm=12.0)

        # 14. Automation disabled by default
        ov = client.get("/api/irrigation/valve/overview", headers=headers).json()
        ok_summary = next(f for f in ov["fields"] if f["field_id"] == ok_fld)
        assert ok_summary["automation_enabled"] is False

        # Automatic command blocked while disabled
        auto_blocked = client.post(
            "/api/irrigation/valve/commands",
            json={"field_id": ok_fld, "command_type": "OPEN", "duration_minutes": 10, "confirmed": True, "trigger_mode": "automatic"},
            headers=headers,
        )
        assert auto_blocked.status_code == 400

        # 15. Manual activation without confirmation blocked
        unconf = client.post(
            "/api/irrigation/valve/commands",
            json={"field_id": ok_fld, "command_type": "OPEN", "duration_minutes": 10, "confirmed": False, "trigger_mode": "manual"},
            headers=headers,
        )
        assert unconf.status_code == 400

        # 10. Max duration enforced
        over_dur = client.post(
            "/api/irrigation/valve/commands",
            json={"field_id": ok_fld, "command_type": "OPEN", "duration_minutes": 45, "confirmed": True},
            headers=headers,
        )
        assert over_dur.status_code == 400

        # 11. Stale sensor (>6h) rejected
        stale_res = client.post(
            "/api/irrigation/valve/commands",
            json={"field_id": stale_fld, "command_type": "OPEN", "duration_minutes": 10, "confirmed": True},
            headers=headers,
        )
        assert stale_res.status_code == 400

        # 5. Offline device rejected both for farmer and device poll
        off_res = client.post(
            "/api/irrigation/valve/commands",
            json={"field_id": offline_fld, "command_type": "OPEN", "duration_minutes": 10, "confirmed": True},
            headers=headers,
        )
        assert off_res.status_code == 400
        assert client.get(f"/api/iot/commands/pending?device_id={off_dev}", headers={"X-Device-Key": off_key}).status_code == 403

        # 12. Rain deferral rejected
        rain_res = client.post(
            "/api/irrigation/valve/commands",
            json={"field_id": rain_fld, "command_type": "OPEN", "duration_minutes": 10, "confirmed": True},
            headers=headers,
        )
        assert rain_res.status_code == 400

        # 13. Conflicting active command rejected
        first_open = client.post(
            "/api/irrigation/valve/commands",
            json={"field_id": ok_fld, "command_type": "OPEN", "duration_minutes": 15, "confirmed": True},
            headers=headers,
        )
        assert first_open.status_code == 201
        conflict_open = client.post(
            "/api/irrigation/valve/commands",
            json={"field_id": ok_fld, "command_type": "OPEN", "duration_minutes": 10, "confirmed": True},
            headers=headers,
        )
        assert conflict_open.status_code == 400

        # Explicit opt-in automation toggle works
        cfg = client.patch(
            f"/api/irrigation/fields/{ok_fld}/automation",
            json={"automation_enabled": True, "max_irrigation_duration_minutes": 40, "max_water_volume_liters": 5000.0},
            headers=headers,
        )
        assert cfg.status_code == 200
        assert cfg.json()["automation_enabled"] is True
        assert cfg.json()["max_irrigation_duration_minutes"] == 40
    finally:
        _cleanup_farmer(farmer_id)


def test_isolation_emergency_stop_and_timeout_failsafe():
    """Tests 2, 8, 9, 16: Cross-farmer & device isolation, Emergency Stop override, timeout fail-safe OFF & dedup."""
    client = TestClient(app)
    farmer_a, headers_a = _register_farmer(client, "isoA", lang="kn")
    farmer_b, headers_b = _register_farmer(client, "isoB", lang="en")
    try:
        fld_a, dev_a, key_a = _seed_field_with_device(farmer_a, moisture=25.0)
        fld_b, dev_b, key_b = _seed_field_with_device(farmer_b, moisture=25.0)

        # Farmer A queues OPEN command
        c1 = client.post(
            "/api/irrigation/valve/commands",
            json={"field_id": fld_a, "command_type": "OPEN", "duration_minutes": 15, "confirmed": True},
            headers=headers_a,
        )
        assert c1.status_code == 201
        cmd_a = c1.json()["command_id"]

        # 2. Cross-farmer & cross-device isolation
        assert client.get(f"/api/irrigation/valve/overview?field_id={fld_a}", headers=headers_b).status_code == 403
        assert client.post(
            "/api/irrigation/valve/emergency-stop",
            json={"field_id": fld_a},
            headers=headers_b,
        ).status_code == 403
        assert client.post(
            f"/api/iot/commands/{cmd_a}/ack",
            json={"device_id": dev_b, "accepted": True, "valve_state": "ON"},
            headers={"X-Device-Key": key_b},
        ).status_code == 403

        # 9. Emergency Stop overrides active command and creates Kannada alert
        with (
            patch("app.services.webpush_service._default_webpush_sender", MagicMock()),
            patch("app.services.email_service.post_resend_email", return_value=SimpleNamespace(status_code=200, json=lambda: {"id": "re_e"})),
        ):
            estop = client.post(
                "/api/irrigation/valve/emergency-stop",
                json={"field_id": fld_a, "reason": "Pipe burst check"},
                headers=headers_a,
            )
        assert estop.status_code == 200, estop.text

        db = SessionLocal()
        try:
            orig = db.query(ValveCommandRecord).filter(ValveCommandRecord.command_id == cmd_a).first()
            assert orig.status == "EMERGENCY_STOPPED"
            kn_alerts = db.query(Alert).filter(Alert.farmer_id == farmer_a, Alert.alert_type == "valve_emergency_stop").all()
            assert len(kn_alerts) == 1
            assert any("\u0c80" <= ch <= "\u0cff" for ch in kn_alerts[0].title)
        finally:
            db.close()

        # 8. Automatic fail-safe timeout on Farmer B command when expires_at is past
        c2 = client.post(
            "/api/irrigation/valve/commands",
            json={"field_id": fld_b, "command_type": "OPEN", "duration_minutes": 10, "confirmed": True},
            headers=headers_b,
        )
        assert c2.status_code == 201
        cmd_b = c2.json()["command_id"]

        db = SessionLocal()
        try:
            rec = db.query(ValveCommandRecord).filter(ValveCommandRecord.command_id == cmd_b).first()
            rec.status = "RUNNING"
            rec.started_at = datetime.now(timezone.utc) - timedelta(minutes=25)
            rec.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
            dev = db.query(Sensor).filter(Sensor.sensor_id == dev_b).first()
            dev.valve_state = "ON"
            db.commit()

            with (
                patch("app.services.webpush_service._default_webpush_sender", MagicMock()),
                patch("app.services.email_service.post_resend_email", return_value=SimpleNamespace(status_code=200, json=lambda: {"id": "re_t"})),
            ):
                timed_out = reconcile_expired_valve_commands(db, farmer_id=farmer_b, field_id=fld_b)
                # Running reconciliation again does not create duplicate timeout alerts
                timed_out_2 = reconcile_expired_valve_commands(db, farmer_id=farmer_b, field_id=fld_b)

            assert timed_out == 1
            assert timed_out_2 == 0
            db.refresh(rec)
            db.refresh(dev)
            assert rec.status == "TIMEOUT"
            assert dev.valve_state == "OFF"
            t_alerts = db.query(Alert).filter(Alert.farmer_id == farmer_b, Alert.alert_type == "valve_timeout").all()
            assert len(t_alerts) == 1
        finally:
            db.close()
    finally:
        _cleanup_farmer(farmer_a)
        _cleanup_farmer(farmer_b)
