import io
import logging
from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException, status, File, Form, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models.farmer import Farmer
from app.models.field import Field
from app.models.chat import ChatMessage
from app.config import settings
from app.utils.auth_dependency import get_current_farmer
from app.schemas.ai import (
    AIChatRequest,
    AIChatResponse,
    ConversationHistoryResponse,
    ChatMessageItem,
    AIHealthResponse,
    TTSRequest,
    AudioTranscribeResponse,
)
from app.services.ai_service import (
    process_farmer_ai_query,
    get_farmer_chat_history,
    check_ollama_status,
)
from app.services.sarvam_service import (
    check_sarvam_rate_limit,
    is_sarvam_configured,
    synthesize_speech_with_sarvam,
    transcribe_with_sarvam,
    SarvamServiceError,
)

logger = logging.getLogger("krishijal.ai_routes")

router = APIRouter(prefix="/api/ai", tags=["AI Assistant"])


@router.post("/chat", response_model=AIChatResponse)
def chat_with_assistant(
    payload: AIChatRequest,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Ask an agronomic or irrigation question grounded in the authenticated farmer's real data.
    Never trusts client-supplied farmer_id; strictly scoped to current_farmer.
    """
    if payload.field_id:
        fld = db.query(Field).filter(Field.field_id == payload.field_id.strip()).first()
        if not fld:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Field '{payload.field_id}' not found.",
            )
        if fld.farmer_id != current_farmer.farmer_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: You do not have permission to query another farmer's field.",
            )

    try:
        check_sarvam_rate_limit(current_farmer.farmer_id, bucket="chat")
    except SarvamServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    assistant_msg, grounding, model_label, detected_lang = process_farmer_ai_query(
        db=db,
        farmer=current_farmer,
        message=payload.message,
        field_id=payload.field_id,
        session_id=payload.session_id or "default",
        preferred_language=payload.language or current_farmer.preferred_language or "auto",
    )

    ml_model_used = grounding.ml_prediction.model_used if grounding and grounding.ml_prediction else None
    explanation_source = (grounding.explanation_provider if grounding else None) or model_label

    return AIChatResponse(
        message_id=assistant_msg.message_id,
        role="assistant",
        content=assistant_msg.content,
        model_used=model_label,
        ml_model_used=ml_model_used,
        explanation_source=explanation_source,
        is_pretrained=True,
        context_grounding=grounding,
        language=detected_lang,
        created_at=assistant_msg.created_at,
    )


@router.post("/tts")
def text_to_speech(
    payload: TTSRequest,
    current_farmer: Farmer = Depends(get_current_farmer),
):
    """Synthesizes natural spoken audio in English, Hindi, or Kannada via Sarvam AI Bulbul TTS."""
    target_lang = (payload.language or current_farmer.preferred_language or "en").strip()

    try:
        check_sarvam_rate_limit(current_farmer.farmer_id, bucket="tts")
        audio_bytes, media_type, voice_label = synthesize_speech_with_sarvam(
            text=payload.text,
            language=target_lang,
        )
    except SarvamServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    return StreamingResponse(
        io.BytesIO(audio_bytes),
        media_type=media_type,
        headers={
            "Content-Disposition": "inline; filename=krishijal_voice.mp3",
            "X-TTS-Provider": "Sarvam AI",
            "X-TTS-Voice": voice_label,
        },
    )


@router.post("/transcribe", response_model=AudioTranscribeResponse)
async def transcribe_audio_file(
    file: UploadFile = File(...),
    language: str = Form("auto"),
    current_farmer: Farmer = Depends(get_current_farmer),
):
    """Transcribes farmer speech in English, Hindi, or Kannada using Sarvam AI (`saaras:v4`).
    Validates upload size/MIME, processes strictly in memory, and never persists raw audio.
    """
    content = await file.read()
    effective_lang = language if (language and language.lower() != "auto") else "auto"

    try:
        check_sarvam_rate_limit(current_farmer.farmer_id, bucket="stt")
        result = transcribe_with_sarvam(
            audio_bytes=content,
            filename=file.filename,
            content_type=file.content_type,
            language=effective_lang,
        )
    except SarvamServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    if not result.get("transcript"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No speech detected in audio recording. Please speak clearly and try again.",
        )

    return AudioTranscribeResponse(
        text=result["transcript"],
        language=result["normalized_language"],
        language_code=result.get("language_code"),
        provider=result.get("provider", "sarvam-saaras:v4"),
        confidence=0.95,
    )


@router.get("/history", response_model=ConversationHistoryResponse)
def get_conversation_history(
    limit: int = Query(50, ge=1, le=200),
    session_id: Optional[str] = Query(None, description="Optional session filter"),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Retrieve the authenticated farmer's chat history strictly isolated by JWT identity."""
    messages = get_farmer_chat_history(
        db=db,
        farmer_id=current_farmer.farmer_id,
        limit=limit,
        session_id=session_id,
    )
    items = [ChatMessageItem.model_validate(m) for m in messages]
    return ConversationHistoryResponse(
        messages=items,
        total_messages=len(items),
    )


@router.get("/sessions")
def get_chat_sessions(
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """List distinct chat sessions belonging strictly to the authenticated farmer."""
    rows = (
        db.query(
            ChatMessage.session_id,
            func.max(ChatMessage.created_at).label("last_active"),
            func.count(ChatMessage.message_id).label("msg_count"),
        )
        .filter(ChatMessage.farmer_id == current_farmer.farmer_id)
        .group_by(ChatMessage.session_id)
        .order_by(func.max(ChatMessage.created_at).desc())
        .limit(40)
        .all()
    )

    sessions = []
    for r in rows:
        first_msg = (
            db.query(ChatMessage.content)
            .filter(
                ChatMessage.farmer_id == current_farmer.farmer_id,
                ChatMessage.session_id == r.session_id,
                ChatMessage.role == "user",
            )
            .order_by(ChatMessage.created_at.asc())
            .first()
        )
        title = first_msg[0][:45] if first_msg and first_msg[0] else f"Chat {r.session_id[:8]}"
        sessions.append({
            "session_id": r.session_id,
            "title": title,
            "last_active": r.last_active.isoformat() if r.last_active else None,
            "message_count": r.msg_count,
        })
    return {"sessions": sessions}


@router.delete("/sessions/{session_id}")
def delete_chat_session(
    session_id: str,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Delete all messages in a session belonging strictly to the authenticated farmer."""
    db.query(ChatMessage).filter(
        ChatMessage.farmer_id == current_farmer.farmer_id,
        ChatMessage.session_id == session_id,
    ).delete()
    db.commit()
    return {"status": "deleted", "session_id": session_id}


@router.get("/health", response_model=AIHealthResponse)
def check_ai_health():
    """Health check reporting Sarvam AI and Ollama availability without exposing credentials."""
    sarvam_ok = is_sarvam_configured()
    ollama_ok = check_ollama_status()
    provider = (
        "Sarvam AI + KrishiJal ML Grounding"
        if sarvam_ok
        else "Ollama Local Edge LLM"
        if ollama_ok
        else "KrishiJal Agronomic Expert Engine"
    )
    model = (
        settings.SARVAM_CHAT_MODEL
        if sarvam_ok
        else settings.OLLAMA_MODEL
        if ollama_ok
        else "krishijal-telemetry-rules-v2"
    )
    return AIHealthResponse(
        status="healthy",
        provider=provider,
        model=model,
        is_pretrained=True,
        description="Multilingual Voice & Agronomic Assistant (English, Hindi, Kannada) with live sensor, weather, alert, and ML prediction grounding.",
        sarvam_configured=sarvam_ok,
        ollama_available=ollama_ok,
        stt_model=settings.SARVAM_STT_MODEL,
        tts_model=settings.SARVAM_TTS_MODEL,
        chat_model=settings.SARVAM_CHAT_MODEL,
    )
