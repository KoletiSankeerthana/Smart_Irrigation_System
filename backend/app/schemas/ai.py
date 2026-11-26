from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class AIChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000, description="Farmer query or agronomic question")
    field_id: Optional[str] = Field(None, description="Optional field ID to ground context in real field sensors & crop data")
    farmer_id: Optional[str] = Field(None, description="Optional farmer ID to scope query to a specific farmer")
    session_id: Optional[str] = Field("default", description="Conversation session ID")
    language: Optional[str] = Field("auto", description="Preferred language: 'auto', 'en', 'hi', or 'te'")


class AgronomicContextGrounding(BaseModel):
    field_id: Optional[str] = None
    field_name: Optional[str] = None
    crop_type: Optional[str] = None
    growth_stage: Optional[str] = None
    soil_type: Optional[str] = None
    latest_soil_moisture: Optional[float] = None
    moisture_status: Optional[str] = None
    air_temperature: Optional[float] = None
    humidity: Optional[float] = None
    weather_condition: Optional[str] = None


class AIChatResponse(BaseModel):
    message_id: str
    role: str = "assistant"
    content: str
    model_used: str
    is_pretrained: bool = True
    context_grounding: Optional[AgronomicContextGrounding] = None
    language: str = "en"
    created_at: datetime


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000, description="Text to synthesize to speech")
    language: Optional[str] = Field("en", description="Target speech language: en, hi, or te")


class AudioTranscribeResponse(BaseModel):
    text: str
    language: str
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

