import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, DateTime, Boolean, Integer
from sqlalchemy.orm import relationship
from app.database import Base


def generate_farmer_id() -> str:
    return f"frm-{uuid.uuid4().hex[:8]}"


class Farmer(Base):
    __tablename__ = "farmers"

    farmer_id = Column(String(64), primary_key=True, default=generate_farmer_id, index=True)
    farmer_name = Column(String(150), nullable=False)
    mobile_number = Column(String(20), nullable=False, unique=True, index=True)
    email = Column(String(150), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=True)
    state = Column(String(100), nullable=True, default="Karnataka")
    district = Column(String(100), nullable=True, default="Dharwad")
    village = Column(String(100), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    preferred_language = Column(String(10), nullable=False, default="en")
    email_notifications_enabled = Column(Boolean, nullable=False, default=True)
    sms_notifications_enabled = Column(Boolean, nullable=False, default=False)
    mobile_verified = Column(Boolean, nullable=False, default=False)
    mobile_verified_at = Column(DateTime(timezone=True), nullable=True)
    otp_last_sent_at = Column(DateTime(timezone=True), nullable=True)
    otp_window_started_at = Column(DateTime(timezone=True), nullable=True)
    otp_resend_count = Column(Integer, nullable=False, default=0)
    otp_verify_attempts = Column(Integer, nullable=False, default=0)
    telegram_chat_id = Column(String(64), nullable=True, unique=True, index=True)
    telegram_username = Column(String(100), nullable=True)
    telegram_notifications_enabled = Column(Boolean, nullable=False, default=False)
    telegram_linked_at = Column(DateTime(timezone=True), nullable=True)
    telegram_category_prefs_json = Column(String(1000), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    fields = relationship("Field", back_populates="farmer", cascade="all, delete-orphan")
    chat_messages = relationship("ChatMessage", back_populates="farmer", cascade="all, delete-orphan")

