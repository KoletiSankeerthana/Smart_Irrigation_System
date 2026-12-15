"""Stage 14 Tests: AI-Powered Intelligent Irrigation Schedule Optimizer.

Covers all 17 required scenarios against PostgreSQL & FastAPI:
1. Low soil moisture requiring irrigation.
2. Adequate soil moisture (not required).
3. Expected rainfall deferral.
4. Missing weather data handling.
5. Stale sensor readings (>6h).
6. Missing crop / field area / telemetry (INSUFFICIENT_DATA).
7. Different crop requirements (Rice vs Wheat).
8. Different field areas scaling water requirement.
9. Missing / unmetered historical irrigation records (actual_recorded_water_liters is None).
10. ML model unavailable fallback.
11. Invalid ML prediction handling (NaN / negative volume).
12. Duplicate schedule prevention in PostgreSQL.
13. Farmer authentication & cross-farmer data isolation.
14. Schedule lifecycle transitions: completed, postponed, cancelled.
15. English, Hindi, and Kannada localized explanations.
16. Background worker integration with AlertMonitorWorker.
17. Notification deduplication across repeated monitoring cycles (mocked Web Push & Resend).
"""
from datetime import datetime, timedelta, timezone
import math
import random
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
import uuid

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.ml.predict import predict_from_features
from app.ml.schedule_optimizer import optimize_irrigation_schedule
from app.models.alert import Alert
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import IrrigationHistory, IrrigationScheduleRecord
from app.models.notification import NotificationDelivery, PushSubscription
from app.models.sensor import Sensor, SensorReading
from app.models.weather import WeatherData
from app.services.alert_monitor import AlertMonitorWorker


def _register_farmer(client: TestClient, tag: str, lang: str = "en"):
    unique = uuid.uuid4().hex[:6]
    mobile = f"9{''.join(str(random.randint(0, 9)) for _ in range(9))}"
    res = client.post(
        "/api/auth/register",
        json={
            "farmer_name": f"Sched {tag} {unique}",
            "email": f"sched.{tag}.{unique}@example.com",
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


def _seed_field(
    farmer_id: str,
    crop: str = "Wheat",
    area_acres: float = 2.5,
    soil_type: str = "Loam",
    min_thr: float = None,
    max_thr: float = None,
    moisture: float = 28.0,
    age_hours: float = 0.2,
    weather_rain_prob: float = 10.0,
    weather_precip_mm: float = 0.0,
    with_weather: bool = True,
    with_sensor_reading: bool = True,
) -> str:
    db = SessionLocal()
    try:
        field_id = f"fld-{uuid.uuid4().hex[:8]}"
        sensor_id = f"sns-{uuid.uuid4().hex[:8]}"
        now = datetime.now(timezone.utc)
        db.add(
            Field(
                field_id=field_id,
                farmer_id=farmer_id,
                field_name=f"{crop or 'Plot'} {field_id[-4:]}",
                crop_type=crop,
                growth_stage="Vegetative",
                soil_type=soil_type,
                area_acres=area_acres,
                irrigation_type="Drip",
                location="Dharwad",
                state="Karnataka",
                district="Dharwad",
                moisture_threshold_min=min_thr,
                moisture_threshold_max=max_thr,
                created_at=now,
            )
        )
        db.add(
            Sensor(
                sensor_id=sensor_id,
                field_id=field_id,
                device_name="Moisture Probe",
                sensor_type="soil_moisture",
                sensor_status="Online",
                device_source="simulated",
                last_heartbeat=(now - timedelta(hours=age_hours)) if with_sensor_reading else None,
            )
        )
        if with_sensor_reading:
            db.add(
                SensorReading(
                    reading_id=f"rd-{uuid.uuid4().hex[:8]}",
                    sensor_id=sensor_id,
                    field_id=field_id,
                    soil_moisture=moisture,
                    soil_temperature=26.0,
                    air_temperature=29.0,
                    humidity=55.0,
                    soil_ph=6.7,
                    is_simulated=True,
                    source="wokwi",
                    reading_timestamp=now - timedelta(hours=age_hours),
                )
            )
        if with_weather:
            db.add(
                WeatherData(
                    weather_id=f"wt-{uuid.uuid4().hex[:8]}",
                    field_id=field_id,
                    temperature=29.0,
                    humidity=55.0,
                    rainfall_probability=weather_rain_prob,
                    expected_precipitation_mm=weather_precip_mm,
                    wind_speed=10.0,
                    weather_condition="Clear" if weather_rain_prob < 40 else "Rain Expected",
                    et0_mm=4.5,
                    provider="open-meteo",
                    is_live=True,
                    forecast_timestamp=now,
                )
            )
        db.commit()
        return field_id
    finally:
        db.close()


def test_low_moisture_adequate_moisture_and_rain_deferral():
    """Tests 1, 2, 3, and 9: Low moisture schedule, adequate moisture, rain deferral, and unmetered history."""
    client = TestClient(app)
    farmer_id, headers = _register_farmer(client, "core")
    try:
        low_fld = _seed_field(farmer_id, crop="Wheat", min_thr=38.0, max_thr=65.0, moisture=26.0, weather_rain_prob=10.0)
        ok_fld = _seed_field(farmer_id, crop="Wheat", min_thr=38.0, max_thr=65.0, moisture=52.0, weather_rain_prob=5.0)
        rain_fld = _seed_field(farmer_id, crop="Wheat", min_thr=38.0, max_thr=65.0, moisture=27.0, weather_rain_prob=85.0, weather_precip_mm=14.0)

        with patch("app.services.weather_service.WeatherService.ensure_fresh_weather_for_field", new=AsyncMock()):
            resp = client.post("/api/irrigation/schedules/optimize", json={"force_refresh": True}, headers=headers)
        assert resp.status_code == 200, resp.text
        items = {s["field_id"]: s for s in resp.json()["schedules"]}

        # 1. Low soil moisture requires irrigation
        low_s = items[low_fld]
        assert low_s["irrigation_required"] is True
        assert low_s["status"] == "scheduled"
        assert low_s["status_indicator"] == "irrigation_required"
        assert low_s["recommended_volume_liters"] > 0
        assert low_s["estimated_requirement_liters"] > 0
        # 9. Missing irrigation history -> actual_recorded_water_liters stays None (not fabricated)
        assert low_s["actual_recorded_water_liters"] is None

        # 2. Adequate soil moisture
        ok_s = items[ok_fld]
        assert ok_s["irrigation_required"] is False
        assert ok_s["status"] == "not_required"
        assert ok_s["status_indicator"] == "not_required"

        # 3. Expected rainfall defers irrigation
        rain_s = items[rain_fld]
        assert rain_s["irrigation_required"] is False
        assert rain_s["weather_deferral"] is True
        assert rain_s["status"] == "postponed"
        assert rain_s["status_indicator"] == "rainfall_expected"
        assert rain_s["water_conserved_liters"] > 0
    finally:
        _cleanup_farmer(farmer_id)


def test_missing_weather_stale_sensor_and_insufficient_data():
    """Tests 4, 5, and 6: Missing weather, stale sensor (>6h), and missing reading / missing crop."""
    client = TestClient(app)
    farmer_id, headers = _register_farmer(client, "guards")
    try:
        no_wx_fld = _seed_field(farmer_id, crop="Tomato", moisture=30.0, with_weather=False)
        stale_fld = _seed_field(farmer_id, crop="Wheat", moisture=28.0, age_hours=10.0)
        no_rd_fld = _seed_field(farmer_id, crop="Maize", with_sensor_reading=False)
        no_crop_fld = _seed_field(farmer_id, crop="", moisture=30.0, area_acres=2.0)

        with patch("app.services.weather_service.WeatherService.ensure_fresh_weather_for_field", new=AsyncMock()):
            resp = client.post("/api/irrigation/schedules/optimize", json={"force_refresh": True}, headers=headers)
        assert resp.status_code == 200, resp.text
        items = {s["field_id"]: s for s in resp.json()["schedules"]}

        # 4. Missing weather -> weather_available=False, rain_probability_pct=None, still evaluates moisture safely
        wx_s = items[no_wx_fld]
        assert wx_s["weather_available"] is False
        assert wx_s["rain_probability_pct"] is None
        assert wx_s["irrigation_required"] is True

        # 5. Stale sensor (>6h) -> VERIFY_STALE_SENSOR, does not blindly prescribe irrigation liters
        st_s = items[stale_fld]
        assert st_s["is_stale_sensor"] is True
        assert st_s["status"] == "stale_sensor"
        assert st_s["status_indicator"] == "stale_sensor"
        assert st_s["irrigation_required"] is False
        assert st_s["recommended_volume_liters"] is None

        # 6a. Missing sensor reading -> INSUFFICIENT_DATA, current_soil_moisture=None
        nr_s = items[no_rd_fld]
        assert nr_s["insufficient_data"] is True
        assert nr_s["status"] == "insufficient_data"
        assert nr_s["current_soil_moisture"] is None
        assert nr_s["recommended_volume_liters"] is None

        # 6b. Missing crop -> INSUFFICIENT_DATA
        nc_s = items[no_crop_fld]
        assert nc_s["insufficient_data"] is True
        assert nc_s["status"] == "insufficient_data"
    finally:
        _cleanup_farmer(farmer_id)


def test_different_crops_and_field_areas_scale_requirements():
    """Tests 7 & 8: Crop thresholds/Kc and field area scale agronomic water requirement cleanly."""
    client = TestClient(app)
    farmer_id, headers = _register_farmer(client, "scale")
    try:
        rice_small = _seed_field(farmer_id, crop="Rice", area_acres=1.0, soil_type="Clay", moisture=40.0)
        rice_large = _seed_field(farmer_id, crop="Rice", area_acres=4.0, soil_type="Clay", moisture=40.0)
        wheat_same = _seed_field(farmer_id, crop="Wheat", area_acres=1.0, soil_type="Clay", moisture=40.0)

        with patch("app.services.weather_service.WeatherService.ensure_fresh_weather_for_field", new=AsyncMock()):
            resp = client.post("/api/irrigation/schedules/optimize", json={"force_refresh": True}, headers=headers)
        assert resp.status_code == 200, resp.text
        items = {s["field_id"]: s for s in resp.json()["schedules"]}

        # At 40% moisture: Rice (min threshold 50%) needs irrigation; Wheat (min threshold 38%) does not
        assert items[rice_small]["irrigation_required"] is True
        assert items[wheat_same]["irrigation_required"] is False

        # Area scaling (4 acres vs 1 acre)
        est_small = items[rice_small]["estimated_requirement_liters"]
        est_large = items[rice_large]["estimated_requirement_liters"]
        assert est_small is not None and est_large is not None
        assert est_large > est_small * 3.0
    finally:
        _cleanup_farmer(farmer_id)


def test_ml_unavailable_and_invalid_ml_output_fallback():
    """Tests 10 & 11: Graceful fallback when ML models are unavailable or produce NaN/negative values."""
    # 10. Missing ML model fallback
    sample_feats = {
        "crop_type": "Wheat",
        "crop_growth_stage": "Vegetative",
        "soil_type": "Loam",
        "soil_moisture_pct": 25.0,
        "soil_temperature_c": 26.0,
        "air_temperature_c": 30.0,
        "weather_temperature_c": 30.0,
        "weather_humidity_pct": 50.0,
        "weather_rainfall_prob_pct": 5.0,
        "expected_precipitation_mm": 0.0,
        "weather_wind_speed_kmh": 10.0,
        "vapor_pressure_deficit_kpa": 1.4,
        "reference_evapotranspiration_et0_mm": 4.8,
        "crop_coefficient_kc": 0.9,
        "crop_evapotranspiration_etc_mm": 4.3,
        "min_threshold_pct": 38.0,
        "max_threshold_pct": 65.0,
        "field_area_acres": 2.0,
        "days_since_sowing": 35,
    }
    with (
        patch("app.ml.predict.get_model_pipeline", side_effect=RuntimeError("model file missing")),
        patch("app.ml.predict.get_volume_pipeline", return_value=None),
    ):
        res = predict_from_features(sample_feats)
    assert res["ml_available"] is False
    assert res["model_used"] == "AgronomicRuleEngine"
    assert res["confidence_pct"] is None
    assert res["prediction"] == 1
    assert res["recommended_volume_liters"] > 0
    assert res["fallback_reason"]

    # 11. Invalid ML prediction (NaN / negative volume) -> falls back to agronomic volume, never emits NaN
    bad_clf = MagicMock()
    bad_clf.predict.return_value = [1]
    bad_clf.predict_proba.return_value = [[float("nan"), float("nan")]]
    bad_reg = MagicMock()
    bad_reg.predict.return_value = [-9999.0]
    with (
        patch("app.ml.predict.get_model_pipeline", return_value=bad_clf),
        patch("app.ml.predict.get_volume_pipeline", return_value=bad_reg),
    ):
        res2 = predict_from_features(sample_feats)
    assert math.isfinite(res2["recommended_volume_liters"])
    assert res2["recommended_volume_liters"] > 0
    assert res2["ml_predicted_volume_liters"] is None
    assert res2["confidence_pct"] is None

    # Direct optimizer guard against NaN ML volume
    opt = optimize_irrigation_schedule([
        {
            "field_id": "fld-nan",
            "field_name": "Test Plot",
            "crop_type": "Wheat",
            "area_acres": 2.0,
            "soil_moisture_pct": 25.0,
            "requires_irrigation": True,
            "ml_available": False,
            "ml_predicted_volume_liters": float("nan"),
            "has_weather_data": False,
        }
    ])
    p = opt["plans"][0]
    assert math.isfinite(p["recommended_volume_liters"])
    assert p["recommended_volume_liters"] > 0
    assert p["ml_predicted_volume_liters"] is None


def test_duplicate_prevention_farmer_isolation_lifecycle_and_i18n():
    """Tests 12, 13, 14, and 15: Dedup in DB, cross-farmer 403 isolation, completed/postponed/cancelled, EN/HI/KN."""
    client = TestClient(app)
    farmer_a, headers_a = _register_farmer(client, "isoA", lang="hi")
    farmer_b, headers_b = _register_farmer(client, "isoB", lang="en")
    try:
        fld_a = _seed_field(farmer_a, crop="Tomato", moisture=28.0)

        with patch("app.services.weather_service.WeatherService.ensure_fresh_weather_for_field", new=AsyncMock()):
            r1 = client.post("/api/irrigation/schedules/optimize", json={"field_id": fld_a, "force_refresh": False}, headers=headers_a)
            r2 = client.post("/api/irrigation/schedules/optimize", json={"field_id": fld_a, "force_refresh": False}, headers=headers_a)
        assert r1.status_code == 200 and r2.status_code == 200
        sched_id = r1.json()["schedules"][0]["schedule_id"]
        assert r2.json()["schedules"][0]["schedule_id"] == sched_id

        # 12. Only 1 persistent row created for today
        db = SessionLocal()
        try:
            cnt = db.query(IrrigationScheduleRecord).filter(IrrigationScheduleRecord.field_id == fld_a).count()
            assert cnt == 1
        finally:
            db.close()

        # 15. Multilingual explanations (EN, HI, KN) grounded in observed moisture
        exps = r1.json()["schedules"][0]["explanations_i18n"]
        assert "28.0%" in exps["en"] and "28.0%" in exps["hi"] and "28.0%" in exps["kn"]
        assert any("\u0900" <= ch <= "\u097f" for ch in exps["hi"])
        assert any("\u0c80" <= ch <= "\u0cff" for ch in exps["kn"])

        # 13. Cross-farmer isolation checks
        assert client.get("/api/irrigation/schedules").status_code == 401
        assert client.get(f"/api/irrigation/schedules?field_id={fld_a}", headers=headers_b).status_code == 403
        assert client.get(f"/api/irrigation/schedules/field/{fld_a}", headers=headers_b).status_code == 403
        assert client.patch(
            f"/api/irrigation/schedules/{sched_id}/status",
            json={"status": "cancelled"},
            headers=headers_b,
        ).status_code == 403

        # 14. Lifecycle transitions: postponed -> completed + invalid status 400 + history filter
        bad_patch = client.patch(f"/api/irrigation/schedules/{sched_id}/status", json={"status": "invalid"}, headers=headers_a)
        assert bad_patch.status_code in (400, 422)

        post_patch = client.patch(
            f"/api/irrigation/schedules/{sched_id}/status",
            json={"status": "postponed", "reason": "Checking canal supply"},
            headers=headers_a,
        )
        assert post_patch.status_code == 200, post_patch.text
        assert post_patch.json()["status"] == "postponed"
        assert post_patch.json()["postponed_until"] is not None

        comp_patch = client.patch(
            f"/api/irrigation/schedules/{sched_id}/status",
            json={"status": "completed", "reason": "Irrigated manually"},
            headers=headers_a,
        )
        assert comp_patch.status_code == 200, comp_patch.text
        assert comp_patch.json()["status"] == "completed"
        assert comp_patch.json()["completed_at"] is not None

        hist = client.get("/api/irrigation/schedules?view=history", headers=headers_a)
        assert hist.status_code == 200
        assert any(s["schedule_id"] == sched_id and s["status"] == "completed" for s in hist.json()["schedules"])

        # Cancellation on second field
        fld_a2 = _seed_field(farmer_a, crop="Rice", moisture=32.0)
        with patch("app.services.weather_service.WeatherService.ensure_fresh_weather_for_field", new=AsyncMock()):
            opt2 = client.post("/api/irrigation/schedules/optimize", json={"field_id": fld_a2}, headers=headers_a)
        sid2 = opt2.json()["schedules"][0]["schedule_id"]
        canc = client.patch(f"/api/irrigation/schedules/{sid2}/status", json={"status": "cancelled"}, headers=headers_a)
        assert canc.status_code == 200
        assert canc.json()["status"] == "cancelled"
        assert canc.json()["cancelled_at"] is not None
    finally:
        _cleanup_farmer(farmer_a)
        _cleanup_farmer(farmer_b)


def test_background_worker_sync_and_notification_deduplication():
    """Tests 16 & 17: AlertMonitorWorker evaluates schedules, raises urgent alert once, deduplicates notifications."""
    client = TestClient(app)
    farmer_id, _ = _register_farmer(client, "bgsched")
    try:
        # Critical low moisture: 20% for Rice (min threshold 50%, deficit 30% => CRITICAL urgency)
        fld_id = _seed_field(farmer_id, crop="Rice", moisture=20.0, weather_rain_prob=5.0)
        db = SessionLocal()
        try:
            db.add(
                PushSubscription(
                    id=f"ps-{uuid.uuid4().hex[:8]}",
                    farmer_id=farmer_id,
                    endpoint=f"https://push.example.test/{uuid.uuid4().hex}",
                    p256dh="B" * 24,
                    auth="A" * 16,
                    is_active=True,
                )
            )
            db.commit()
        finally:
            db.close()

        push_mock = MagicMock()
        with (
            patch("app.services.webpush_service._default_webpush_sender", push_mock),
            patch("app.services.email_service.post_resend_email") as resend_mock,
            patch.object(AlertMonitorWorker, "_fetch_eligible_field_targets", return_value=[(fld_id, farmer_id, "Rice Plot")]),
        ):
            resend_mock.return_value = SimpleNamespace(status_code=200, json=lambda: {"id": "re_test_1"})
            worker = AlertMonitorWorker(interval_seconds=60)
            cycle1 = worker.run_cycle()
            cycle2 = worker.run_cycle()

        assert cycle1["fields_checked"] == 1
        assert cycle1["alerts_created"] >= 1
        assert cycle2["alerts_created"] == 0

        db = SessionLocal()
        try:
            scheds = db.query(IrrigationScheduleRecord).filter(IrrigationScheduleRecord.field_id == fld_id).all()
            assert len(scheds) == 1
            assert scheds[0].status == "scheduled"
            sched_alerts = (
                db.query(Alert)
                .filter(Alert.field_id == fld_id, Alert.alert_type == "urgent_irrigation_schedule")
                .all()
            )
            assert len(sched_alerts) == 1
            # Deduplicated push delivery: 1 delivery record per alert even across 2 worker cycles
            deliveries = (
                db.query(NotificationDelivery)
                .filter(
                    NotificationDelivery.farmer_id == farmer_id,
                    NotificationDelivery.alert_id == sched_alerts[0].id,
                    NotificationDelivery.channel == "web_push",
                )
                .all()
            )
            assert len(deliveries) <= 1
        finally:
            db.close()
    finally:
        _cleanup_farmer(farmer_id)
