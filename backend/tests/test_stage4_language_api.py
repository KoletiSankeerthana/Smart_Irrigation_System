"""Tests for Stage 4 farmer preferred_language persistence via /api/auth/language."""
import random
import uuid
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models.farmer import Farmer


def test_farmer_language_persistence_and_validation():
    unique = uuid.uuid4().hex[:6]
    mobile_suffix = "".join(str(random.randint(0, 9)) for _ in range(9))
    mobile_num = f"9{mobile_suffix}"
    farmer_email = f"stage4.{unique}@example.com"
    password = "Password@123"
    farmer_id = None

    with TestClient(app) as client:
        try:
            reg = client.post(
                "/api/auth/register",
                json={
                    "farmer_name": f"Stage4 Tester {unique}",
                    "email": farmer_email,
                    "mobile_number": mobile_num,
                    "password": password,
                    "confirm_password": password,
                    "state": "Karnataka",
                    "district": "Dharwad",
                    "preferred_language": "en",
                },
            )
            assert reg.status_code in (200, 201), reg.text
            token = reg.json()["access_token"]
            farmer_id = reg.json()["farmer"]["farmer_id"]
            assert reg.json()["farmer"]["preferred_language"] == "en"
            headers = {"Authorization": f"Bearer {token}"}

            # 1. Unauthenticated language update must return 401/403
            unauth = client.put("/api/auth/language", json={"preferred_language": "hi"})
            assert unauth.status_code in (401, 403), unauth.text

            # 2. Invalid language code must return 422
            invalid = client.put("/api/auth/language", headers=headers, json={"preferred_language": "xx"})
            assert invalid.status_code == 422, invalid.text

            # 3. Switch en -> hi
            res_hi = client.put("/api/auth/language", headers=headers, json={"preferred_language": "hi"})
            assert res_hi.status_code == 200, res_hi.text
            assert res_hi.json()["preferred_language"] == "hi"

            # Verify /api/auth/me reflects hi
            me_hi = client.get("/api/auth/me", headers=headers)
            assert me_hi.status_code == 200, me_hi.text
            assert me_hi.json()["preferred_language"] == "hi"

            # 4. Switch hi -> kn
            res_kn = client.put("/api/auth/language", headers=headers, json={"preferred_language": "kn"})
            assert res_kn.status_code == 200, res_kn.text
            assert res_kn.json()["preferred_language"] == "kn"

            # 5. Re-login verifies persistence from database
            login_res = client.post(
                "/api/auth/login",
                json={"identifier": farmer_email, "password": password},
            )
            assert login_res.status_code == 200, login_res.text
            assert login_res.json()["farmer"]["preferred_language"] == "kn"
        finally:
            if farmer_id:
                db = SessionLocal()
                try:
                    farmer = db.query(Farmer).filter(Farmer.farmer_id == farmer_id).first()
                    if farmer:
                        db.delete(farmer)
                        db.commit()
                finally:
                    db.close()
