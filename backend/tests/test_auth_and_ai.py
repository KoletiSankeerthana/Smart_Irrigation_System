import uuid
import random
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models.farmer import Farmer

client = TestClient(app)


def get_unique_suffix():
    return uuid.uuid4().hex[:6]


def get_unique_mobile():
    return str(random.randint(6000000000, 9999999999))


def test_ai_health_endpoint():
    """Verify AI assistant health check returns transparent metadata indicating pretrained model."""
    response = client.get("/api/ai/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["is_pretrained"] is True
    assert "pretrained open-weights foundation" in data["description"].lower()


def test_farmer_registration_success():
    """Verify farmer registration hashes password, creates account in DB, and returns JWT token."""
    suffix = get_unique_suffix()
    payload = {
        "farmer_name": f"Ramesh Patel {suffix}",
        "email": f"ramesh_{suffix}@example.com",
        "mobile_number": get_unique_mobile(),
        "password": "SecurePassword@123",
        "confirm_password": "SecurePassword@123",
        "state": "Gujarat",
        "district": "Anand",
        "village": "Mogar",
        "preferred_language": "gu",
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["farmer"]["email"] == payload["email"]
    assert data["farmer"]["farmer_name"] == payload["farmer_name"]

    # Verify password is not plaintext in database
    db = SessionLocal()
    try:
        farmer_in_db = db.query(Farmer).filter(Farmer.email == payload["email"]).first()
        assert farmer_in_db is not None
        assert farmer_in_db.password_hash is not None
        assert farmer_in_db.password_hash != "SecurePassword@123"
        assert farmer_in_db.password_hash.startswith("$2b$") or farmer_in_db.password_hash.startswith("$2a$")
    finally:
        db.close()


def test_farmer_registration_duplicate_email():
    """Verify duplicate email returns 409 Conflict."""
    suffix = get_unique_suffix()
    payload = {
        "farmer_name": "Duplicate Tester",
        "email": f"dup_{suffix}@example.com",
        "mobile_number": get_unique_mobile(),
        "password": "Password@123",
        "confirm_password": "Password@123",
    }
    res1 = client.post("/api/auth/register", json=payload)
    assert res1.status_code == 201

    # Try duplicate email with different mobile
    payload2 = payload.copy()
    payload2["mobile_number"] = get_unique_mobile()
    res2 = client.post("/api/auth/register", json=payload2)
    assert res2.status_code == 409
    assert "already exists" in res2.json()["detail"].lower()


def test_farmer_registration_password_mismatch():
    """Verify mismatched passwords return 422 Unprocessable Entity."""
    suffix = get_unique_suffix()
    payload = {
        "farmer_name": "Mismatch Tester",
        "email": f"mismatch_{suffix}@example.com",
        "mobile_number": get_unique_mobile(),
        "password": "Password@123",
        "confirm_password": "Password@999",
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 422


def test_farmer_login_email_and_mobile():
    """Verify farmer can log in with either email or 10-digit mobile number."""
    suffix = get_unique_suffix()
    mobile = get_unique_mobile()
    email = f"login_{suffix}@example.com"
    pwd = "MySecretPassword@2026"

    # Register first
    client.post("/api/auth/register", json={
        "farmer_name": f"Login Farmer {suffix}",
        "email": email,
        "mobile_number": mobile,
        "password": pwd,
        "confirm_password": pwd,
    })

    # Test login with email
    res_email = client.post("/api/auth/login", json={"identifier": email, "password": pwd})
    assert res_email.status_code == 200
    assert "access_token" in res_email.json()

    # Test login with mobile number
    res_mobile = client.post("/api/auth/login", json={"identifier": mobile, "password": pwd})
    assert res_mobile.status_code == 200
    assert "access_token" in res_mobile.json()

    # Test wrong password
    res_wrong = client.post("/api/auth/login", json={"identifier": email, "password": "WrongPassword!"})
    assert res_wrong.status_code == 401


def test_auth_me_endpoint_and_protection():
    """Verify /api/auth/me requires valid token and returns farmer profile."""
    # Unauthenticated request
    unauth = client.get("/api/auth/me")
    assert unauth.status_code == 401

    # Register and get token
    suffix = get_unique_suffix()
    reg = client.post("/api/auth/register", json={
        "farmer_name": f"Auth Me {suffix}",
        "email": f"auth_me_{suffix}@example.com",
        "mobile_number": get_unique_mobile(),
        "password": "Password@123",
        "confirm_password": "Password@123",
    }).json()

    token = reg["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me_res = client.get("/api/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["farmer_id"] == reg["farmer"]["farmer_id"]


def test_farmer_data_isolation():
    """Verify that authenticated farmers only see their own registered fields."""
    suffix_a = get_unique_suffix()
    suffix_b = get_unique_suffix()

    # Register Farmer A
    res_a = client.post("/api/auth/register", json={
        "farmer_name": f"Farmer Alpha {suffix_a}",
        "email": f"alpha_{suffix_a}@example.com",
        "mobile_number": get_unique_mobile(),
        "password": "Password@123",
        "confirm_password": "Password@123",
    }).json()
    token_a = res_a["access_token"]

    # Register Farmer B
    res_b = client.post("/api/auth/register", json={
        "farmer_name": f"Farmer Beta {suffix_b}",
        "email": f"beta_{suffix_b}@example.com",
        "mobile_number": get_unique_mobile(),
        "password": "Password@123",
        "confirm_password": "Password@123",
    }).json()
    token_b = res_b["access_token"]

    # Create Field for Farmer A
    field_a_payload = {
        "field_name": f"Alpha Rice Field {suffix_a}",
        "location": "Sector 1A",
        "state": "Karnataka",
        "district": "Dharwad",
        "area_acres": 3.5,
        "soil_type": "Clay Loam",
        "crop_type": "Paddy / Rice",
        "growth_stage": "Vegetative",
    }
    res_fa = client.post("/api/fields/", json=field_a_payload, headers={"Authorization": f"Bearer {token_a}"}).json()
    field_a_id = res_fa["field_id"]

    # Create Field for Farmer B
    field_b_payload = {
        "field_name": f"Beta Wheat Field {suffix_b}",
        "location": "Sector 2B",
        "state": "Punjab",
        "district": "Ludhiana",
        "area_acres": 5.0,
        "soil_type": "Sandy Loam",
        "crop_type": "Wheat",
        "growth_stage": "Tillering",
    }
    res_fb = client.post("/api/fields/", json=field_b_payload, headers={"Authorization": f"Bearer {token_b}"}).json()
    field_b_id = res_fb["field_id"]

    # Farmer A retrieves fields (sees ONLY Farmer A's field)
    fields_a = client.get("/api/fields/", headers={"Authorization": f"Bearer {token_a}"}).json()
    assert all(f["farmer_id"] == res_a["farmer"]["farmer_id"] for f in fields_a)
    assert any(f["field_name"] == field_a_payload["field_name"] for f in fields_a)
    assert not any(f["field_name"] == field_b_payload["field_name"] for f in fields_a)

    # Farmer B retrieves fields (sees ONLY Farmer B's field)
    fields_b = client.get("/api/fields/", headers={"Authorization": f"Bearer {token_b}"}).json()
    assert all(f["farmer_id"] == res_b["farmer"]["farmer_id"] for f in fields_b)
    assert any(f["field_name"] == field_b_payload["field_name"] for f in fields_b)
    assert not any(f["field_name"] == field_a_payload["field_name"] for f in fields_b)

    # Cross-farmer direct ID access rejection: Farmer A cannot access Farmer B's field
    get_cross = client.get(f"/api/fields/{field_b_id}", headers={"Authorization": f"Bearer {token_a}"})
    assert get_cross.status_code == 404

    # Cross-farmer update rejection: Farmer A cannot update Farmer B's field
    put_cross = client.put(f"/api/fields/{field_b_id}", json={"area_acres": 10.0}, headers={"Authorization": f"Bearer {token_a}"})
    assert put_cross.status_code == 404

    # Cross-farmer deletion rejection: Farmer A cannot delete Farmer B's field
    del_cross = client.delete(f"/api/fields/{field_b_id}", headers={"Authorization": f"Bearer {token_a}"})
    assert del_cross.status_code == 404

    # Cross-farmer sensor readings rejection: Farmer A cannot view Farmer B's sensor readings
    readings_cross = client.get(f"/api/fields/{field_b_id}/sensor-readings", headers={"Authorization": f"Bearer {token_a}"})
    assert readings_cross.status_code == 404

    # Cross-farmer weather rejection: Farmer A cannot view Farmer B's field weather
    weather_cross = client.get(f"/api/weather/{field_b_id}", headers={"Authorization": f"Bearer {token_a}"})
    assert weather_cross.status_code == 404

    # Historical analytics isolation: Farmer A's dropdowns contain ONLY Farmer A's fields
    analytics_a = client.get("/api/analytics/historical", headers={"Authorization": f"Bearer {token_a}"}).json()
    assert all(f["field_id"] != field_b_id for f in analytics_a["available_fields"])

    # AI context isolation: Farmer A's AI assistant cannot be forced to load Farmer B's field ID
    ai_cross = client.post("/api/ai/chat", json={"message": "Does my field need water?", "field_id": field_b_id}, headers={"Authorization": f"Bearer {token_a}"}).json()
    assert ai_cross["context_grounding"]["field_id"] != field_b_id


def test_ai_chat_and_history():
    """Verify AI chat endpoint responds with telemetry-grounded advice and stores history."""
    suffix = get_unique_suffix()
    reg = client.post("/api/auth/register", json={
        "farmer_name": f"AI Farmer {suffix}",
        "email": f"ai_farmer_{suffix}@example.com",
        "mobile_number": get_unique_mobile(),
        "password": "Password@123",
        "confirm_password": "Password@123",
    }).json()
    token = reg["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Register field for context
    field_res = client.post("/api/fields/", json={
        "field_name": f"Corn Plot {suffix}",
        "location": "Zone C",
        "state": "Karnataka",
        "district": "Dharwad",
        "area_acres": 2.0,
        "soil_type": "Black Soil",
        "crop_type": "Maize",
        "growth_stage": "Flowering",
    }, headers=headers).json()
    field_id = field_res["field_id"]

    # Send chat query
    chat_payload = {
        "message": "Does my maize field need irrigation today?",
        "field_id": field_id,
    }
    chat_response = client.post("/api/ai/chat", json=chat_payload, headers=headers)
    assert chat_response.status_code == 200
    chat_data = chat_response.json()
    assert "message_id" in chat_data
    assert chat_data["role"] == "assistant"
    assert len(chat_data["content"]) > 20
    assert chat_data["is_pretrained"] is True

    # Check chat history
    history_res = client.get("/api/ai/history", headers=headers)
    assert history_res.status_code == 200
    history_data = history_res.json()
    assert history_data["total_messages"] >= 2  # 1 user + 1 assistant
    assert any(m["role"] == "user" for m in history_data["messages"])
    assert any(m["role"] == "assistant" for m in history_data["messages"])


def test_intelligent_crop_and_field_identification():
    """Verify intelligent crop alias matching, partial field name resolution, and multi-field comparisons."""
    suffix = get_unique_suffix()
    reg = client.post("/api/auth/register", json={
        "farmer_name": f"Farmer Intelligent {suffix}",
        "email": f"intel_{suffix}@example.com",
        "mobile_number": get_unique_mobile(),
        "password": "Password@123",
        "confirm_password": "Password@123",
    }).json()
    token = reg["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Register Field 1: Alpha Rice Field (crop_type: "Paddy / Rice", variety: "Basmati 1121")
    f1_name = f"Alpha Rice Field {suffix}"
    sens_rice = f"SENS-RICE-{suffix[:4]}"
    f1_res = client.post("/api/fields/", json={
        "field_name": f1_name,
        "location": "North Basin",
        "state": "Karnataka",
        "district": "Dharwad",
        "area_acres": 4.0,
        "soil_type": "Clay Loam",
        "crop_type": "Paddy / Rice",
        "crop_variety": "Basmati 1121",
        "growth_stage": "Vegetative",
        "sensor_id": sens_rice,
    }, headers=headers).json()
    f1_id = f1_res["field_id"]

    # Register Field 2: Beta Wheat Field (crop_type: "Wheat", variety: "Sharbati")
    f2_name = f"Beta Wheat Field {suffix}"
    sens_wheat = f"SENS-WHEAT-{suffix[:4]}"
    f2_res = client.post("/api/fields/", json={
        "field_name": f2_name,
        "location": "South Ridge",
        "state": "Punjab",
        "district": "Ludhiana",
        "area_acres": 3.0,
        "soil_type": "Sandy Loam",
        "crop_type": "Wheat",
        "crop_variety": "Sharbati",
        "growth_stage": "Tillering",
        "sensor_id": sens_wheat,
    }, headers=headers).json()
    f2_id = f2_res["field_id"]

    # Ingest sensor telemetry for Field 1 and Field 2
    r_rice = client.post("/api/sensors/data", json={
        "field_id": f1_id,
        "sensor_id": sens_rice,
        "soil_moisture": 64.5,
        "soil_temperature": 26.0,
        "air_temperature": 30.0,
        "reading_timestamp": "2026-11-18T10:00:00Z",
    })
    assert r_rice.status_code == 201

    r_wheat = client.post("/api/sensors/data", json={
        "field_id": f2_id,
        "sensor_id": sens_wheat,
        "soil_moisture": 21.0,
        "soil_temperature": 23.0,
        "air_temperature": 28.0,
        "reading_timestamp": "2026-11-18T10:00:00Z",
    })
    assert r_wheat.status_code == 201

    # Test 1: "Does my rice field need irrigation today?" (identifies Alpha Rice Field)
    r1 = client.post("/api/ai/chat", json={"message": "Does my rice field need irrigation today?"}, headers=headers).json()
    assert r1["context_grounding"]["field_id"] == f1_id
    assert r1["context_grounding"]["field_name"] == f1_name
    assert "Alpha Rice Field" in r1["content"] or "Rice" in r1["content"]

    # Test 2: "How is my paddy field doing?" (identifies Alpha Rice Field via 'paddy' alias)
    r2 = client.post("/api/ai/chat", json={"message": "How is my paddy field doing?"}, headers=headers).json()
    assert r2["context_grounding"]["field_id"] == f1_id

    # Test 3: "Check my Basmati field." (identifies Alpha Rice Field via 'Basmati' variety alias)
    r3 = client.post("/api/ai/chat", json={"message": "Check my Basmati field."}, headers=headers).json()
    assert r3["context_grounding"]["field_id"] == f1_id

    # Test 4: "What is the soil moisture in my wheat field?" (identifies Beta Wheat Field)
    r4 = client.post("/api/ai/chat", json={"message": "What is the soil moisture in my wheat field?"}, headers=headers).json()
    assert r4["context_grounding"]["field_id"] == f2_id

    # Test 5: "Show the condition of Alpha Rice Field." (partial field name match)
    r5 = client.post("/api/ai/chat", json={"message": "Show the condition of Alpha Rice Field."}, headers=headers).json()
    assert r5["context_grounding"]["field_id"] == f1_id

    # Test 6: "Which field needs water the most?" (evaluates all registered fields)
    r6 = client.post("/api/ai/chat", json={"message": "Which field needs water the most?"}, headers=headers).json()
    assert f1_name in r6["content"] and f2_name in r6["content"]
    assert "Beta Wheat Field" in r6["content"]  # Beta Wheat has 21% moisture (lowest)

    # Test 7: "Compare my rice and wheat fields." (compares specific fields)
    r7 = client.post("/api/ai/chat", json={"message": "Compare my rice and wheat fields."}, headers=headers).json()
    assert f1_name in r7["content"] and f2_name in r7["content"]

    # Test 8: "Does my sugarcane field need irrigation today?" (unregistered crop)
    r8 = client.post("/api/ai/chat", json={"message": "Does my sugarcane field need irrigation today?"}, headers=headers).json()
    assert "You asked about **Sugarcane**" in r8["content"]
    assert f1_name in r8["content"]


def test_ai_response_exact_questions_and_formats():
    """Verify that the AI assistant directly answers all 8 specific question types with concise, structured formats."""
    suffix = get_unique_suffix()
    reg = client.post("/api/auth/register", json={
        "farmer_name": f"Farmer Precision {suffix}",
        "email": f"precision_{suffix}@example.com",
        "mobile_number": get_unique_mobile(),
        "password": "Password@123",
        "confirm_password": "Password@123",
    }).json()
    token = reg["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Register Rice and Wheat fields
    sens_r = f"SENS-R-{suffix[:4]}"
    sens_w = f"SENS-W-{suffix[:4]}"

    f_rice = client.post("/api/fields/", json={
        "field_name": f"Rice Plot {suffix}",
        "location": "North Zone",
        "state": "Karnataka",
        "district": "Dharwad",
        "area_acres": 4.0,
        "soil_type": "Clay Loam",
        "crop_type": "Paddy / Rice",
        "growth_stage": "Vegetative",
        "sensor_id": sens_r,
    }, headers=headers).json()

    f_wheat = client.post("/api/fields/", json={
        "field_name": f"Wheat Plot {suffix}",
        "location": "South Zone",
        "state": "Punjab",
        "district": "Ludhiana",
        "area_acres": 3.0,
        "soil_type": "Sandy Loam",
        "crop_type": "Wheat",
        "growth_stage": "Tillering",
        "sensor_id": sens_w,
    }, headers=headers).json()

    # Ingest sensor readings
    ingest1 = client.post("/api/sensors/data", json={
        "field_id": f_rice["field_id"],
        "sensor_id": sens_r,
        "soil_moisture": 58.0,
        "soil_temperature": 25.0,
        "air_temperature": 29.0,
        "reading_timestamp": "2026-11-18T10:00:00Z",
    })
    assert ingest1.status_code == 201

    ingest2 = client.post("/api/sensors/data", json={
        "field_id": f_wheat["field_id"],
        "sensor_id": sens_w,
        "soil_moisture": 22.5,
        "soil_temperature": 23.0,
        "air_temperature": 28.0,
        "reading_timestamp": "2026-11-18T10:00:00Z",
    })
    assert ingest2.status_code == 201

    # Q1: Does my rice field need irrigation today?
    q1 = client.post("/api/ai/chat", json={"message": "Does my rice field need irrigation today?"}, headers=headers).json()
    assert "**Recommendation:**" in q1["content"]
    assert "**Field:**" in q1["content"]
    assert "Rice" in q1["content"] or f_rice["field_name"] in q1["content"]
    assert "**Current condition:**" in q1["content"]
    assert "**Reason:**" in q1["content"]
    assert "**Next step:**" in q1["content"]

    # Q2: Explain my soil moisture readings.
    q2 = client.post("/api/ai/chat", json={"message": "Explain my soil moisture readings.", "field_id": f_rice["field_id"]}, headers=headers).json()
    assert "**Field:**" in q2["content"]
    assert "**Current moisture:**" in q2["content"]
    assert "**Optimal range:**" in q2["content"]
    assert "**Interpretation:**" in q2["content"]

    # Q3: How will rainfall affect my irrigation schedule?
    q3 = client.post("/api/ai/chat", json={"message": "How will rainfall affect my irrigation schedule?", "field_id": f_rice["field_id"]}, headers=headers).json()
    assert "**Weather:**" in q3["content"]
    assert "**Impact:**" in q3["content"]
    assert "**Recommendation:**" in q3["content"]

    # Q4: Which field needs water the most?
    q4 = client.post("/api/ai/chat", json={"message": "Which field needs water the most?"}, headers=headers).json()
    assert ("Field" in q4["content"] and "Moisture" in q4["content"]) or ("### Field Moisture Comparison" in q4["content"])
    assert f_wheat["field_name"] in q4["content"]  # 22.5% is lower than 58.0%

    # Q5: Compare my rice and wheat fields.
    q5 = client.post("/api/ai/chat", json={"message": "Compare my rice and wheat fields."}, headers=headers).json()
    assert ("Field" in q5["content"] and "Moisture" in q5["content"]) or ("### Field Moisture Comparison" in q5["content"])
    assert f_rice["field_name"] in q5["content"]
    assert f_wheat["field_name"] in q5["content"]

    # Q6: What is drip irrigation?
    q6 = client.post("/api/ai/chat", json={"message": "What is drip irrigation?"}, headers=headers).json()
    assert "**Drip Irrigation**" in q6["content"]
    assert "water application efficiency" in q6["content"]

    # Q7: What should I do if my sensor is disconnected?
    q7 = client.post("/api/ai/chat", json={"message": "What should I do if my sensor is disconnected?"}, headers=headers).json()
    assert "Power Supply & Battery" in q7["content"]
    assert "Wireless" in q7["content"]
    assert "Probe" in q7["content"]

    # Q8: Explain my last seven days of soil moisture data.
    q8 = client.post("/api/ai/chat", json={"message": "Explain my last seven days of soil moisture data.", "field_id": f_rice["field_id"]}, headers=headers).json()
    assert "**Field:**" in q8["content"]
    assert "**7-Day Summary:**" in q8["content"]
    assert "**Trend:**" in q8["content"]
    assert "**Agronomic assessment:**" in q8["content"]

