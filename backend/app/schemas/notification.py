from datetime import datetime
from typing import List, Optional
from urllib.parse import urlparse
from pydantic import BaseModel, Field, field_validator


class PushSubscriptionKeys(BaseModel):
    p256dh: str = Field(..., min_length=16, max_length=512)
    auth: str = Field(..., min_length=8, max_length=256)

    @field_validator("p256dh", "auth")
    @classmethod
    def validate_non_whitespace(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or any(ch.isspace() for ch in cleaned):
            raise ValueError("Push subscription key must be a non-empty base64url string without whitespace.")
        return cleaned


class PushSubscriptionCreate(BaseModel):
    endpoint: str = Field(..., min_length=12, max_length=2048)
    keys: PushSubscriptionKeys
    expirationTime: Optional[int] = Field(default=None, ge=0)
    user_agent: Optional[str] = Field(default=None, max_length=255)
    device_label: Optional[str] = Field(default=None, max_length=100)

    @field_validator("endpoint")
    @classmethod
    def validate_endpoint_url(cls, value: str) -> str:
        cleaned = value.strip()
        parsed = urlparse(cleaned)
        if parsed.scheme not in ("https", "http") or not parsed.netloc:
            raise ValueError("Push subscription endpoint must be a valid HTTP/HTTPS URL.")
        # Allow localhost http ONLY for automated/dev service tests, enforce https for remote push services
        is_local = parsed.hostname in ("localhost", "127.0.0.1")
        if parsed.scheme != "https" and not is_local:
            raise ValueError("Remote Web Push endpoints must use HTTPS.")
        return cleaned


class PushSubscriptionDeleteRequest(BaseModel):
    endpoint: str = Field(..., min_length=12, max_length=2048)


class VapidPublicKeyResponse(BaseModel):
    configured: bool
    public_key: str


class PushSubscriptionResponse(BaseModel):
    id: str
    farmer_id: str
    endpoint: str
    endpoint_preview: str
    device_label: Optional[str] = None
    is_active: bool
    failure_count: int = 0
    last_error: Optional[str] = None
    last_success_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class PushSubscriptionListResponse(BaseModel):
    total: int
    vapid_configured: bool
    subscriptions: List[PushSubscriptionResponse]


class PushTestRequest(BaseModel):
    field_id: Optional[str] = Field(default=None, max_length=64)


class PushDispatchSummary(BaseModel):
    sent: int
    failed: int
    removed_invalid: int
    skipped_duplicate: int
    message: str


class SmsPreferencesResponse(BaseModel):
    sms_notifications_enabled: bool
    mobile_verified: bool
    mobile_verified_at: Optional[datetime] = None
    has_mobile_number: bool
    masked_mobile_number: Optional[str] = None
    twilio_sms_configured: bool
    twilio_verify_configured: bool


class SmsPreferencesUpdateRequest(BaseModel):
    sms_notifications_enabled: bool


class MobileOtpSendResponse(BaseModel):
    status: str
    masked_mobile_number: str
    expires_in_seconds: int
    resend_cooldown_seconds: int
    resends_remaining: int
    message: str


class MobileOtpVerifyRequest(BaseModel):
    code: str = Field(..., min_length=4, max_length=10)

    @field_validator("code")
    @classmethod
    def validate_otp_digits(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.isdigit() or not (4 <= len(cleaned) <= 10):
            raise ValueError("Verification code must contain 4 to 10 numeric digits.")
        return cleaned


class MobileOtpVerifyResponse(BaseModel):
    verified: bool
    mobile_verified: bool
    mobile_verified_at: Optional[datetime] = None
    message: str


class SmsDeliveryItem(BaseModel):
    id: str
    alert_id: Optional[str] = None
    field_id: Optional[str] = None
    channel: str
    recipient: Optional[str] = None
    language: str
    title: str
    body: str
    status: str
    provider_message_sid: Optional[str] = None
    provider_status_code: Optional[int] = None
    provider_error_code: Optional[str] = None
    error_message: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class SmsDeliveryListResponse(BaseModel):
    total: int
    deliveries: List[SmsDeliveryItem]


class SmsDispatchSummary(BaseModel):
    attempted: int
    accepted: int
    failed: int
    skipped_duplicate: int
    skipped_ineligible: int
    message: str


class EmailPreferencesResponse(BaseModel):
    email_notifications_enabled: bool
    has_email: bool
    email_address: Optional[str] = None
    masked_email: Optional[str] = None
    resend_configured: bool
    sender_verified: bool
    sender_email_display: Optional[str] = None
    configuration_issue: Optional[str] = None


class EmailPreferencesUpdateRequest(BaseModel):
    email_notifications_enabled: bool


class EmailDeliveryItem(BaseModel):
    id: str
    alert_id: Optional[str] = None
    event_ref: Optional[str] = None
    field_id: Optional[str] = None
    channel: str
    notification_type: Optional[str] = None
    recipient: Optional[str] = None
    language: str
    title: str
    status: str
    attempt_count: int = 1
    provider_status_code: Optional[int] = None
    provider_message_id: Optional[str] = None
    error_message: Optional[str] = None
    last_attempt_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


class EmailDeliveryListResponse(BaseModel):
    total: int
    deliveries: List[EmailDeliveryItem]


class EmailDispatchSummary(BaseModel):
    attempted: int
    sent: int
    failed: int
    skipped_duplicate: int
    skipped_ineligible: int
    skipped_simulated: int
    message: str


# ============================================================================
# Stage 16: Telegram Bot Notification & Account Linking Schemas
# ============================================================================

class TelegramCategoryPreferences(BaseModel):
    critical_moisture: bool = True
    drought_warning: bool = True
    irrigation_recommendations: bool = True
    upcoming_schedules: bool = True
    rain_postponements: bool = True
    valve_execution: bool = True
    valve_failures_estop: bool = True
    sensor_offline: bool = True
    system_alerts: bool = True


class TelegramPreferencesResponse(BaseModel):
    bot_configured: bool
    bot_username: Optional[str] = None
    linked: bool
    telegram_notifications_enabled: bool
    linked_username: Optional[str] = None
    masked_chat_id: Optional[str] = None
    linked_at: Optional[datetime] = None
    has_expired_pending_link: bool = False
    category_preferences: TelegramCategoryPreferences
    last_delivery_status: Optional[str] = None
    last_delivery_error: Optional[str] = None
    last_delivery_at: Optional[datetime] = None
    configuration_issue: Optional[str] = None


class TelegramPreferencesUpdateRequest(BaseModel):
    telegram_notifications_enabled: Optional[bool] = None
    category_preferences: Optional[TelegramCategoryPreferences] = None


class TelegramConnectResponse(BaseModel):
    bot_configured: bool
    bot_username: Optional[str] = None
    deep_link_url: Optional[str] = None
    expires_at: datetime
    expires_in_seconds: int
    message: str


class TelegramHealthResponse(BaseModel):
    configured: bool
    bot_reachable: Optional[bool] = None
    bot_username: Optional[str] = None
    webhook_configured: bool
    configuration_issue: Optional[str] = None


class TelegramDeliveryItem(BaseModel):
    id: str
    alert_id: Optional[str] = None
    event_ref: Optional[str] = None
    field_id: Optional[str] = None
    channel: str
    notification_type: Optional[str] = None
    language: str
    title: str
    status: str
    attempt_count: int = 1
    provider_status_code: Optional[int] = None
    provider_message_id: Optional[str] = None
    error_message: Optional[str] = None
    last_attempt_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


class TelegramDeliveryListResponse(BaseModel):
    total: int
    deliveries: List[TelegramDeliveryItem]


class TelegramDispatchSummary(BaseModel):
    attempted: int
    sent: int
    failed: int
    skipped_duplicate: int
    skipped_unlinked_or_disabled: int
    message: str

