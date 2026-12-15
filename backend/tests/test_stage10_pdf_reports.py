"""Stage 10 Tests: Multilingual Server-Side PDF Report Generation & Security."""
from datetime import datetime, timedelta, timezone
import random
import uuid

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models.alert import Alert
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.irrigation import IrrigationHistory
from app.models.sensor import Sensor, SensorReading
from app.models.weather import WeatherData


def _register_farmer(client: TestClient, tag: str, lang: str = "en"):
    unique = uuid.uuid4().hex[:6]
    mobile = f"9{''.join(str(random.randint(0, 9)) for _ in range(9))}"
    res = client.post(
        "/api/auth/register",
        json={
            "farmer_name": f"PdfFarmer {tag} {unique}",
            "email": f"pdf.{tag}.{unique}@example.com",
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
):
    res = client.post(
        "/api/fields/",
        headers=headers,
        json={
            "farmer_id": farmer_id,
            "field_name": name,
            "location": "Sector PDF",
            "state": "Karnataka",
            "district": "Dharwad",
            "area_acres": 2.5,
            "crop_type": crop,
            "growth_stage": "Vegetative",
            "soil_type": "Loam",
            "irrigation_method": "Drip",
            "sensor_id": sensor_id,
            "sensor_type": "Capacitive Moisture Probe",
            "moisture_threshold_min": 40.0,
            "moisture_threshold_max": 75.0,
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
            db.query(WeatherData).filter(WeatherData.field_id.in_(fids)).delete(synchronize_session=False)
            db.query(SensorReading).filter(SensorReading.field_id.in_(fids)).delete(synchronize_session=False)
            db.query(Sensor).filter(Sensor.field_id.in_(fids)).delete(synchronize_session=False)
            db.query(Field).filter(Field.field_id.in_(fids)).delete(synchronize_session=False)
        db.query(Farmer).filter(Farmer.farmer_id == farmer_id).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_1_unauthorized_validation_and_field_isolation():
    client = TestClient(app)
    assert client.get("/api/reports/types").status_code == 401
    assert client.get("/api/reports/pdf?report_type=comprehensive_farmer").status_code == 401

    fid_a, hdr_a = _register_farmer(client, "isoA")
    fid_b, hdr_b = _register_farmer(client, "isoB")
    try:
        s_a = f"SEN-PDF-A-{uuid.uuid4().hex[:5].upper()}"
        s_b = f"SEN-PDF-B-{uuid.uuid4().hex[:5].upper()}"
        f_a = _create_field(client, hdr_a, fid_a, "Alpha Plot", "Rice", s_a)
        f_b = _create_field(client, hdr_b, fid_b, "Beta Secret Plot", "Cotton", s_b)

        # Supported types endpoint (Stage 10 six types preserved; Stage 17 added sustainability_analytics)
        types_res = client.get("/api/reports/types", headers=hdr_a)
        assert types_res.status_code == 200
        assert {
            "field_monitoring",
            "irrigation_history",
            "water_usage",
            "soil_moisture_analytics",
            "alert_summary",
            "comprehensive_farmer",
        }.issubset(set(types_res.json()["report_types"]))

        # Invalid report_type, invalid date format, inverted range, invalid language
        assert client.get("/api/reports/pdf?report_type=bad_type", headers=hdr_a).status_code == 400
        assert client.get("/api/reports/pdf?report_type=water_usage&start_date=not-a-date", headers=hdr_a).status_code == 400
        assert client.get(
            "/api/reports/pdf?report_type=water_usage&start_date=2026-12-10&end_date=2026-12-01",
            headers=hdr_a,
        ).status_code == 400
        assert client.get(
            "/api/reports/pdf?report_type=water_usage&language=fr",
            headers=hdr_a,
        ).status_code == 400

        # Cross-farmer field ownership check -> 403; nonexistent -> 404
        assert client.get(
            f"/api/reports/pdf?report_type=field_monitoring&field_id={f_b}",
            headers=hdr_a,
        ).status_code == 403
        assert client.get(
            "/api/reports/pdf?report_type=field_monitoring&field_id=fld-does-not-exist",
            headers=hdr_a,
        ).status_code == 404

        # Supplying forged farmer_id in query must NOT expose Farmer B data
        res_forged = client.get(
            f"/api/reports/pdf?report_type=field_monitoring&field_id={f_a}&farmer_id={fid_b}",
            headers=hdr_a,
        )
        assert res_forged.status_code == 200
        assert res_forged.content.startswith(b"%PDF-")
    finally:
        _cleanup_farmer(fid_a)
        _cleanup_farmer(fid_b)


def test_2_all_six_report_types_with_real_and_unmetered_records():
    client = TestClient(app)
    fid, hdr = _register_farmer(client, "full", lang="en")
    try:
        s_id = f"SEN-PDF-RL-{uuid.uuid4().hex[:5].upper()}"
        f_id = _create_field(client, hdr, fid, "Kaveri Paddy", "Rice", s_id)

        now = datetime.now(timezone.utc)
        db = SessionLocal()
        try:
            # Mix of actual IoT and simulated sensor readings + large row bound test
            readings = []
            for idx in range(95):
                readings.append(
                    SensorReading(
                        reading_id=f"rdg-{uuid.uuid4().hex[:10]}",
                        sensor_id=s_id,
                        field_id=f_id,
                        soil_moisture=round(35.0 + (idx % 45), 1),
                        soil_temperature=27.5,
                        air_temperature=31.0,
                        soil_ph=6.5,
                        reading_timestamp=now - timedelta(hours=idx + 1),
                        is_simulated=(idx % 2 == 1),
                    )
                )
            db.add_all(readings)

            # Mix of metered IoT irrigation and unmetered simulation (water_volume_liters=None)
            db.add_all([
                IrrigationHistory(
                    id=f"act-m-{uuid.uuid4().hex[:6]}",
                    field_id=f_id,
                    farmer_id=fid,
                    field_name="Kaveri Paddy",
                    crop_name="Rice",
                    action="start",
                    mode="physical_iot",
                    status="Completed",
                    duration_minutes=30,
                    water_volume_liters=425.5,
                    started_at=now - timedelta(days=1),
                ),
                IrrigationHistory(
                    id=f"act-u-{uuid.uuid4().hex[:6]}",
                    field_id=f_id,
                    farmer_id=fid,
                    field_name="Kaveri Paddy",
                    crop_name="Rice",
                    action="start",
                    mode="simulation",
                    status="Stopped",
                    duration_minutes=20,
                    water_volume_liters=None,
                    started_at=now - timedelta(hours=6),
                ),
            ])

            db.add(
                WeatherData(
                    field_id=f_id,
                    temperature=32.4,
                    humidity=54.0,
                    rainfall_probability=15.0,
                    expected_precipitation_mm=0.0,
                    wind_speed=9.2,
                    weather_condition="Partly Cloudy",
                    forecast_timestamp=now - timedelta(hours=1),
                    is_live=True,
                )
            )
            db.add_all([
                Alert(
                    id=f"alt-p1-{uuid.uuid4().hex[:6]}",
                    dedup_key=f"alt-low-{f_id}",
                    farmer_id=fid,
                    field_id=f_id,
                    field_name="Kaveri Paddy",
                    sensor_id=s_id,
                    alert_type="low_moisture",
                    category="low_moisture",
                    severity="critical",
                    source="rule",
                    title="Low Soil Moisture — Kaveri Paddy",
                    message="Moisture dropped below threshold.",
                    recommended_action="Start drip cycle.",
                    status="active",
                    detected_at=now - timedelta(hours=3),
                    last_detected_at=now - timedelta(hours=1),
                ),
                Alert(
                    id=f"alt-p2-{uuid.uuid4().hex[:6]}",
                    dedup_key=f"alt-res-{f_id}",
                    farmer_id=fid,
                    field_id=f_id,
                    field_name="Kaveri Paddy",
                    sensor_id=s_id,
                    alert_type="ml_irrigation_risk",
                    category="irrigation_recommendation",
                    severity="high",
                    source="ml",
                    title="ML Irrigation Advisory — Kaveri Paddy",
                    message="Model predicted irrigation need.",
                    status="resolved",
                    detected_at=now - timedelta(days=2),
                    last_detected_at=now - timedelta(days=1),
                    resolved_at=now - timedelta(days=1),
                ),
            ])
            db.commit()
        finally:
            db.close()

        all_types = [
            "field_monitoring",
            "irrigation_history",
            "water_usage",
            "soil_moisture_analytics",
            "alert_summary",
            "comprehensive_farmer",
        ]
        for rtype in all_types:
            res = client.get(
                f"/api/reports/pdf?report_type={rtype}&field_id={f_id}&start_date={(now - timedelta(days=10)).strftime('%Y-%m-%d')}&end_date={now.strftime('%Y-%m-%d')}",
                headers=hdr,
            )
            assert res.status_code == 200, f"{rtype} failed: {res.text}"
            assert res.headers["content-type"].startswith("application/pdf")
            assert f"KrishiJal_{rtype}_" in res.headers.get("content-disposition", "")
            assert res.headers.get("cache-control") == "no-store"
            assert res.content.startswith(b"%PDF-")
            assert len(res.content) > 2500
            assert b"%%EOF" in res.content[-64:]
    finally:
        _cleanup_farmer(fid)


def test_3_empty_datasets_and_multilingual_en_hi_kn_pdfs():
    client = TestClient(app)
    fid, hdr = _register_farmer(client, "empty", lang="kn")
    try:
        # Farmer with 0 fields & 0 historical rows still gets clean valid PDFs in all 3 languages
        for lang_code in ("en", "hi", "kn"):
            res = client.get(
                f"/api/reports/pdf?report_type=comprehensive_farmer&language={lang_code}",
                headers=hdr,
            )
            assert res.status_code == 200, f"{lang_code} failed: {res.text}"
            assert res.content.startswith(b"%PDF-")
            assert b"%%EOF" in res.content[-64:]
            assert len(res.content) > 1500
    finally:
        _cleanup_farmer(fid)
