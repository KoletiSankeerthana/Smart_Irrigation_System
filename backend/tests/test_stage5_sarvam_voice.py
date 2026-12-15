"""Stage 5 Verification Suite: Sarvam AI Voice Integration, Auth Security, Audio Validation,
Context-Aware ML+Telemetry+Alert Grounding, Multilingual (EN/HI/KN), Timeouts & Fallbacks.
"""
import base64
from datetime import datetime, timedelta, timezone
import random
import uuid
from unittest.mock import patch
from fastapi.testclient import TestClient
import httpx

from app.main import app
from app.config import settings
from app.database import SessionLocal
from app.models.farmer import Farmer
from app.services.sarvam_service import _rate_buckets


def _register_farmer(client: TestClient, tag: str, lang: str = "en"):
    suffix = "".join(str(random.randint(0, 9)) for _ in range(9))
    email = f"stage5.{tag}.{uuid.uuid4().hex[:5]}@example.com"
    res = client.post(
        "/api/auth/register",
        json={
            "farmer_name": f"Stage5 Farmer {tag}",
            "email": email,
            "mobile_number": f"9{suffix}",
            "password": "Password@123",
            "confirm_password": "Password@123",
            "state": "Karnataka",
            "district": "Dharwad",
            "preferred_language": lang,
        },
    )
    assert res.status_code in (200, 201), res.text
    data = res.json()
    return data["access_token"], data["farmer"]["farmer_id"]


def _cleanup_farmer(farmer_id: str):
    if not farmer_id:
        return
    db = SessionLocal()
    try:
        farmer = db.query(Farmer).filter(Farmer.farmer_id == farmer_id).first()
        if farmer:
            db.delete(farmer)
            db.commit()
    finally:
        db.close()


class _FakeResponse:
    def __init__(self, status_code: int, json_data=None):
        self.status_code = status_code
        self._json = json_data or {}

    def json(self):
        return self._json


def test_stage5_auth_isolation_and_context_grounding():
    """Verifies JWT auth enforcement, cross-tenant protection, stale/missing sensors,
    active drought alerts, ML prediction distinction, and EN/HI/KN agronomic responses.
    """
    farmer1_id = None
    farmer2_id = None

    with TestClient(app) as client:
        try:
            tok1, farmer1_id = _register_farmer(client, "f1", "en")
            tok2, farmer2_id = _register_farmer(client, "f2", "kn")
            h1 = {"Authorization": f"Bearer {tok1}"}
            h2 = {"Authorization": f"Bearer {tok2}"}

            # 1. Unauthenticated access must fail closed with 401
            assert client.post("/api/ai/chat", json={"message": "hello"}).status_code == 401
            assert client.post("/api/ai/tts", json={"text": "hello", "language": "en"}).status_code == 401
            assert client.post(
                "/api/ai/transcribe",
                files={"file": ("voice.wav", b"RIFF" + b"\x00" * 100, "audio/wav")},
            ).status_code == 401
            assert client.get("/api/ai/history").status_code == 401

            # 2. Seed Farmer 1 with Rice (critical low moisture -> drought alert) & Wheat (missing sensor -> honest warning)
            uid = uuid.uuid4().hex[:5]
            rice_id = f"fld-s5-r-{uid}"
            wheat_id = f"fld-s5-w-{uid}"
            r_sensor = f"SENS-S5R-{uid}".upper()
            w_sensor = f"SENS-S5W-{uid}".upper()

            r_res = client.post(
                "/api/fields/",
                headers=h1,
                json={
                    "field_id": rice_id,
                    "farmer_id": farmer1_id,
                    "field_name": f"Kaveri Paddy {uid}",
                    "location": "North Plot",
                    "state": "Karnataka",
                    "district": "Dharwad",
                    "area_acres": 3.0,
                    "soil_type": "Clay",
                    "crop_type": "Rice",
                    "growth_stage": "Vegetative",
                    "moisture_threshold_min": 50.0,
                    "moisture_threshold_max": 80.0,
                    "sensor_id": r_sensor,
                },
            )
            assert r_res.status_code == 201, r_res.text

            w_res = client.post(
                "/api/fields/",
                headers=h1,
                json={
                    "field_id": wheat_id,
                    "farmer_id": farmer1_id,
                    "field_name": f"Dry Ridge Wheat {uid}",
                    "location": "South Ridge",
                    "state": "Karnataka",
                    "district": "Dharwad",
                    "area_acres": 2.5,
                    "soil_type": "Black Soil",
                    "crop_type": "Wheat",
                    "growth_stage": "Flowering",
                    "moisture_threshold_min": 35.0,
                    "moisture_threshold_max": 65.0,
                    "sensor_id": w_sensor,
                },
            )
            assert w_res.status_code == 201, w_res.text

            # Stale reading (> 48h old) at 38% (below 50% min threshold -> triggers low moisture alert + stale warning)
            stale_ts = (datetime.now(timezone.utc) - timedelta(hours=50)).isoformat()
            s1 = client.post(
                "/api/sensors/data",
                headers=h1,
                json={
                    "field_id": rice_id,
                    "sensor_id": r_sensor,
                    "soil_moisture": 38.0,
                    "soil_temperature": 25.0,
                    "air_temperature": 31.0,
                    "reading_timestamp": stale_ts,
                    "sensor_status": "Online",
                    "is_simulated": False,
                },
            )
            assert s1.status_code in (200, 201), s1.text

            # 3. Cross-tenant isolation: Farmer 2 cannot query Farmer 1's field even if passing farmer_id=farmer1_id
            cross_res = client.post(
                "/api/ai/chat",
                headers=h2,
                json={
                    "message": "Should I irrigate today?",
                    "field_id": rice_id,
                    "farmer_id": farmer1_id,
                    "language": "en",
                },
            )
            assert cross_res.status_code == 403, cross_res.text

            # Spoofed farmer_id without field_id still resolves only Farmer 2 (who has 0 fields)
            spoof_res = client.post(
                "/api/ai/chat",
                headers=h2,
                json={
                    "message": "list all my fields",
                    "farmer_id": farmer1_id,
                    "language": "en",
                },
            )
            assert spoof_res.status_code == 200, spoof_res.text
            assert f"Kaveri Paddy {uid}" not in spoof_res.json()["content"]

            # 4. Context-aware irrigation question with stale sensor + ML prediction distinction (EN)
            q_irr = client.post(
                "/api/ai/chat",
                headers=h1,
                json={
                    "message": "Should I irrigate my field today?",
                    "field_id": rice_id,
                    "language": "en",
                },
            )
            assert q_irr.status_code == 200, q_irr.text
            d_irr = q_irr.json()
            assert d_irr["language"] == "en"
            assert d_irr["context_grounding"]["is_stale"] is True
            assert d_irr["context_grounding"]["latest_soil_moisture"] == 38.0
            assert d_irr["context_grounding"]["ml_prediction"] is not None
            assert d_irr["ml_model_used"] is not None
            assert "ML Model Prediction" in d_irr["content"]
            assert "Stale Sensor Warning" in d_irr["content"]

            # 5. Missing sensor reading honesty check on Wheat field
            q_miss = client.post(
                "/api/ai/chat",
                headers=h1,
                json={
                    "message": "Should I irrigate my field today?",
                    "field_id": wheat_id,
                    "language": "en",
                },
            )
            assert q_miss.status_code == 200, q_miss.text
            assert q_miss.json()["context_grounding"]["latest_soil_moisture"] is None
            assert "Unavailable" in q_miss.json()["content"] or "No live sensor" in q_miss.json()["content"]

            # 6. Drought alert question (EN) + Hindi & Kannada multilingual checks
            q_alert = client.post(
                "/api/ai/chat",
                headers=h1,
                json={"message": "Why did I receive a drought alert?", "field_id": rice_id, "language": "en"},
            )
            assert q_alert.status_code == 200, q_alert.text
            assert q_alert.json()["context_grounding"]["active_alerts_count"] >= 1
            assert "CRITICAL" in q_alert.json()["content"] or "Threshold" in q_alert.json()["content"]

            q_hi = client.post(
                "/api/ai/chat",
                headers=h1,
                json={"message": "क्या आज सिंचाई की जरूरत है?", "field_id": rice_id, "language": "hi"},
            )
            assert q_hi.status_code == 200, q_hi.text
            assert q_hi.json()["language"] == "hi"
            assert any("\u0900" <= ch <= "\u097f" for ch in q_hi.json()["content"])

            q_kn = client.post(
                "/api/ai/chat",
                headers=h1,
                json={"message": "ಇಂದು ನನ್ನ ಜಮೀನಿಗೆ ನೀರು ಹರಿಸಬೇಕೇ?", "field_id": rice_id, "language": "kn"},
            )
            assert q_kn.status_code == 200, q_kn.text
            assert q_kn.json()["language"] == "kn"
            assert any("\u0c80" <= ch <= "\u0cff" for ch in q_kn.json()["content"])
        finally:
            _cleanup_farmer(farmer1_id)
            _cleanup_farmer(farmer2_id)


def test_stage5_sarvam_stt_tts_validation_timeout_fallback_and_ratelimit():
    """Verifies audio validation, Sarvam API payload formatting for EN/HI/KN,
    Sarvam timeout/failure error handling, Ollama/Engine fallback, and rate limiting.
    """
    farmer_id = None
    _rate_buckets.clear()

    with TestClient(app) as client:
        try:
            tok, farmer_id = _register_farmer(client, "voice", "en")
            headers = {"Authorization": f"Bearer {tok}"}

            # 1. Invalid audio validation checks
            empty_res = client.post(
                "/api/ai/transcribe",
                headers=headers,
                files={"file": ("empty.wav", b"123", "audio/wav")},
            )
            assert empty_res.status_code == 400

            bad_mime = client.post(
                "/api/ai/transcribe",
                headers=headers,
                files={"file": ("notes.txt", b"hello world " * 20, "text/plain")},
            )
            assert bad_mime.status_code == 400

            bad_ext = client.post(
                "/api/ai/transcribe",
                headers=headers,
                files={"file": ("script.exe", b"RIFF" + b"\x00" * 100, "audio/wav")},
            )
            assert bad_ext.status_code == 400

            with patch.object(settings, "MAX_VOICE_UPLOAD_BYTES", 128):
                oversized = client.post(
                    "/api/ai/transcribe",
                    headers=headers,
                    files={"file": ("big.wav", b"RIFF" + b"\x00" * 300, "audio/wav")},
                )
                assert oversized.status_code == 413

            # 2. Missing SARVAM_API_KEY surfaces explicit 503 for STT/TTS without exposing key
            with patch.object(settings, "SARVAM_API_KEY", ""):
                unconf_tts = client.post(
                    "/api/ai/tts",
                    headers=headers,
                    json={"text": "Irrigate paddy plot", "language": "en"},
                )
                assert unconf_tts.status_code == 503
                health = client.get("/api/ai/health")
                assert health.status_code == 200
                assert health.json()["sarvam_configured"] is False

            # 3. Mocked Sarvam STT & TTS transport verification across EN, HI, KN
            captured_requests = []
            dummy_mp3 = b"ID3\x03\x00\x00\x00\x00\x00\x00test-audio-frame"
            dummy_b64 = base64.b64encode(dummy_mp3).decode("ascii")

            class _MockHttpxClient:
                def __init__(self, timeout=15.0):
                    self.timeout = timeout

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

                def post(self, url, headers=None, data=None, files=None, json=None):
                    captured_requests.append({"url": url, "headers": headers, "data": data, "json": json})
                    if url.endswith("/speech-to-text"):
                        lc = (data or {}).get("language_code", "en-IN")
                        txt_map = {
                            "en-IN": "Should I irrigate today?",
                            "hi-IN": "क्या आज खेत में पानी देना चाहिए?",
                            "kn-IN": "ಇಂದು ಜಮೀನಿಗೆ ನೀರು ಹರಿಸಬೇಕೇ?",
                        }
                        return _FakeResponse(200, {"transcript": txt_map.get(lc, "Hello"), "language_code": lc})
                    if url.endswith("/text-to-speech"):
                        return _FakeResponse(200, {"request_id": "req-test", "audios": [dummy_b64]})
                    if url.endswith("/v1/chat/completions"):
                        return _FakeResponse(
                            200,
                            {"choices": [{"message": {"content": "Sarvam grounded response."}}]},
                        )
                    return _FakeResponse(404, {})

            with patch.object(settings, "SARVAM_API_KEY", "test-only-placeholder-key"), patch(
                "app.services.sarvam_service.httpx.Client", _MockHttpxClient
            ):
                for short, bcp47 in [("en", "en-IN"), ("hi", "hi-IN"), ("kn", "kn-IN")]:
                    stt_res = client.post(
                        "/api/ai/transcribe",
                        headers=headers,
                        data={"language": short},
                        files={"file": ("voice.wav", b"RIFF" + b"\x00" * 100, "audio/wav")},
                    )
                    assert stt_res.status_code == 200, stt_res.text
                    assert stt_res.json()["language"] == short
                    assert stt_res.json()["language_code"] == bcp47

                    tts_res = client.post(
                        "/api/ai/tts",
                        headers=headers,
                        json={"text": f"**Check** soil moisture 42% in {short}", "language": short},
                    )
                    assert tts_res.status_code == 200, tts_res.text
                    assert tts_res.content == dummy_mp3
                    assert tts_res.headers.get("X-TTS-Provider") == "Sarvam AI"

            assert any(r["headers"].get("api-subscription-key") == "test-only-placeholder-key" for r in captured_requests)

            # 4. Sarvam timeout -> 504 on TTS/STT; Chat falls back cleanly to Ollama / Agronomic Engine
            class _TimeoutClient:
                def __init__(self, timeout=15.0):
                    pass

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

                def post(self, *args, **kwargs):
                    raise httpx.ReadTimeout("simulated timeout")

            with patch.object(settings, "SARVAM_API_KEY", "test-only-placeholder-key"), patch(
                "app.services.sarvam_service.httpx.Client", _TimeoutClient
            ):
                t_tts = client.post("/api/ai/tts", headers=headers, json={"text": "hello", "language": "en"})
                assert t_tts.status_code == 504

                t_stt = client.post(
                    "/api/ai/transcribe",
                    headers=headers,
                    files={"file": ("voice.wav", b"RIFF" + b"\x00" * 100, "audio/wav")},
                )
                assert t_stt.status_code == 504

                # Chat still succeeds via deterministic agronomic engine / Ollama fallback!
                fallback_chat = client.post(
                    "/api/ai/chat",
                    headers=headers,
                    json={"message": "how to conserve water in drip irrigation?", "language": "en"},
                )
                assert fallback_chat.status_code == 200, fallback_chat.text
                assert "KrishiJal" in fallback_chat.json()["model_used"] or "Ollama" in fallback_chat.json()["model_used"]

            # 5. Verify Ollama fallback branch explicitly when Sarvam fails on GENERAL_AGRONOMY
            with patch.object(settings, "SARVAM_API_KEY", "test-only-placeholder-key"), patch(
                "app.services.sarvam_service.httpx.Client", _TimeoutClient
            ), patch.object(settings, "AI_FAST_MODE", False), patch(
                "app.services.ai_service.check_ollama_status", return_value=True
            ), patch(
                "app.services.ai_service._call_ollama_llm", return_value="Ollama Llama 3.2 response."
            ):
                ol_chat = client.post(
                    "/api/ai/chat",
                    headers=headers,
                    json={"message": "What micronutrient helps flowering?", "language": "en"},
                )
                assert ol_chat.status_code == 200, ol_chat.text
                assert "Ollama" in ol_chat.json()["model_used"]

            # 6. Rate limiting (429) enforcement
            _rate_buckets.clear()
            with patch.object(settings, "SARVAM_RATE_LIMIT_PER_MIN", 2), patch.object(
                settings, "SARVAM_API_KEY", "test-only-placeholder-key"
            ), patch("app.services.sarvam_service.httpx.Client", _MockHttpxClient):
                assert client.post("/api/ai/tts", headers=headers, json={"text": "one", "language": "en"}).status_code == 200
                assert client.post("/api/ai/tts", headers=headers, json={"text": "two", "language": "en"}).status_code == 200
                assert client.post("/api/ai/tts", headers=headers, json={"text": "three", "language": "en"}).status_code == 429
        finally:
            _rate_buckets.clear()
            _cleanup_farmer(farmer_id)
