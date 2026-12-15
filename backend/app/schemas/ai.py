from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class AIChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000, description="Farmer query or agronomic question")
    field_id: Optional[str] = Field(None, description="Optional field ID to ground context in real field sensors & crop data")
    farmer_id: Optional[str] = Field(None, description="Ignored on server: authenticated JWT identity is always enforced")
    session_id: Optional[str] = Field("default", description="Conversation session ID")
    language: Optional[str] = Field("auto", description="Preferred language: 'auto', 'en', 'hi', 'kn', or 'te'")


class MLPredictionSummary(BaseModel):
    field_id: str
    field_name: str
    crop_type: Optional[str] = None
    requires_irrigation: Optional[bool] = None
    recommended_volume_liters: Optional[float] = None
    confidence_pct: Optional[float] = None
    model_used: Optional[str] = None
    recommended_start_time: Optional[str] = None


class AgronomicContextGrounding(BaseModel):
    field_id: Optional[str] = None
    field_name: Optional[str] = None
    crop_type: Optional[str] = None
    growth_stage: Optional[str] = None
    soil_type: Optional[str] = None
    latest_soil_moisture: Optional[float] = None
    moisture_status: Optional[str] = None
    sensor_status: Optional[str] = None
    reading_timestamp: Optional[str] = None
    is_stale: Optional[bool] = None
    staleness_note: Optional[str] = None
    air_temperature: Optional[float] = None
    humidity: Optional[float] = None
    weather_condition: Optional[str] = None
    active_alerts_count: int = 0
    active_alerts_summary: List[str] = Field(default_factory=list)
    recent_irrigation_count: int = 0
    last_irrigation_at: Optional[str] = None
    ml_prediction: Optional[MLPredictionSummary] = None
    explanation_provider: Optional[str] = None


class AIChatResponse(BaseModel):
    message_id: str
    role: str = "assistant"
    content: str
    model_used: str
    ml_model_used: Optional[str] = None
    explanation_source: Optional[str] = None
    is_pretrained: bool = True
    context_grounding: Optional[AgronomicContextGrounding] = None
    language: str = "en"
    created_at: datetime


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000, description="Text to synthesize to speech")
    language: Optional[str] = Field("en", description="Target speech language: en, hi, kn, or te")


class AudioTranscribeResponse(BaseModel):
    text: str
    language: str
    language_code: Optional[str] = None
    provider: str = "sarvam"
    confidence: Optional[float] = None


class ChatMessageItem(BaseModel):
    message_id: str
    farmer_id: str
    role: str
    content: str
    model_used: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationHistoryResponse(BaseModel):
    messages: List[ChatMessageItem]
    total_messages: int


class AIHealthResponse(BaseModel):
    status: str
    provider: str
    model: str
    is_pretrained: bool = True
    description: str
    sarvam_configured: bool = False
    ollama_available: bool = False
    stt_model: Optional[str] = None
    tts_model: Optional[str] = None
    chat_model: Optional[str] = None

