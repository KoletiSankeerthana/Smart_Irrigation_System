from sqlalchemy import Column, String, Boolean, Integer, BigInteger, DateTime, Text, ForeignKey, Index
from sqlalchemy.sql import func
from app.database import Base


class PushSubscription(Base):
    """Stores Web Push API (VAPID) browser/PWA subscriptions per authenticated farmer."""
    __tablename__ = "push_subscriptions"

    id = Column(String(36), primary_key=True, index=True)
    farmer_id = Column(
        String(36),
        ForeignKey("farmers.farmer_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    endpoint = Column(Text, nullable=False, unique=True)
    p256dh = Column(Text, nullable=False)
    auth = Column(Text, nullable=False)
    expiration_time = Column(BigInteger, nullable=True)
    user_agent = Column(String(255), nullable=True)
    device_label = Column(String(100), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    failure_count = Column(Integer, nullable=False, default=0)
    last_error = Column(Text, nullable=True)
    last_success_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("ix_push_subscriptions_farmer_active", "farmer_id", "is_active"),
    )


class NotificationDelivery(Base):
    """Tracks notification dispatch attempts across channels and prevents duplicate alert pushes."""
    __tablename__ = "notification_deliveries"

    id = Column(String(36), primary_key=True, index=True)
    alert_id = Column(String(36), ForeignKey("alerts.id", ondelete="SET NULL"), nullable=True, index=True)
    farmer_id = Column(
        String(36),
        ForeignKey("farmers.farmer_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    field_id = Column(String(36), nullable=True)
    channel = Column(String(32), nullable=False, default="web_push")
    notification_type = Column(String(64), nullable=True)
    event_ref = Column(String(96), nullable=True, index=True)
    subscription_id = Column(String(36), nullable=True, index=True)
    recipient = Column(String(255), nullable=True)
    language = Column(String(10), nullable=False, default="en")
    title = Column(String(255), nullable=False)
    body = Column(Text, nullable=False)
    status = Column(String(32), nullable=False, default="sent")
    attempt_count = Column(Integer, nullable=False, default=1)
    provider_status_code = Column(Integer, nullable=True)
    provider_message_sid = Column(String(64), nullable=True, index=True)
    provider_error_code = Column(String(32), nullable=True)
    error_message = Column(Text, nullable=True)
    last_attempt_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("ix_notification_deliveries_dedup", "alert_id", "channel", "subscription_id"),
        Index("ix_notification_deliveries_alert_channel_farmer", "alert_id", "channel", "farmer_id"),
        Index("ix_notification_deliveries_event_channel_farmer", "event_ref", "channel", "farmer_id"),
        Index("ix_notification_deliveries_farmer_created", "farmer_id", "created_at"),
    )


class TelegramLinkToken(Base):
    """Cryptographically secure, single-use, short-lived Telegram deep-link token."""

    __tablename__ = "telegram_link_tokens"
    __table_args__ = (
        Index("ix_telegram_link_tokens_farmer_expires", "farmer_id", "expires_at"),
    )

    id = Column(String(36), primary_key=True, index=True)
    farmer_id = Column(
        String(64),
        ForeignKey("farmers.farmer_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash = Column(String(128), nullable=False, unique=True, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    consumed_at = Column(DateTime(timezone=True), nullable=True)
    consumed_chat_id = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
