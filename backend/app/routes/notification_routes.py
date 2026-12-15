from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from typing import Optional
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.farmer import Farmer
from app.models.notification import NotificationDelivery
from app.schemas.notification import (
    VapidPublicKeyResponse,
    PushSubscriptionCreate,
    PushSubscriptionDeleteRequest,
    PushSubscriptionResponse,
    PushSubscriptionListResponse,
    PushTestRequest,
    PushDispatchSummary,
    SmsPreferencesResponse,
    SmsPreferencesUpdateRequest,
    MobileOtpSendResponse,
    MobileOtpVerifyRequest,
    MobileOtpVerifyResponse,
    SmsDeliveryItem,
    SmsDeliveryListResponse,
    SmsDispatchSummary,
    EmailPreferencesResponse,
    EmailPreferencesUpdateRequest,
    EmailDeliveryItem,
    EmailDeliveryListResponse,
    EmailDispatchSummary,
    TelegramCategoryPreferences,
    TelegramPreferencesResponse,
    TelegramPreferencesUpdateRequest,
    TelegramConnectResponse,
    TelegramHealthResponse,
    TelegramDeliveryItem,
    TelegramDeliveryListResponse,
    TelegramDispatchSummary,
)
from app.models.notification import NotificationDelivery, TelegramLinkToken
from datetime import datetime, timezone
from app.services.telegram_service import (
    check_telegram_health,
    create_telegram_link_token,
    dispatch_test_telegram,
    get_telegram_category_prefs,
    handle_telegram_webhook_update,
    mask_chat_id,
    set_telegram_category_prefs,
    unlink_farmer_telegram,
    validate_telegram_config,
    validate_telegram_webhook_secret,
)
from app.services.webpush_service import (
    is_vapid_configured,
    upsert_push_subscription,
    list_farmer_subscriptions,
    delete_push_subscription,
    dispatch_test_webpush,
)
from app.services.sms_service import (
    is_twilio_sms_configured,
    is_twilio_verify_configured,
    format_indian_e164,
    mask_phone_number,
    send_verification_otp,
    confirm_verification_otp,
    dispatch_test_sms,
    validate_twilio_webhook_signature,
    process_twilio_status_callback,
)
from app.services.email_service import (
    validate_resend_config,
    mask_email_address,
    dispatch_test_email,
)
from app.config import settings
from app.utils.auth_dependency import get_current_farmer

router = APIRouter(prefix="/api/notifications", tags=["Notifications & Web Push"])


@router.get("/vapid-public-key", response_model=VapidPublicKeyResponse)
def get_vapid_public_key(
    current_farmer: Farmer = Depends(get_current_farmer),
):
    """Return the non-secret VAPID public key needed by the browser PushManager.
    Never exposes VAPID_PRIVATE_KEY.
    """
    return VapidPublicKeyResponse(
        configured=is_vapid_configured(),
        public_key=settings.VAPID_PUBLIC_KEY.strip(),
    )


@router.get("/push/subscriptions", response_model=PushSubscriptionListResponse)
def get_push_subscriptions(
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """List browser Web Push subscriptions owned by the authenticated farmer."""
    subs = list_farmer_subscriptions(db, current_farmer)
    return PushSubscriptionListResponse(
        total=len(subs),
        vapid_configured=is_vapid_configured(),
        subscriptions=subs,
    )


@router.post(
    "/push/subscribe",
    response_model=PushSubscriptionResponse,
    status_code=status.HTTP_201_CREATED,
)
def subscribe_push_notifications(
    payload: PushSubscriptionCreate,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Register or refresh a browser Web Push subscription for the authenticated farmer."""
    if not is_vapid_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Web Push notifications are not configured on this server (missing VAPID keys).",
        )
    return upsert_push_subscription(db, current_farmer, payload)


@router.delete("/push/subscribe")
def unsubscribe_push_by_endpoint(
    payload: Optional[PushSubscriptionDeleteRequest] = None,
    endpoint: Optional[str] = Query(default=None, min_length=12, max_length=2048),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Remove a Web Push subscription owned by the authenticated farmer using its endpoint."""
    target_endpoint = (payload.endpoint if payload else None) or endpoint
    return delete_push_subscription(db, current_farmer, endpoint=target_endpoint)


@router.delete("/push/subscriptions/{subscription_id}")
def delete_push_subscription_by_id(
    subscription_id: str,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Remove a specific Web Push subscription ID owned by the authenticated farmer."""
    return delete_push_subscription(db, current_farmer, subscription_id=subscription_id)


@router.post("/push/test", response_model=PushDispatchSummary)
def send_test_push_notification(
    payload: Optional[PushTestRequest] = None,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Send an immediate test Web Push notification to the authenticated farmer's active browsers."""
    field_id = payload.field_id if payload else None
    return dispatch_test_webpush(db, current_farmer, field_id=field_id)


def _build_sms_preferences_response(farmer: Farmer) -> SmsPreferencesResponse:
    has_valid_number = False
    masked = None
    if farmer.mobile_number:
        try:
            e164 = format_indian_e164(farmer.mobile_number)
            has_valid_number = True
            masked = mask_phone_number(e164)
        except ValueError:
            has_valid_number = False
            masked = mask_phone_number(farmer.mobile_number)
    return SmsPreferencesResponse(
        sms_notifications_enabled=bool(farmer.sms_notifications_enabled),
        mobile_verified=bool(farmer.mobile_verified),
        mobile_verified_at=farmer.mobile_verified_at,
        has_mobile_number=has_valid_number,
        masked_mobile_number=masked,
        twilio_sms_configured=is_twilio_sms_configured(),
        twilio_verify_configured=is_twilio_verify_configured(),
    )


@router.get("/sms/preferences", response_model=SmsPreferencesResponse)
def get_sms_preferences(
    current_farmer: Farmer = Depends(get_current_farmer),
):
    """Return authenticated farmer's SMS notification preferences and mobile verification status."""
    return _build_sms_preferences_response(current_farmer)


@router.put("/sms/preferences", response_model=SmsPreferencesResponse)
def update_sms_preferences(
    payload: SmsPreferencesUpdateRequest,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Enable or disable critical SMS alerts for the authenticated farmer (requires verified mobile to enable)."""
    if payload.sms_notifications_enabled:
        try:
            format_indian_e164(current_farmer.mobile_number)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        if not current_farmer.mobile_verified:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verify your registered mobile number via OTP before enabling SMS notifications.",
            )

    current_farmer.sms_notifications_enabled = bool(payload.sms_notifications_enabled)
    db.commit()
    db.refresh(current_farmer)
    return _build_sms_preferences_response(current_farmer)


@router.post("/sms/verify/send", response_model=MobileOtpSendResponse)
def send_mobile_verification_otp(
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Send a Twilio Verify SMS OTP to the authenticated farmer's registered PostgreSQL mobile number."""
    return send_verification_otp(db, current_farmer)


@router.post("/sms/verify/confirm", response_model=MobileOtpVerifyResponse)
def confirm_mobile_verification_otp(
    payload: MobileOtpVerifyRequest,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Verify the OTP entered by the authenticated farmer via Twilio Verify and mark mobile_verified=True."""
    return confirm_verification_otp(db, current_farmer, payload.code)


@router.get("/sms/deliveries", response_model=SmsDeliveryListResponse)
def get_sms_delivery_history(
    limit: int = Query(default=20, ge=1, le=50),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """List recent SMS delivery logs for the authenticated farmer (masked recipient, never exposes secrets)."""
    rows = (
        db.query(NotificationDelivery)
        .filter(
            NotificationDelivery.farmer_id == current_farmer.farmer_id,
            NotificationDelivery.channel == "sms",
        )
        .order_by(NotificationDelivery.created_at.desc())
        .limit(limit)
        .all()
    )
    items = [
        SmsDeliveryItem(
            id=r.id,
            alert_id=r.alert_id,
            field_id=r.field_id,
            channel=r.channel,
            recipient=r.recipient,
            language=r.language,
            title=r.title,
            body=r.body,
            status=r.status,
            provider_message_sid=r.provider_message_sid,
            provider_status_code=r.provider_status_code,
            provider_error_code=r.provider_error_code,
            error_message=r.error_message,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]
    return SmsDeliveryListResponse(total=len(items), deliveries=items)


@router.post("/sms/test", response_model=SmsDispatchSummary)
def send_test_sms_notification(
    payload: Optional[PushTestRequest] = None,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Send an immediate test SMS to the authenticated farmer's verified mobile number."""
    field_id = payload.field_id if payload else None
    return dispatch_test_sms(db, current_farmer, field_id=field_id)


@router.post("/sms/status-callback")
async def twilio_sms_status_callback(
    request: Request,
    db: Session = Depends(get_db),
):
    """Twilio SMS delivery status webhook updating accepted -> delivered / undelivered / failed."""
    form_data = await request.form()
    params = {k: str(v) for k, v in form_data.items()}
    sig = request.headers.get("X-Twilio-Signature", "")
    if not validate_twilio_webhook_signature(str(request.url), params, sig):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid Twilio webhook signature.",
        )

    return process_twilio_status_callback(
        db=db,
        message_sid=params.get("MessageSid") or params.get("SmsSid") or "",
        message_status=params.get("MessageStatus") or params.get("SmsStatus") or "",
        error_code=params.get("ErrorCode"),
        error_message=params.get("ErrorMessage"),
    )


def _build_email_preferences_response(farmer: Farmer) -> EmailPreferencesResponse:
    cfg_ok, cfg_issue = validate_resend_config()
    raw_email = (farmer.email or "").strip()
    sender_raw = (settings.RESEND_FROM_EMAIL or "").strip()
    return EmailPreferencesResponse(
        email_notifications_enabled=bool(getattr(farmer, "email_notifications_enabled", True)),
        has_email=bool(raw_email and "@" in raw_email),
        email_address=raw_email or None,
        masked_email=mask_email_address(raw_email),
        resend_configured=cfg_ok,
        sender_verified=bool(cfg_ok),
        sender_email_display=mask_email_address(sender_raw),
        configuration_issue=cfg_issue,
    )


@router.get("/email/preferences", response_model=EmailPreferencesResponse)
def get_email_preferences(
    current_farmer: Farmer = Depends(get_current_farmer),
):
    """Return authenticated farmer's email notification preference and Resend config readiness."""
    return _build_email_preferences_response(current_farmer)


@router.put("/email/preferences", response_model=EmailPreferencesResponse)
def update_email_preferences(
    payload: EmailPreferencesUpdateRequest,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Enable or disable Resend email alerts for the authenticated farmer."""
    if payload.email_notifications_enabled and (not current_farmer.email or "@" not in current_farmer.email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Farmer profile does not have a valid email address.",
        )
    current_farmer.email_notifications_enabled = bool(payload.email_notifications_enabled)
    db.commit()
    db.refresh(current_farmer)
    return _build_email_preferences_response(current_farmer)


@router.get("/email/deliveries", response_model=EmailDeliveryListResponse)
def get_email_delivery_history(
    limit: int = Query(default=20, ge=1, le=50),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """List recent Resend email deliveries scoped strictly to the authenticated farmer."""
    rows = (
        db.query(NotificationDelivery)
        .filter(
            NotificationDelivery.farmer_id == current_farmer.farmer_id,
            NotificationDelivery.channel == "email",
        )
        .order_by(NotificationDelivery.created_at.desc())
        .limit(limit)
        .all()
    )
    items = [
        EmailDeliveryItem(
            id=r.id,
            alert_id=r.alert_id,
            event_ref=r.event_ref,
            field_id=r.field_id,
            channel=r.channel,
            notification_type=r.notification_type,
            recipient=r.recipient,
            language=r.language,
            title=r.title,
            status=r.status,
            attempt_count=int(r.attempt_count or 1),
            provider_status_code=r.provider_status_code,
            provider_message_id=r.provider_message_sid,
            error_message=r.error_message,
            last_attempt_at=r.last_attempt_at,
            created_at=r.created_at,
        )
        for r in rows
    ]
    return EmailDeliveryListResponse(total=len(items), deliveries=items)


@router.post("/email/test", response_model=EmailDispatchSummary)
def send_test_email_notification(
    payload: Optional[PushTestRequest] = None,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Send one explicit test email to the authenticated farmer's verified database email."""
    field_id = payload.field_id if payload else None
    return dispatch_test_email(db, current_farmer, field_id=field_id)


# ============================================================================
# Stage 16: Telegram Bot Notification, Linking & Webhook Endpoints
# ============================================================================

def _build_telegram_preferences_response(db: Session, farmer: Farmer) -> TelegramPreferencesResponse:
    cfg_ok, cfg_issue = validate_telegram_config()
    chat_id = (getattr(farmer, "telegram_chat_id", None) or "").strip()
    now_utc = datetime.now(timezone.utc)
    has_expired_pending = False
    if not chat_id:
        latest_tok = (
            db.query(TelegramLinkToken)
            .filter(
                TelegramLinkToken.farmer_id == farmer.farmer_id,
                TelegramLinkToken.consumed_at.is_(None),
            )
            .order_by(TelegramLinkToken.created_at.desc())
            .first()
        )
        if latest_tok and latest_tok.expires_at:
            exp = latest_tok.expires_at if latest_tok.expires_at.tzinfo else latest_tok.expires_at.replace(tzinfo=timezone.utc)
            if exp < now_utc:
                has_expired_pending = True

    last_delivery = (
        db.query(NotificationDelivery)
        .filter(
            NotificationDelivery.farmer_id == farmer.farmer_id,
            NotificationDelivery.channel == "telegram",
        )
        .order_by(NotificationDelivery.created_at.desc())
        .first()
    )
    bot_user = (settings.TELEGRAM_BOT_USERNAME or "").strip().lstrip("@") or None

    return TelegramPreferencesResponse(
        bot_configured=cfg_ok,
        bot_username=bot_user,
        linked=bool(chat_id),
        telegram_notifications_enabled=bool(getattr(farmer, "telegram_notifications_enabled", False)) if chat_id else False,
        linked_username=getattr(farmer, "telegram_username", None) if chat_id else None,
        masked_chat_id=mask_chat_id(chat_id) if chat_id else None,
        linked_at=getattr(farmer, "telegram_linked_at", None) if chat_id else None,
        has_expired_pending_link=has_expired_pending,
        category_preferences=get_telegram_category_prefs(farmer),
        last_delivery_status=last_delivery.status if last_delivery else None,
        last_delivery_error=last_delivery.error_message if last_delivery else None,
        last_delivery_at=last_delivery.last_attempt_at or last_delivery.created_at if last_delivery else None,
        configuration_issue=cfg_issue,
    )


@router.get("/telegram/health", response_model=TelegramHealthResponse)
def get_telegram_bot_health(
    live: bool = Query(default=False, description="Optionally ping Telegram getMe without exposing secrets"),
    current_farmer: Farmer = Depends(get_current_farmer),
):
    """Non-secret Telegram bot readiness and connectivity status."""
    _ = current_farmer
    return check_telegram_health(live_probe=live)


@router.get("/telegram/preferences", response_model=TelegramPreferencesResponse)
def get_telegram_preferences(
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Return authenticated farmer's Telegram link state, preferences, and last delivery summary."""
    return _build_telegram_preferences_response(db, current_farmer)


@router.put("/telegram/preferences", response_model=TelegramPreferencesResponse)
def update_telegram_preferences(
    payload: TelegramPreferencesUpdateRequest,
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Update authenticated farmer's Telegram notification toggle and alert category preferences."""
    if payload.telegram_notifications_enabled is not None:
        if payload.telegram_notifications_enabled and not (getattr(current_farmer, "telegram_chat_id", None) or "").strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Connect your Telegram account first before enabling Telegram notifications.",
            )
        current_farmer.telegram_notifications_enabled = bool(payload.telegram_notifications_enabled)

    if payload.category_preferences is not None:
        set_telegram_category_prefs(current_farmer, payload.category_preferences)

    db.commit()
    db.refresh(current_farmer)
    return _build_telegram_preferences_response(db, current_farmer)


@router.post("/telegram/connect", response_model=TelegramConnectResponse)
def generate_telegram_connect_link(
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Issue a short-lived, single-use deep link for securely connecting the farmer's Telegram chat."""
    return create_telegram_link_token(db, current_farmer)


@router.post("/telegram/disconnect", response_model=TelegramPreferencesResponse)
def disconnect_telegram_account(
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Disconnect the authenticated farmer's linked Telegram chat cleanly."""
    unlink_farmer_telegram(db, current_farmer)
    return _build_telegram_preferences_response(db, current_farmer)


@router.get("/telegram/deliveries", response_model=TelegramDeliveryListResponse)
def get_telegram_delivery_history(
    limit: int = Query(default=20, ge=1, le=50),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """List recent Telegram deliveries scoped strictly to the authenticated farmer."""
    rows = (
        db.query(NotificationDelivery)
        .filter(
            NotificationDelivery.farmer_id == current_farmer.farmer_id,
            NotificationDelivery.channel == "telegram",
        )
        .order_by(NotificationDelivery.created_at.desc())
        .limit(limit)
        .all()
    )
    items = [
        TelegramDeliveryItem(
            id=r.id,
            alert_id=r.alert_id,
            event_ref=r.event_ref,
            field_id=r.field_id,
            channel=r.channel,
            notification_type=r.notification_type,
            language=r.language,
            title=r.title,
            status=r.status,
            attempt_count=int(r.attempt_count or 1),
            provider_status_code=r.provider_status_code,
            provider_message_id=r.provider_message_sid,
            error_message=r.error_message,
            last_attempt_at=r.last_attempt_at,
            created_at=r.created_at,
        )
        for r in rows
    ]
    return TelegramDeliveryListResponse(total=len(items), deliveries=items)


@router.post("/telegram/test", response_model=TelegramDispatchSummary)
def send_test_telegram_notification(
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Send one test Telegram notification to the authenticated farmer's linked Telegram chat."""
    return dispatch_test_telegram(db, current_farmer)


@router.post("/telegram/webhook")
async def telegram_bot_webhook(
    request: Request,
    db: Session = Depends(get_db),
):
    """Verified Telegram webhook endpoint validating X-Telegram-Bot-Api-Secret-Token."""
    secret_header = request.headers.get("X-Telegram-Bot-Api-Secret-Token")
    if not validate_telegram_webhook_secret(secret_header):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing Telegram webhook secret token.",
        )
    try:
        update_payload = await request.json()
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload.")
    if not isinstance(update_payload, dict):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Webhook update must be a JSON object.")
    return handle_telegram_webhook_update(db=db, update=update_payload)
