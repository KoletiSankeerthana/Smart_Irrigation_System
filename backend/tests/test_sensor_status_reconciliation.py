"""Tests ensuring unified backend sensor status classification and Online + Stale + Offline = Total reconciliation."""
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


def _register_farmer(client: TestClient, tag: str):
    unique = uuid.uuid4().hex[:6]
    mobile = f"9{''.join(str(random.randint(0, 9)) for _ in range(9))}"
    res = client.post(
        "/api/auth/register",
        json={
            "farmer_name": f"SensorAudit {tag} {unique}",
            "email": f"sensoraudit.{tag}.{unique}@example.com",
            "mobile_number": mobile,
            "password": "Password@123",
            "confirm_password": "Password@123",
            "state": "Karnataka",
            "district": "Dharwad",
            "preferred_language": "en",
        },
    )
    assert res.status_code in (200, 201), res.text
    d = res.json()
    return d["farmer"]["farmer_id"], {"Authorization": f"Bearer {d['access_token']}"}


def _create_field(client: TestClient, headers: dict, farmer_id: str, name: str, sensor_id: str, sensor_status: str = "Online"):
    res = client.post(
        "/api/fields/",
        headers=headers,
        json={
            "farmer_id": farmer_id,
            "field_name": name,
            "location": "Sector Recon",
            "state": "Karnataka",
            "district": "Dharwad",
            "area_acres": 2.0,
            "crop_type": "Rice",
            "growth_stage": "Vegetative",
            "soil_type": "Clay",
            "irrigation_method": "Drip",
            "sensor_id": sensor_id,
            "sensor_type": "Capacitive Probe",
            "sensor_status": sensor_status,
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


def test_sensor_effective_status_reconciles_online_stale_offline_without_double_counting():
    with TestClient(app) as client:
        fid, hdr = _register_farmer(client, "recon")
        now = datetime.now(timezone.utc)
        s_live = f"SEN-LIVE-{uuid.uuid4().hex[:4].upper()}"
        s_stale_old = f"SEN-STALE-{uuid.uuid4().hex[:4].upper()}"
        s_stale_none = f"SEN-NONE-{uuid.uuid4().hex[:4].upper()}"
        s_offline = f"SEN-OFF-{uuid.uuid4().hex[:4].upper()}"

        try:
            fld_live = _create_field(client, hdr, fid, "Live Field", s_live, "Online")
            fld_stale = _create_field(client, hdr, fid, "Stale Field", s_stale_old, "Online")
            _create_field(client, hdr, fid, "Missing Telemetry Field", s_stale_none, "Online")
            fld_off = _create_field(client, hdr, fid, "Offline Field", s_offline, "Offline")

            # Live reading (10 mins ago) -> online
            assert client.post(
                "/api/sensors/data",
                headers=hdr,
                json={
                    "sensor_id": s_live,
                    "field_id": fld_live,
                    "soil_moisture": 61.0,
                    "reading_timestamp": (now - timedelta(minutes=10)).isoformat(),
                    "sensor_status": "Online",
                    "is_simulated": False,
                },
            ).status_code == 201

            # Stale reading (8 hours ago) on sensor marked Online -> stale (NOT online)
            assert client.post(
                "/api/sensors/data",
                headers=hdr,
                json={
                    "sensor_id": s_stale_old,
                    "field_id": fld_stale,
                    "soil_moisture": 55.0,
                    "reading_timestamp": (now - timedelta(hours=8)).isoformat(),
                    "sensor_status": "Online",
                    "is_simulated": True,
                },
            ).status_code == 201

            # Fresh reading on Offline sensor stays offline
            assert client.post(
                "/api/sensors/data",
                headers=hdr,
                json={
                    "sensor_id": s_offline,
                    "field_id": fld_off,
                    "soil_moisture": 44.0,
                    "reading_timestamp": (now - timedelta(hours=12)).isoformat(),
                    "sensor_status": "Offline",
                    "is_simulated": True,
                },
            ).status_code == 201

            res = client.get("/api/fields/", headers=hdr)
            assert res.status_code == 200, res.text
            fields_json = res.json()
            sensors = [s for f in fields_json for s in f["sensors"]]
            assert len(sensors) == 4

            by_id = {s["sensor_id"]: s for s in sensors}
            assert by_id[s_live]["effective_status"] == "online"
            assert by_id[s_live]["is_stale"] is False
            assert by_id[s_stale_old]["effective_status"] == "stale"
            assert by_id[s_stale_old]["is_stale"] is True
            assert by_id[s_stale_none]["effective_status"] == "stale"
            assert by_id[s_stale_none]["is_stale"] is True
            assert by_id[s_offline]["effective_status"] == "offline"
            assert by_id[s_offline]["is_stale"] is True

            online_count = sum(1 for s in sensors if s["effective_status"] == "online")
            stale_count = sum(1 for s in sensors if s["effective_status"] == "stale")
            offline_count = sum(1 for s in sensors if s["effective_status"] == "offline")
            assert online_count == 1
            assert stale_count == 2
            assert offline_count == 1
            assert online_count + stale_count + offline_count == len(sensors)
        finally:
            _cleanup_farmer(fid)
