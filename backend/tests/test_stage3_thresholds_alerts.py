"""Tests for Stage 3 per-field moisture thresholds and live /api/alerts/active evaluation."""
from datetime import datetime, timedelta, timezone
import random
import uuid
from fastapi.testclient import TestClient

from app.main import app


def test_per_field_thresholds_and_live_alerts_isolation():
    unique = uuid.uuid4().hex[:6]
    rice_id = f"fld-t-rice-{unique}"
    wheat_id = f"fld-t-wheat-{unique}"
    rice_sensor = f"SENS-RICE-{unique}".upper()
    wheat_sensor = f"SENS-WHT-{unique}".upper()
    mobile_suffix = "".join(str(random.randint(0, 9)) for _ in range(9))
    mobile_num = f"9{mobile_suffix}"
    farmer_email = f"stage3.{unique}@example.com"

    with TestClient(app) as client:
        reg = client.post(
            "/api/auth/register",
            json={
                "farmer_name": f"Stage3 Tester {unique}",
                "email": farmer_email,
                "mobile_number": mobile_num,
                "password": "Password@123",
                "confirm_password": "Password@123",
                "state": "Karnataka",
                "district": "Dharwad",
                "preferred_language": "en",
            },
        )
        assert reg.status_code in (200, 201), reg.text
        token = reg.json()["access_token"]
        farmer_id = reg.json()["farmer"]["farmer_id"]
        headers = {"Authorization": f"Bearer {token}"}

        try:
            # 1. Invalid threshold order rejected (422)
            bad_res = client.post(
                "/api/fields/",
                headers=headers,
                json={
                    "farmer_id": farmer_id,
                    "field_name": f"Invalid Threshold Plot {unique}",
                    "location": "North Sector",
                    "state": "Karnataka",
                    "district": "Dharwad",
                    "area_acres": 2.0,
                    "soil_type": "Clay",
                    "crop_type": "Rice",
                    "growth_stage": "Vegetative",
                    "moisture_threshold_min": 70.0,
                    "moisture_threshold_max": 50.0,
                },
            )
            assert bad_res.status_code == 422, bad_res.text

            # 2. Register Rice field (min=52, max=82) and Wheat field (min=30, max=60)
            r1 = client.post(
                "/api/fields/",
                headers=headers,
                json={
                    "field_id": rice_id,
                    "farmer_id": farmer_id,
                    "field_name": f"Test Rice {unique}",
                    "location": "North Sector",
                    "state": "Karnataka",
                    "district": "Dharwad",
                    "area_acres": 3.0,
                    "soil_type": "Clay",
                    "crop_type": "Rice",
                    "growth_stage": "Vegetative",
                    "moisture_threshold_min": 52.0,
                    "moisture_threshold_max": 82.0,
                    "sensor_id": rice_sensor,
                },
            )
            assert r1.status_code == 201, r1.text
            assert r1.json()["moisture_threshold_min"] == 52.0
            assert r1.json()["moisture_threshold_max"] == 82.0

            r2 = client.post(
                "/api/fields/",
                headers=headers,
                json={
                    "field_id": wheat_id,
                    "farmer_id": farmer_id,
                    "field_name": f"Test Wheat {unique}",
                    "location": "South Ridge",
                    "state": "Karnataka",
                    "district": "Dharwad",
                    "area_acres": 3.0,
                    "soil_type": "Black Soil",
                    "crop_type": "Wheat",
                    "growth_stage": "Flowering",
                    "moisture_threshold_min": 30.0,
                    "moisture_threshold_max": 60.0,
                    "sensor_id": wheat_sensor,
                },
            )
            assert r2.status_code == 201, r2.text
            assert r2.json()["moisture_threshold_min"] == 30.0
            assert r2.json()["moisture_threshold_max"] == 60.0

            # 3. Log identical 45% moisture on BOTH fields:
            #    - Rice (min 52%) -> CRITICAL tier & alert (+ stale >6h check)
            #    - Wheat (min 30%, max 60%) -> HEALTHY tier (no moisture deficit alert)
            now_iso = datetime.now(timezone.utc).isoformat()
            stale_iso = (datetime.now(timezone.utc) - timedelta(hours=10)).isoformat()

            s1 = client.post(
                "/api/sensors/data",
                headers=headers,
                json={
                    "field_id": rice_id,
                    "sensor_id": rice_sensor,
                    "soil_moisture": 45.0,
                    "soil_temperature": 25.0,
                    "air_temperature": 29.0,
                    "reading_timestamp": stale_iso,
                    "sensor_status": "Online",
                    "is_simulated": False,
                },
            )
            assert s1.status_code in (200, 201), s1.text

            s2 = client.post(
                "/api/sensors/data",
                headers=headers,
                json={
                    "field_id": wheat_id,
                    "sensor_id": wheat_sensor,
                    "soil_moisture": 45.0,
                    "soil_temperature": 25.0,
                    "air_temperature": 29.0,
                    "reading_timestamp": now_iso,
                    "sensor_status": "Online",
                    "is_simulated": False,
                },
            )
            assert s2.status_code in (200, 201), s2.text

            # Check field tier evaluation
            f1_get = client.get(f"/api/fields/{rice_id}", headers=headers)
            assert f1_get.status_code == 200
            assert f1_get.json()["moisture_status_tier"] == "critical"

            f2_get = client.get(f"/api/fields/{wheat_id}", headers=headers)
            assert f2_get.status_code == 200
            assert f2_get.json()["moisture_status_tier"] == "healthy"

            # Check alerts endpoint for Rice (critical + stale telemetry) vs Wheat (no critical deficit)
            alerts_rice = client.get(f"/api/alerts/active?field_id={rice_id}", headers=headers)
            assert alerts_rice.status_code == 200, alerts_rice.text
            rice_ids = {a["id"] for a in alerts_rice.json()["alerts"]}
            assert f"alt-low-{rice_id}" in rice_ids
            assert f"alt-stale-{rice_id}" in rice_ids

            alerts_wheat = client.get(f"/api/alerts/active?field_id={wheat_id}", headers=headers)
            assert alerts_wheat.status_code == 200, alerts_wheat.text
            wheat_ids = {a["id"] for a in alerts_wheat.json()["alerts"]}
            assert f"alt-low-{wheat_id}" not in wheat_ids
            assert f"alt-stale-{wheat_id}" not in wheat_ids

            # 4. Update Wheat threshold min via PUT so 45% becomes critical
            upd = client.put(
                f"/api/fields/{wheat_id}",
                headers=headers,
                json={"moisture_threshold_min": 50.0, "moisture_threshold_max": 75.0},
            )
            assert upd.status_code == 200, upd.text
            assert upd.json()["moisture_threshold_min"] == 50.0
            assert upd.json()["moisture_status_tier"] == "critical"

            alerts_wheat_after = client.get(f"/api/alerts/active?field_id={wheat_id}", headers=headers).json()
            assert any(
                a["id"] == f"alt-low-{wheat_id}" and a["severity"] == "critical"
                for a in alerts_wheat_after["alerts"]
            )
        finally:
            client.delete(f"/api/fields/{rice_id}", headers=headers)
            client.delete(f"/api/fields/{wheat_id}", headers=headers)
