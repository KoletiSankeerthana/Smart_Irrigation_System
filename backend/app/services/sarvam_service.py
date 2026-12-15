"""Sarvam AI Integration Service for KrishiJal (STT, TTS, Chat Completions).

Official API references verified against docs.sarvam.ai:
- Speech-to-Text: POST https://api.sarvam.ai/speech-to-text (model: saaras:v4)
- Text-to-Speech: POST https://api.sarvam.ai/text-to-speech (model: bulbul:v3 / bulbul:v4-flash)
- Chat Completions: POST https://api.sarvam.ai/v1/chat/completions (model: sarvam-105b)
- Authentication header: api-subscription-key

Security & Privacy guarantees:
- API key read exclusively from server environment settings (`SARVAM_API_KEY`).
- Raw audio bytes are validated in-memory and never written to disk or logged.
- Transcripts and private farmer PII are never emitted to application logs.
"""

from __future__ import annotations

import base64
import logging
import os
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional, Tuple

import httpx

from app.config import settings
from app.services.agronomic_multilingual import clean_markdown_for_speech

logger = logging.getLogger("krishijal.sarvam_service")

ALLOWED_AUDIO_EXTENSIONS = {
    ".wav",
    ".mp3",
    ".mpeg",
    ".ogg",
    ".opus",
    ".webm",
    ".flac",
    ".aac",
    ".m4a",
    ".mp4",
    ".amr",
    ".aiff",
}

ALLOWED_AUDIO_MIME_PREFIXES = (
    "audio/",
    "video/webm",
    "application/ogg",
)

SUPPORTED_BCP47_MAP: Dict[str, str] = {
    "en": "en-IN",
    "en-in": "en-IN",
    "en-us": "en-IN",
    "hi": "hi-IN",
    "hi-in": "hi-IN",
    "kn": "kn-IN",
    "kn-in": "kn-IN",
    "te": "te-IN",
    "te-in": "te-IN",
}


class SarvamServiceError(Exception):
    """Base error raised by the Sarvam AI integration service."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class SarvamNotConfiguredError(SarvamServiceError):
    def __init__(self, message: str = "Sarvam AI service is not configured on the server (missing SARVAM_API_KEY)."):
        super().__init__(message, status_code=503)


class SarvamTimeoutError(SarvamServiceError):
    def __init__(self, message: str = "Sarvam AI request timed out. Please try again."):
        super().__init__(message, status_code=504)


class SarvamRateLimitError(SarvamServiceError):
    def __init__(self, message: str = "Too many voice/AI requests. Please wait a moment and retry."):
        super().__init__(message, status_code=429)


class AudioValidationError(SarvamServiceError):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message, status_code=status_code)


_rate_lock = threading.Lock()
_rate_buckets: Dict[str, Deque[float]] = defaultdict(deque)


def check_sarvam_rate_limit(farmer_id: str, bucket: str = "voice") -> None:
    """Enforces per-farmer sliding-window rate limiting on Sarvam endpoints."""
    limit = max(1, int(getattr(settings, "SARVAM_RATE_LIMIT_PER_MIN", 30)))
    key = f"{bucket}:{farmer_id}"
    now = time.monotonic()
    window_start = now - 60.0

    with _rate_lock:
        q = _rate_buckets[key]
        while q and q[0] < window_start:
            q.popleft()
        if len(q) >= limit:
            raise SarvamRateLimitError()
        q.append(now)


def normalize_to_short_lang(lang: Optional[str]) -> str:
    raw = (lang or "en").strip().lower()
    if raw.startswith("kn"):
        return "kn"
    if raw.startswith("hi"):
        return "hi"
    if raw.startswith("te"):
        return "te"
    return "en"


def to_sarvam_language_code(lang: Optional[str], allow_unknown: bool = False) -> str:
    raw = (lang or "").strip().lower()
    if allow_unknown and (not raw or raw == "auto" or raw == "unknown"):
        return "unknown"
    return SUPPORTED_BCP47_MAP.get(raw, "en-IN")


def is_sarvam_configured() -> bool:
    return bool((getattr(settings, "SARVAM_API_KEY", "") or "").strip())


def _get_headers(content_type: Optional[str] = None) -> Dict[str, str]:
    api_key = (getattr(settings, "SARVAM_API_KEY", "") or "").strip()
    if not api_key:
        raise SarvamNotConfiguredError()
    headers = {
        "api-subscription-key": api_key,
        "Accept": "application/json",
    }
    if content_type:
        headers["Content-Type"] = content_type
    return headers


def validate_audio_upload(
    audio_bytes: bytes,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
) -> Tuple[str, str]:
    """Validates uploaded voice recording MIME type, extension, and byte bounds."""
    if not audio_bytes or len(audio_bytes) <= 44:
        raise AudioValidationError("Audio recording is empty or too short. Please speak clearly and try again.", 400)

    max_bytes = int(getattr(settings, "MAX_VOICE_UPLOAD_BYTES", 10 * 1024 * 1024))
    if len(audio_bytes) > max_bytes:
        max_mb = max(1, max_bytes // (1024 * 1024))
        raise AudioValidationError(f"Audio file exceeds maximum size limit of {max_mb} MB.", 413)

    safe_name = os.path.basename(filename or "recording.wav").strip() or "recording.wav"
    ext = os.path.splitext(safe_name)[1].lower()
    norm_ct = (content_type or "").split(";")[0].strip().lower()

    ext_ok = (ext in ALLOWED_AUDIO_EXTENSIONS) if ext else False
    ct_ok = any(norm_ct.startswith(prefix) for prefix in ALLOWED_AUDIO_MIME_PREFIXES) if norm_ct else False

    if norm_ct and norm_ct != "application/octet-stream" and not ct_ok:
        raise AudioValidationError(
            "Unsupported media type. Please upload a valid audio recording (WAV, MP3, WebM, OGG, M4A, or FLAC).",
            400,
        )
    if ext and not ext_ok:
        raise AudioValidationError(
            "Unsupported audio file extension. Allowed formats: WAV, MP3, WebM, OGG, M4A, FLAC.",
            400,
        )
    if not ext_ok and not ct_ok:
        raise AudioValidationError(
            "Invalid audio upload. Please provide a valid audio file.",
            400,
        )

    effective_ct = norm_ct if ct_ok else ("audio/wav" if ext in ("", ".wav") else f"audio/{ext.lstrip('.')}")
    return safe_name, effective_ct


def transcribe_with_sarvam(
    audio_bytes: bytes,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
    language: Optional[str] = "auto",
) -> Dict[str, str]:
    """Transcribes speech using Sarvam AI `saaras:v4` REST API cleanly in memory."""
    safe_name, effective_ct = validate_audio_upload(audio_bytes, filename, content_type)
    headers = _get_headers()
    base_url = settings.SARVAM_BASE_URL.rstrip("/")
    url = f"{base_url}/speech-to-text"
    lang_code = to_sarvam_language_code(language, allow_unknown=True)
    stt_model = getattr(settings, "SARVAM_STT_MODEL", "saaras:v4")
    timeout = float(getattr(settings, "SARVAM_TIMEOUT_SECONDS", 15.0))

    form_data = {
        "model": stt_model,
        "mode": "transcribe",
        "language_code": lang_code,
    }
    files = {
        "file": (safe_name, audio_bytes, effective_ct),
    }

    t0 = time.monotonic()
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.post(url, headers=headers, data=form_data, files=files)
    except httpx.TimeoutException:
        logger.warning("Sarvam STT timed out after %.1fs", timeout)
        raise SarvamTimeoutError("Sarvam speech recognition timed out. Please try again.")
    except httpx.RequestError as exc:
        logger.warning("Sarvam STT network error: %s", type(exc).__name__)
        raise SarvamServiceError("Unable to reach Sarvam speech recognition service.", 502)

    elapsed_ms = int((time.monotonic() - t0) * 1000)
    logger.info("Sarvam STT completed status=%s duration_ms=%d", response.status_code, elapsed_ms)

    if response.status_code == 429:
        raise SarvamRateLimitError()
    if response.status_code in (401, 403):
        raise SarvamServiceError("Sarvam AI authentication failed. Check server API credentials.", 502)
    if response.status_code >= 400:
        raise SarvamServiceError(f"Sarvam speech recognition failed with status {response.status_code}.", 502)

    try:
        payload = response.json()
    except Exception:
        raise SarvamServiceError("Invalid JSON response received from Sarvam STT.", 502)

    transcript = (payload.get("transcript") or payload.get("text") or "").strip()
    detected_bcp47 = payload.get("language_code") or lang_code
    short_lang = normalize_to_short_lang(detected_bcp47 if detected_bcp47 != "unknown" else language)

    return {
        "transcript": transcript,
        "language_code": detected_bcp47,
        "normalized_language": short_lang,
        "provider": f"sarvam-{stt_model}",
    }


def synthesize_speech_with_sarvam(
    text: str,
    language: Optional[str] = "en",
    pace: float = 1.0,
) -> Tuple[bytes, str, str]:
    """Synthesizes speech audio (MP3 bytes) using Sarvam AI Bulbul TTS."""
    clean_text = clean_markdown_for_speech(text).strip()
    if not clean_text:
        raise AudioValidationError("Text cannot be empty for speech synthesis.", 400)

    # Sarvam TTS REST enforces 2,500 chars max per request
    clean_text = clean_text[:2400]
    headers = _get_headers("application/json")
    base_url = settings.SARVAM_BASE_URL.rstrip("/")
    url = f"{base_url}/text-to-speech"

    tts_model = getattr(settings, "SARVAM_TTS_MODEL", "bulbul:v3")
    speaker = getattr(settings, "SARVAM_TTS_SPEAKER", "shubh")
    lang_code = to_sarvam_language_code(language, allow_unknown=False)
    timeout = float(getattr(settings, "SARVAM_TIMEOUT_SECONDS", 15.0))

    body = {
        "text": clean_text,
        "target_language_code": lang_code,
        "language_code": lang_code,
        "model": tts_model,
        "speaker": speaker,
        "pace": max(0.5, min(2.0, float(pace))),
        "output_audio_codec": "mp3",
    }

    t0 = time.monotonic()
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.post(url, headers=headers, json=body)
    except httpx.TimeoutException:
        logger.warning("Sarvam TTS timed out after %.1fs", timeout)
        raise SarvamTimeoutError("Sarvam voice synthesis timed out. Written response remains available.")
    except httpx.RequestError as exc:
        logger.warning("Sarvam TTS network error: %s", type(exc).__name__)
        raise SarvamServiceError("Unable to reach Sarvam voice synthesis service.", 502)

    elapsed_ms = int((time.monotonic() - t0) * 1000)
    logger.info("Sarvam TTS completed status=%s duration_ms=%d", response.status_code, elapsed_ms)

    if response.status_code == 429:
        raise SarvamRateLimitError()
    if response.status_code in (401, 403):
        raise SarvamServiceError("Sarvam AI authentication failed. Check server API credentials.", 502)
    if response.status_code >= 400:
        raise SarvamServiceError(f"Sarvam voice synthesis failed with status {response.status_code}.", 502)

    try:
        payload = response.json()
        audios = payload.get("audios") or []
        if not audios or not isinstance(audios[0], str):
            raise ValueError("Missing audio payload")
        audio_bytes = base64.b64decode(audios[0])
    except Exception:
        raise SarvamServiceError("Invalid audio payload returned by Sarvam TTS.", 502)

    voice_label = f"Sarvam AI ({tts_model} | {speaker} | {lang_code})"
    return audio_bytes, "audio/mpeg", voice_label


def generate_sarvam_chat_completion(
    system_prompt: str,
    context_prompt: str,
    target_lang: str = "en",
) -> str:
    """Calls Sarvam Chat Completions (`sarvam-105b`) strictly grounded in verified farm telemetry."""
    headers = _get_headers("application/json")
    base_url = settings.SARVAM_BASE_URL.rstrip("/")
    url = f"{base_url}/v1/chat/completions"
    chat_model = getattr(settings, "SARVAM_CHAT_MODEL", "sarvam-105b")
    timeout = float(getattr(settings, "SARVAM_TIMEOUT_SECONDS", 15.0))

    lang_directive = {
        "kn": "Respond naturally in Kannada (ಕನ್ನಡ script) tailored for Karnataka farmers, keeping sensor numbers, units (%, °C, L, mm), and crop status completely faithful to the telemetry context.",
        "hi": "Respond naturally in Hindi (हिन्दी Devanagari script) tailored for farmers, keeping sensor numbers, units (%, °C, L, mm), and crop status completely faithful to the telemetry context.",
        "te": "Respond naturally in Telugu (తెలుగు script) keeping sensor numbers, units, and crop status faithful to the telemetry context.",
        "en": "Respond clearly and concisely in English for farmers, keeping sensor numbers, units, and crop status completely faithful to the telemetry context.",
    }.get(normalize_to_short_lang(target_lang), "Respond clearly in English.")

    payload: Dict[str, object] = {
        "model": chat_model,
        "messages": [
            {"role": "system", "content": f"{system_prompt}\nLANGUAGE RULE: {lang_directive}"},
            {"role": "user", "content": context_prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 1200 if "conversations" in chat_model else 4096,
    }
    if "conversations" not in chat_model:
        payload["reasoning_effort"] = "low"

    t0 = time.monotonic()
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.post(url, headers=headers, json=payload)
    except httpx.TimeoutException:
        logger.warning("Sarvam Chat timed out after %.1fs", timeout)
        raise SarvamTimeoutError("Sarvam AI chat completion timed out.")
    except httpx.RequestError as exc:
        logger.warning("Sarvam Chat network error: %s", type(exc).__name__)
        raise SarvamServiceError("Unable to reach Sarvam chat service.", 502)

    elapsed_ms = int((time.monotonic() - t0) * 1000)
    logger.info("Sarvam Chat completed status=%s duration_ms=%d", response.status_code, elapsed_ms)

    if response.status_code == 429:
        raise SarvamRateLimitError()
    if response.status_code >= 400:
        raise SarvamServiceError(f"Sarvam chat completion failed with status {response.status_code}.", 502)

    try:
        data = response.json()
        choices = data.get("choices") or []
        msg = choices[0]["message"]
        content = (msg.get("content") or "").strip()
        if not content:
            raise ValueError("Empty assistant reply")
        return content
    except Exception:
        raise SarvamServiceError("Invalid response payload received from Sarvam chat completion.", 502)
