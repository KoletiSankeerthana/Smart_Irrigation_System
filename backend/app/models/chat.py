import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship
from app.database import Base


def generate_message_id() -> str:
    return f"msg-{uuid.uuid4().hex[:10]}"


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        Index("ix_chat_messages_farmer_time", "farmer_id", "created_at"),
    )

    message_id = Column(String(64), primary_key=True, default=generate_message_id, index=True)
    farmer_id = Column(String(64), ForeignKey("farmers.farmer_id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(String(64), nullable=False, default="default", index=True)
    role = Column(String(20), nullable=False)  # "user" | "assistant" | "system"
    content = Column(Text, nullable=False)
    model_used = Column(String(64), nullable=True)
    context_summary = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)

    # Relationships
    farmer = relationship("Farmer", back_populates="chat_messages")
