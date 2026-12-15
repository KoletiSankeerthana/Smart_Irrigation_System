"""Stage 12 Tests: ESP32/Wokwi IoT Device Registration, Field Mapping, Secure Ingestion, Validation & Isolation."""
from datetime import datetime, timedelta, timezone
import json
import os
import random
import uuid
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models.alert import Alert
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.notification import NotificationDelivery
from app.models.sensor import Sensor, SensorReading


def _register_farmer(client: TestClient, tag: str):
    unique = uuid.uuid4().hex[:6]
    mobile = f"9{''.join(str(random.randint(0, 9)) for _ in range(9))}"
    email = f"iot.{tag}.{unique}@example.com"
    res = client.post(
        "/api/auth/register",
        json={
            "farmer_name": f"IoT Farmer {tag} {unique}",
            "email": email,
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


def _create_field(client: TestClient, headers: dict, name: str, min_t: float = 40.0, max_t: float = 75.0) -> str:
    res = client.post(
        "/api/fields/",
        headers=headers,
        json={
            "field_name": name,
            "location": "Block A",
            "state": "Karnataka",
            "district": "Dharwad",
            "area_acres": 2.5,
            "soil_type": "Clay Loam",
            "crop_type": "Rice",
            "growth_stage": "Vegetative",
            "moisture_threshold_min": min_t,
            "moisture_threshold_max": max_t,
        },
    )
    assert res.status_code in (200, 201), res.text
    return res.json()["field_id"]


def _cleanup_farmers(farmer_ids: list[str]) -> None:
    db = SessionLocal()
    try:
        for fid in farmer_ids:
            db.query(NotificationDelivery).filter(NotificationDelivery.farmer_id == fid).delete(synchronize_session=False)
            db.query(Alert).filter(Alert.farmer_id == fid).delete(synchronize_session=False)
            field_ids = [f.field_id for f in db.query(Field).filter(Field.farmer_id == fid).all()]
            if field_ids:
                db.query(SensorReading).filter(SensorReading.field_id.in_(field_ids)).delete(synchronize_session=False)
                db.query(Sensor).filter(Sensor.field_id.in_(field_ids)).delete(synchronize_session=False)
            db.query(Field).filter(Field.farmer_id == fid).delete(synchronize_session=False)
            db.query(Farmer).filter(Farmer.farmer_id == fid).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_stage12_device_registration_mapping_key_rotation_and_isolation():
    with TestClient(app) as client:
        f1_id, h1 = _register_farmer(client, "dev1")
        f2_id, h2 = _register_farmer(client, "dev2")
        try:
            fld1 = _create_field(client, h1, "Paddy Zone 1")
            fld1_b = _create_field(client, h1, "Paddy Zone 2")
            fld2 = _create_field(client, h2, "Farmer2 Wheat")
            dev_id = f"ESP32_KJ_{uuid.uuid4().hex[:6].upper()}"

            # Unauthenticated registration denied
            assert (
                client.post(
                    "/api/iot/devices",
                    json={"device_id": dev_id, "device_name": "Probe", "field_id": fld1},
                ).status_code
                == 401
            )

            # Farmer 2 cannot register device onto Farmer 1's field
            assert (
                client.post(
                    "/api/iot/devices",
                    headers=h2,
                    json={"device_id": dev_id, "device_name": "Hijack Probe", "field_id": fld1},
                ).status_code
                == 403
            )

            # Farmer 1 registers device onto owned field
            reg = client.post(
                "/api/iot/devices",
                headers=h1,
                json={
                    "device_id": dev_id.lower(),
                    "device_name": "Wokwi ESP32 Soil Node",
                    "field_id": fld1,
                    "device_source": "wokwi",
                },
            )
            assert reg.status_code == 201, reg.text
            prov = reg.json()
            assert prov["device"]["device_id"] == dev_id
            assert prov["device"]["field_id"] == fld1
            assert prov["device"]["device_source"] == "wokwi"
            assert prov["device"]["has_device_key"] is True
            key1 = prov["device_api_key"]
            assert key1.startswith("kjdev_")

            # Duplicate device ID rejected
            dup = client.post(
                "/api/iot/devices",
                headers=h1,
                json={"device_id": dev_id, "device_name": "Dup", "field_id": fld1},
            )
            assert dup.status_code == 409

            # GET never exposes raw key or key hash
            lst1 = client.get("/api/iot/devices", headers=h1).json()
            assert lst1["total"] == 1
            serialized = json.dumps(lst1)
            assert key1 not in serialized
            assert lst1["devices"][0]["device_key_prefix"] == key1[:12]

            # Cross-farmer read/update/rotate/delete isolation
            assert client.get("/api/iot/devices", headers=h2).json()["total"] == 0
            assert client.patch(f"/api/iot/devices/{dev_id}", headers=h2, json={"device_name": "Hack"}).status_code == 403
            assert client.post(f"/api/iot/devices/{dev_id}/rotate-key", headers=h2).status_code == 403
            assert client.delete(f"/api/iot/devices/{dev_id}", headers=h2).status_code == 403
            assert client.patch(f"/api/iot/devices/{dev_id}", headers=h1, json={"field_id": fld2}).status_code == 403

            # Owner remaps device to second owned field
            remapped = client.patch(
                f"/api/iot/devices/{dev_id}",
                headers=h1,
                json={"field_id": fld1_b, "device_name": "Updated Node Name"},
            )
            assert remapped.status_code == 200
            assert remapped.json()["field_id"] == fld1_b
            assert remapped.json()["device_name"] == "Updated Node Name"

            # Key rotation invalidates previous key
            rot = client.post(f"/api/iot/devices/{dev_id}/rotate-key", headers=h1)
            assert rot.status_code == 200
            key2 = rot.json()["device_api_key"]
            assert key2 != key1

            ts = (datetime.now(timezone.utc) - timedelta(minutes=2)).isoformat()
            old_try = client.post(
                "/api/iot/telemetry",
                headers={"X-Device-Key": key1},
                json={
                    "device_id": dev_id,
                    "field_id": fld1_b,
                    "moisture_percentage": 48.0,
                    "timestamp": ts,
                    "source": "wokwi",
                },
            )
            assert old_try.status_code == 401

            new_try = client.post(
                "/api/iot/telemetry",
                headers={"X-Device-Key": key2},
                json={
                    "device_id": dev_id,
                    "field_id": fld1_b,
                    "moisture_percentage": 48.0,
                    "timestamp": ts,
                    "source": "wokwi",
                },
            )
            assert new_try.status_code == 201, new_try.text

            # Owner can delete device
            assert client.delete(f"/api/iot/devices/{dev_id}", headers=h1).status_code == 200
        finally:
            _cleanup_farmers([f1_id, f2_id])


def test_stage12_secure_wokwi_telemetry_validation_alerts_and_analytics():
    with TestClient(app) as client:
        f1_id, h1 = _register_farmer(client, "tel1")
        try:
            fld1 = _create_field(client, h1, "Wokwi Rice Field", min_t=40.0, max_t=75.0)
            fld_other = _create_field(client, h1, "Other Owned Field")
            dev_id = f"ESP32_KJ_{uuid.uuid4().hex[:6].upper()}"

            prov = client.post(
                "/api/iot/devices",
                headers=h1,
                json={"device_id": dev_id, "device_name": "Wokwi Rice Node", "field_id": fld1, "device_source": "wokwi"},
            ).json()
            dev_key = prov["device_api_key"]
            now_ts = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()

            # 1) Unauthenticated telemetry injection blocked (401)
            assert (
                client.post(
                    "/api/iot/telemetry",
                    json={"device_id": dev_id, "field_id": fld1, "moisture_percentage": 42.5, "timestamp": now_ts, "source": "wokwi"},
                ).status_code
                == 401
            )
            assert (
                client.post(
                    "/api/sensors/data",
                    json={"device_id": dev_id, "field_id": fld1, "moisture_percentage": 42.5, "timestamp": now_ts, "source": "wokwi"},
                ).status_code
                == 401
            )

            # 2) Missing moisture rejected (422) — never defaulted to 0
            assert (
                client.post(
                    "/api/iot/telemetry",
                    headers={"X-Device-Key": dev_key},
                    json={"device_id": dev_id, "field_id": fld1, "temperature": 29.4, "timestamp": now_ts, "source": "wokwi"},
                ).status_code
                == 422
            )

            # 3) Future timestamp (>5m), invalid range, wrong field mapping, and Wokwi physical spoof rejected
            assert (
                client.post(
                    "/api/iot/telemetry",
                    headers={"X-Device-Key": dev_key},
                    json={
                        "device_id": dev_id,
                        "field_id": fld1,
                        "moisture_percentage": 42.5,
                        "timestamp": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
                        "source": "wokwi",
                    },
                ).status_code
                == 422
            )
            assert (
                client.post(
                    "/api/iot/telemetry",
                    headers={"X-Device-Key": dev_key},
                    json={"device_id": dev_id, "field_id": fld1, "moisture_percentage": 140.0, "timestamp": now_ts, "source": "wokwi"},
                ).status_code
                == 422
            )
            assert (
                client.post(
                    "/api/iot/telemetry",
                    headers={"X-Device-Key": dev_key},
                    json={
                        "device_id": dev_id,
                        "field_id": fld1,
                        "moisture_percentage": 42.5,
                        "timestamp": now_ts,
                        "source": "wokwi",
                        "is_simulated": False,
                    },
                ).status_code
                == 422
            )
            assert (
                client.post(
                    "/api/iot/telemetry",
                    headers={"X-Device-Key": dev_key},
                    json={"device_id": dev_id, "field_id": fld_other, "moisture_percentage": 42.5, "timestamp": now_ts, "source": "wokwi"},
                ).status_code
                == 400
            )

            # 4) Valid critical low-moisture Wokwi payload triggers alert + persists PostgreSQL reading & humidity
            with patch("app.services.webpush_service.dispatch_webpush_for_alerts", return_value=None) as mock_push:
                ok_res = client.post(
                    "/api/iot/telemetry",
                    headers={"X-Device-Key": dev_key},
                    json={
                        "device_id": dev_id,
                        "field_id": fld1,
                        "sensor_type": "soil_moisture",
                        "moisture_percentage": 16.5,
                        "temperature": 29.4,
                        "humidity": 65.0,
                        "timestamp": now_ts,
                        "source": "wokwi",
                    },
                )
                assert ok_res.status_code == 201, ok_res.text
                body = ok_res.json()
                assert body["is_simulated"] is True
                assert body["reading"]["source"] == "wokwi"
                assert body["reading"]["humidity"] == 65.0
                assert body["reading"]["air_temperature"] == 29.4
                assert mock_push.called

            # 5) Duplicate identical timestamp rejected (409)
            dup_ts = client.post(
                "/api/iot/telemetry",
                headers={"X-Device-Key": dev_key},
                json={
                    "device_id": dev_id,
                    "field_id": fld1,
                    "moisture_percentage": 16.5,
                    "timestamp": now_ts,
                    "source": "wokwi",
                },
            )
            assert dup_ts.status_code == 409

            # 6) Analytics & Alerts verify PostgreSQL integration + honest simulated tag
            analytics = client.get(f"/api/analytics/historical?field_id={fld1}&date_range=all", headers=h1).json()
            assert analytics["statistics"]["total_readings"] == 1
            assert analytics["statistics"]["simulated_readings_count"] == 1
            assert analytics["statistics"]["actual_readings_count"] == 0
            assert analytics["time_series"][0]["humidity"] == 65.0

            alerts_res = client.get(f"/api/alerts/active?field_id={fld1}", headers=h1).json()
            assert any(a["alertType"] == "low_moisture" and a["severity"] == "critical" for a in alerts_res["alerts"])
        finally:
            _cleanup_farmers([f1_id])


def test_stage12_wokwi_simulation_project_files_valid():
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    wokwi_dir = os.path.join(repo_root, "iot_simulation", "wokwi")
    required = [
        "diagram.json",
        "wokwi.toml",
        "platformio.ini",
        "README.md",
        os.path.join("include", "config.h"),
        os.path.join("src", "main.cpp"),
    ]
    for rel in required:
        full = os.path.join(wokwi_dir, rel)
        assert os.path.isfile(full), f"Missing Wokwi simulation file: {full}"

    with open(os.path.join(wokwi_dir, "diagram.json"), "r", encoding="utf-8") as fp:
        diagram = json.load(fp)
    part_types = {p.get("type") for p in diagram.get("parts", [])}
    assert "wokwi-esp32-devkit-v1" in part_types
    assert "wokwi-potentiometer" in part_types

    with open(os.path.join(wokwi_dir, "include", "config.h"), "r", encoding="utf-8") as fp:
        cfg = fp.read()
    assert "KRISHIJAL_DEVICE_API_KEY" in cfg and "KRISHIJAL_TELEMETRY_URL" in cfg
    assert "DRY_ADC_VALUE" in cfg and "WET_ADC_VALUE" in cfg
