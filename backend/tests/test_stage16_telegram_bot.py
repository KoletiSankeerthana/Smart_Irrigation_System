"""Stage 16 Tests: Telegram Bot Integration for KrishiJal Farmer Notifications.

Covers all 14 Phase 9 security & reliability scenarios with mocked Telegram Bot API:
1. Successful Telegram deep-link account linking (/start <token>).
2. Invalid and expired linking tokens rejected.
3. Reused linking tokens rejected (replay protection).
4. Unauthorized webhook requests rejected (X-Telegram-Bot-Api-Secret-Token 403).
5. Farmer data isolation & chat uniqueness enforcement.
6. Telegram API failures + secret redaction (never exposes bot token).
7. Telegram rate limiting (429 Retry-After backoff & retry).
8. Duplicate notification prevention via NotificationDelivery.
9. Unlinked account notification & test rejection.
10. Granular category & global Telegram notification preferences.
11. Unlinking (/unlink & API disconnect) and safe reconnection.
12. Multilingual messages & commands (English, Hindi, Kannada).
13. Protected bot command authorization (/status, /alerts, /schedule, /unlink, /help).
14. Background worker AlertMonitorWorker integration & System Monitoring stats.
"""
from datetime import datetime, timedelta, timezone
import random
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import uuid

from fastapi.testclient import TestClient

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models.alert import Alert, MonitorFarmerCycleSummary
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import IrrigationScheduleRecord
from app.models.notification import NotificationDelivery, TelegramLinkToken
from app.models.sensor import Sensor, SensorReading
from app.services.alert_monitor import AlertMonitorWorker
from app.services.telegram_service import (
    dispatch_telegram_for_alerts,
    hash_link_token,
)


def _register_farmer(client: TestClient, tag: str, lang: str = "en"):
    unique = uuid.uuid4().hex[:6]
    mobile = f"9{''.join(str(random.randint(0, 9)) for _ in range(9))}"
    res = client.post(
        "/api/auth/register",
        json={
            "farmer_name": f"Tg {tag} {unique}",
            "email": f"tg.{tag}.{unique}@example.com",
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
        db.query(TelegramLinkToken).filter(TelegramLinkToken.farmer_id == farmer_id).delete()
        db.query(MonitorFarmerCycleSummary).filter(MonitorFarmerCycleSummary.farmer_id == farmer_id).delete()
        db.query(Alert).filter(Alert.farmer_id == farmer_id).delete()
        db.query(IrrigationScheduleRecord).filter(IrrigationScheduleRecord.farmer_id == farmer_id).delete()
        f_ids = [r[0] for r in db.query(Field.field_id).filter(Field.farmer_id == farmer_id).all()]
        if f_ids:
            db.query(SensorReading).filter(SensorReading.field_id.in_(f_ids)).delete(synchronize_session=False)
            db.query(Sensor).filter(Sensor.field_id.in_(f_ids)).delete(synchronize_session=False)
        db.query(Field).filter(Field.farmer_id == farmer_id).delete()
        db.query(Farmer).filter(Farmer.farmer_id == farmer_id).delete()
        db.commit()
    finally:
        db.close()


def _tg_ok(msg_id: int = 101):
    return SimpleNamespace(status_code=200, json=lambda: {"ok": True, "result": {"message_id": msg_id}})


def _tg_settings_patch():
    return (
        patch.object(settings, "TELEGRAM_BOT_TOKEN", "999888777:TEST_SECRET_TOKEN_DO_NOT_LOG"),
        patch.object(settings, "TELEGRAM_BOT_USERNAME", "KrishiJalTestBot"),
        patch.object(settings, "TELEGRAM_WEBHOOK_SECRET", "whsec_stage16_secret"),
    )


def test_account_linking_replay_expiry_webhook_auth_and_isolation():
    """Tests 1, 2, 3, 4, 5, 11: Deep-link flow, expired/reused token rejection, webhook auth, isolation, unlink."""
    client = TestClient(app)
    farmer_a, headers_a = _register_farmer(client, "linkA", lang="en")
    farmer_b, headers_b = _register_farmer(client, "linkB", lang="en")
    try:
        p1, p2, p3 = _tg_settings_patch()
        with p1, p2, p3:
            # 4. Unauthorized webhook rejected (403)
            unauth_wh = client.post("/api/notifications/telegram/webhook", json={"message": {"text": "/help", "chat": {"id": 111}}})
            assert unauth_wh.status_code == 403
            bad_wh = client.post(
                "/api/notifications/telegram/webhook",
                json={"message": {"text": "/help", "chat": {"id": 111}}},
                headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
            )
            assert bad_wh.status_code == 403

            # 1. Connect generates cryptographic single-use deep link
            assert client.get("/api/notifications/telegram/preferences").status_code == 401
            conn = client.post("/api/notifications/telegram/connect", headers=headers_a)
            assert conn.status_code == 200, conn.text
            deep_url = conn.json()["deep_link_url"]
            assert deep_url.startswith("https://t.me/KrishiJalTestBot?start=")
            raw_token = deep_url.split("?start=", 1)[1]
            assert len(raw_token) >= 32
            assert settings.TELEGRAM_BOT_TOKEN not in conn.text

            wh_headers = {"X-Telegram-Bot-Api-Secret-Token": "whsec_stage16_secret"}
            chat_id = f"700{random.randint(10000, 99999)}"
            with patch("app.services.telegram_service.post_telegram_api", return_value=_tg_ok(201)) as tg_mock:
                start_res = client.post(
                    "/api/notifications/telegram/webhook",
                    json={"message": {"chat": {"id": chat_id}, "from": {"username": "ravi_k"}, "text": f"/start {raw_token}"}},
                    headers=wh_headers,
                )
            assert start_res.status_code == 200, start_res.text
            assert start_res.json()["action"] == "linked"
            assert tg_mock.called

            prefs = client.get("/api/notifications/telegram/preferences", headers=headers_a).json()
            assert prefs["linked"] is True
            assert prefs["telegram_notifications_enabled"] is True
            assert prefs["masked_chat_id"].endswith(chat_id[-4:])

            # 3. Replay attack with consumed token rejected
            with patch("app.services.telegram_service.post_telegram_api", return_value=_tg_ok(202)):
                replay = client.post(
                    "/api/notifications/telegram/webhook",
                    json={"message": {"chat": {"id": chat_id}, "text": f"/start {raw_token}"}},
                    headers=wh_headers,
                )
            assert replay.json()["action"] == "link_rejected"

            # 5. Prevent binding same chat_id to Farmer B while linked to Farmer A
            conn_b = client.post("/api/notifications/telegram/connect", headers=headers_b)
            tok_b = conn_b.json()["deep_link_url"].split("?start=", 1)[1]
            with patch("app.services.telegram_service.post_telegram_api", return_value=_tg_ok(203)):
                conflict = client.post(
                    "/api/notifications/telegram/webhook",
                    json={"message": {"chat": {"id": chat_id}, "text": f"/start {tok_b}"}},
                    headers=wh_headers,
                )
            assert conflict.json()["action"] == "link_rejected"

            # 2. Invalid and expired tokens rejected
            with patch("app.services.telegram_service.post_telegram_api", return_value=_tg_ok(204)):
                invalid = client.post(
                    "/api/notifications/telegram/webhook",
                    json={"message": {"chat": {"id": "9999911"}, "text": "/start bad_guess_token"}},
                    headers=wh_headers,
                )
            assert invalid.json()["action"] == "link_rejected"

            conn_b2 = client.post("/api/notifications/telegram/connect", headers=headers_b)
            tok_b2 = conn_b2.json()["deep_link_url"].split("?start=", 1)[1]
            db = SessionLocal()
            try:
                trow = db.query(TelegramLinkToken).filter(TelegramLinkToken.token_hash == hash_link_token(tok_b2)).first()
                trow.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
                db.commit()
            finally:
                db.close()
            with patch("app.services.telegram_service.post_telegram_api", return_value=_tg_ok(205)):
                exp_res = client.post(
                    "/api/notifications/telegram/webhook",
                    json={"message": {"chat": {"id": "9999912"}, "text": f"/start {tok_b2}"}},
                    headers=wh_headers,
                )
            assert exp_res.json()["action"] == "link_rejected"

            # 11. Unlink via webhook /unlink -> reconnect cleanly
            with patch("app.services.telegram_service.post_telegram_api", return_value=_tg_ok(206)):
                unlk = client.post(
                    "/api/notifications/telegram/webhook",
                    json={"message": {"chat": {"id": chat_id}, "text": "/unlink"}},
                    headers=wh_headers,
                )
            assert unlk.json()["action"] == "unlinked"
            assert client.get("/api/notifications/telegram/preferences", headers=headers_a).json()["linked"] is False

            conn_a2 = client.post("/api/notifications/telegram/connect", headers=headers_a)
            tok_a2 = conn_a2.json()["deep_link_url"].split("?start=", 1)[1]
            with patch("app.services.telegram_service.post_telegram_api", return_value=_tg_ok(207)):
                reconn = client.post(
                    "/api/notifications/telegram/webhook",
                    json={"message": {"chat": {"id": chat_id}, "text": f"/start {tok_a2}"}},
                    headers=wh_headers,
                )
            assert reconn.json()["action"] == "linked"

            # Disconnect endpoint also clears link cleanly
            disc = client.post("/api/notifications/telegram/disconnect", headers=headers_a)
            assert disc.status_code == 200
            assert disc.json()["linked"] is False
    finally:
        _cleanup_farmer(farmer_a)
        _cleanup_farmer(farmer_b)


def test_bot_commands_authorization_and_farmer_isolation_multilingual():
    """Tests 5, 12, 13: /status, /alerts, /schedule, /help, unknown command strictly isolated per farmer & localized."""
    client = TestClient(app)
    farmer_a, _ = _register_farmer(client, "cmdA", lang="hi")
    farmer_b, _ = _register_farmer(client, "cmdB", lang="kn")
    try:
        p1, p2, p3 = _tg_settings_patch()
        with p1, p2, p3:
            db = SessionLocal()
            try:
                now = datetime.now(timezone.utc)
                chat_a = f"810{random.randint(1000, 9999)}"
                fa = db.query(Farmer).filter(Farmer.farmer_id == farmer_a).first()
                fa.telegram_chat_id = chat_a
                fa.telegram_notifications_enabled = True
                fld_a = f"fld-{uuid.uuid4().hex[:8]}"
                fld_b = f"fld-{uuid.uuid4().hex[:8]}"
                db.add(Field(field_id=fld_a, farmer_id=farmer_a, field_name="Hindi Wheat Field", crop_type="Wheat", growth_stage="Vegetative", soil_type="Loam", area_acres=2.0, location="Dharwad", state="Karnataka", district="Dharwad", created_at=now))
                db.add(Field(field_id=fld_b, farmer_id=farmer_b, field_name="Secret Farmer B Field", crop_type="Rice", growth_stage="Vegetative", soil_type="Clay", area_acres=3.0, location="Mysuru", state="Karnataka", district="Mysuru", created_at=now))
                db.add(Alert(id=f"alt-{uuid.uuid4().hex[:8]}", dedup_key=f"dk-{uuid.uuid4().hex[:6]}", farmer_id=farmer_a, field_id=fld_a, field_name="Hindi Wheat Field", alert_type="low_moisture", category="low_moisture", severity="critical", source="rule", title="Low Moisture Hindi", message="Soil moisture low", status="active", created_at=now, updated_at=now))
                db.add(IrrigationScheduleRecord(farmer_id=farmer_a, field_id=fld_a, field_name="Hindi Wheat Field", crop_type="Wheat", scheduled_date=now.strftime("%Y-%m-%d"), time_slot="06:00 AM", recommended_start_time="06:00 AM", duration_minutes=20, status="scheduled", action="SCHEDULED_TODAY", recommended_volume_liters=2500.0, explanation="Irrigate", created_at=now, updated_at=now))
                db.commit()
            finally:
                db.close()

            wh_headers = {"X-Telegram-Bot-Api-Secret-Token": "whsec_stage16_secret"}
            with patch("app.services.telegram_service.post_telegram_api", return_value=_tg_ok(301)):
                # Unlinked chat rejected for protected commands
                unlk_status = client.post("/api/notifications/telegram/webhook", json={"message": {"chat": {"id": "99001122"}, "text": "/status"}}, headers=wh_headers)
                assert unlk_status.json()["action"] == "unlinked_rejected"

                # /help works cleanly
                hlp = client.post("/api/notifications/telegram/webhook", json={"message": {"chat": {"id": chat_a}, "text": "/help"}}, headers=wh_headers)
                assert hlp.json()["action"] == "help" and any("\u0900" <= c <= "\u097f" for c in hlp.json()["reply"])

                # /status shows Farmer A only (never Farmer B)
                st = client.post("/api/notifications/telegram/webhook", json={"message": {"chat": {"id": chat_a}, "text": "/status"}}, headers=wh_headers)
                assert "Hindi Wheat Field" in st.json()["reply"]
                assert "Secret Farmer B Field" not in st.json()["reply"]

                # /alerts & /schedule & unknown command
                al = client.post("/api/notifications/telegram/webhook", json={"message": {"chat": {"id": chat_a}, "text": "/alerts"}}, headers=wh_headers)
                assert "Low Moisture Hindi" in al.json()["reply"]

                sc = client.post("/api/notifications/telegram/webhook", json={"message": {"chat": {"id": chat_a}, "text": "/schedule"}}, headers=wh_headers)
                assert "Hindi Wheat Field" in sc.json()["reply"]

                uk = client.post("/api/notifications/telegram/webhook", json={"message": {"chat": {"id": chat_a}, "text": "/foobar"}}, headers=wh_headers)
                assert uk.json()["action"] == "unknown_command"
    finally:
        _cleanup_farmer(farmer_a)
        _cleanup_farmer(farmer_b)


def test_failures_rate_limit_dedup_preferences_and_background_worker():
    """Tests 6, 7, 8, 9, 10, 12 (KN), 14: Failures/token redaction, 429 retry, dedup, prefs, worker + monitor."""
    client = TestClient(app)
    farmer_id, headers = _register_farmer(client, "ops", lang="kn")
    try:
        p1, p2, p3 = _tg_settings_patch()
        with p1, p2, p3:
            # 9. Unlinked farmer cannot trigger test message
            assert client.post("/api/notifications/telegram/test", headers=headers).status_code == 400

            db = SessionLocal()
            try:
                now = datetime.now(timezone.utc)
                fld_id = f"fld-{uuid.uuid4().hex[:8]}"
                sns_id = f"SNS_{uuid.uuid4().hex[:6]}"
                farmer = db.query(Farmer).filter(Farmer.farmer_id == farmer_id).first()
                farmer.telegram_chat_id = f"820{random.randint(1000, 9999)}"
                farmer.telegram_notifications_enabled = True
                db.add(Field(field_id=fld_id, farmer_id=farmer_id, field_name="Kannada Rice Plot", crop_type="Rice", growth_stage="Vegetative", soil_type="Clay", area_acres=2.0, location="Dharwad", state="Karnataka", district="Dharwad", created_at=now))
                db.add(Sensor(sensor_id=sns_id, field_id=fld_id, device_name="Probe 1", sensor_type="soil_moisture", sensor_status="Online", last_heartbeat=now))
                db.add(SensorReading(reading_id=f"rd-{uuid.uuid4().hex[:8]}", sensor_id=sns_id, field_id=fld_id, soil_moisture=22.0, is_simulated=True, source="wokwi", reading_timestamp=now))
                db.commit()
            finally:
                db.close()

            # 6. Telegram failure redacts token cleanly
            fail_resp = SimpleNamespace(
                status_code=500,
                json=lambda: {"ok": False, "description": "Error calling bot999888777:TEST_SECRET_TOKEN_DO_NOT_LOG upstream"},
            )
            with patch("app.services.telegram_service.post_telegram_api", return_value=fail_resp):
                t_fail = client.post("/api/notifications/telegram/test", headers=headers)
            assert t_fail.status_code == 200
            assert t_fail.json()["failed"] == 1
            assert "TEST_SECRET_TOKEN" not in t_fail.json()["message"]

            deliveries = client.get("/api/notifications/telegram/deliveries", headers=headers).json()["deliveries"]
            assert len(deliveries) == 1 and deliveries[0]["status"] == "failed"
            assert "TEST_SECRET_TOKEN" not in (deliveries[0]["error_message"] or "")

            # 7. Rate limit 429 retries and recovers
            rl_resp = SimpleNamespace(status_code=429, json=lambda: {"ok": False, "parameters": {"retry_after": 0.05}, "description": "Too Many Requests"})
            with patch("app.services.telegram_service.post_telegram_api", side_effect=[rl_resp, _tg_ok(401)]) as mock_rl:
                t_ok = client.post("/api/notifications/telegram/test", headers=headers)
            assert t_ok.json()["sent"] == 1
            assert mock_rl.call_count == 2

            # 10. Category preference filtering & dedup
            client.put(
                "/api/notifications/telegram/preferences",
                json={"category_preferences": {"critical_moisture": False}},
                headers=headers,
            )
            db = SessionLocal()
            try:
                farmer = db.query(Farmer).filter(Farmer.farmer_id == farmer_id).first()
                al_crit = Alert(id=f"alt-{uuid.uuid4().hex[:8]}", dedup_key=f"dk-{uuid.uuid4().hex[:6]}", farmer_id=farmer_id, field_id=fld_id, field_name="Kannada Rice Plot", alert_type="low_moisture", category="low_moisture", severity="critical", source="rule", title="Crit", message="Low", status="active", created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc))
                db.add(al_crit)
                db.commit()
                with patch("app.services.telegram_service.post_telegram_api", return_value=_tg_ok(402)) as p_skip:
                    s_skip = dispatch_telegram_for_alerts(db, farmer, [al_crit])
                assert s_skip.skipped_unlinked_or_disabled == 1 and not p_skip.called
            finally:
                db.close()

            # Re-enable critical_moisture -> test dedup + background worker + monitoring
            client.put(
                "/api/notifications/telegram/preferences",
                json={"category_preferences": {"critical_moisture": True}},
                headers=headers,
            )

            with (
                patch("app.services.telegram_service.post_telegram_api", return_value=_tg_ok(403)) as tg_worker_mock,
                patch("app.services.webpush_service._default_webpush_sender", MagicMock()),
                patch("app.services.email_service.post_resend_email", return_value=SimpleNamespace(status_code=200, json=lambda: {"id": "re_w"})),
                patch.object(AlertMonitorWorker, "_fetch_eligible_field_targets", return_value=[(fld_id, farmer_id, "Kannada Rice Plot")]),
            ):
                worker = AlertMonitorWorker(interval_seconds=60)
                c1 = worker.run_cycle()
                c2 = worker.run_cycle()

            assert c1["alerts_created"] >= 1
            assert c1["telegram_sent"] >= 1
            # Cycle 2 does NOT spam duplicate notifications
            assert c2["alerts_created"] == 0
            assert c2["telegram_sent"] == 0
            assert tg_worker_mock.called
            # Kannada localized text present in dispatched Telegram alert
            sent_payloads = [call.args[1]["text"] for call in tg_worker_mock.call_args_list]
            assert any("\u0c80" <= ch <= "\u0cff" for ptxt in sent_payloads for ch in ptxt)

            # Verify System Monitoring exposes real Telegram delivery counters
            mon = client.get("/api/alerts/monitor/status", headers=headers).json()
            assert mon["telegram_total_sent"] >= 2
            assert mon["telegram_total_failed"] >= 1
            assert mon["telegram_last_successful_at"] is not None
    finally:
        _cleanup_farmer(farmer_id)
