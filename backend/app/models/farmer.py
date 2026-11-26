import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, DateTime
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
    preferred_language = Column(String(10), nullable=False, default="en")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    fields = relationship("Field", back_populates="farmer", cascade="all, delete-orphan")
    chat_messages = relationship("ChatMessage", back_populates="farmer", cascade="all, delete-orphan")

