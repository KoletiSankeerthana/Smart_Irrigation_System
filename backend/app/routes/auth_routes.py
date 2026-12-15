from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.farmer import Farmer
from app.schemas.auth import (
    FarmerRegisterRequest,
    FarmerLoginRequest,
    FarmerUserResponse,
    FarmerProfileUpdateRequest,
    TokenResponse,
)
from app.utils.security import hash_password, verify_password, create_access_token
from app.utils.auth_dependency import get_current_farmer
from app.config import settings

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_farmer_account(payload: FarmerRegisterRequest, db: Session = Depends(get_db)):
    """Register a new farmer account with hashed credentials and return an access token."""
    existing_farmer = (
        db.query(Farmer)
        .filter((Farmer.email == payload.email) | (Farmer.mobile_number == payload.mobile_number))
        .first()
    )
    if existing_farmer:
        if existing_farmer.email == payload.email:
            detail = f"An account with email '{payload.email}' already exists. Please log in."
        else:
            detail = f"An account with mobile number '{payload.mobile_number}' already exists."
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
        )

    # Hash the password securely using bcrypt
    hashed = hash_password(payload.password)

    new_farmer = Farmer(
        farmer_name=payload.farmer_name,
        email=payload.email,
        mobile_number=payload.mobile_number,
        password_hash=hashed,
        state=payload.state or "Karnataka",
        district=payload.district or "Dharwad",
        village=payload.village,
        latitude=payload.latitude,
        longitude=payload.longitude,
        preferred_language=payload.preferred_language or "en",
    )

    db.add(new_farmer)
    db.commit()
    db.refresh(new_farmer)

    token = create_access_token(data={"sub": new_farmer.farmer_id, "email": new_farmer.email})

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        farmer=FarmerUserResponse.model_validate(new_farmer),
    )


@router.post("/login", response_model=TokenResponse, status_code=status.HTTP_200_OK)
def login_farmer(payload: FarmerLoginRequest, db: Session = Depends(get_db)):
    """Authenticate farmer by email or mobile number + password, returning a JWT access token."""
    identifier = payload.identifier.strip()
    
    # Check if identifier matches email or mobile
    farmer = (
        db.query(Farmer)
        .filter((Farmer.email.ilike(identifier)) | (Farmer.mobile_number == identifier))
        .first()
    )

    if not farmer or not farmer.password_hash:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/mobile number or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not verify_password(payload.password, farmer.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/mobile number or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(data={"sub": farmer.farmer_id, "email": farmer.email})

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        farmer=FarmerUserResponse.model_validate(farmer),
    )


@router.get("/me", response_model=FarmerUserResponse)
def get_current_user_profile(farmer: Farmer = Depends(get_current_farmer)):
    """Retrieve the authenticated farmer's profile information."""
    return FarmerUserResponse.model_validate(farmer)


@router.put("/profile", response_model=FarmerUserResponse)
def update_farmer_profile(
    payload: FarmerProfileUpdateRequest,
    farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Update authenticated farmer profile in PostgreSQL. Checks email/mobile uniqueness."""
    if payload.farmer_name is not None:
        farmer.farmer_name = payload.farmer_name
    if payload.email is not None:
        normalized_email = str(payload.email).strip().lower()
        current_email = (farmer.email or "").strip().lower()
        if normalized_email != current_email:
            duplicate_email = (
                db.query(Farmer)
                .filter(func.lower(Farmer.email) == normalized_email, Farmer.farmer_id != farmer.farmer_id)
                .first()
            )
            if duplicate_email:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This email address is already registered to another farmer account.",
                )
            farmer.email = normalized_email
    if payload.state is not None:
        farmer.state = payload.state.strip() or farmer.state
    if payload.district is not None:
        farmer.district = payload.district.strip() or farmer.district
    if payload.village is not None:
        farmer.village = payload.village.strip() or None
    if payload.mobile_number is not None and payload.mobile_number != farmer.mobile_number:
        duplicate = (
            db.query(Farmer)
            .filter(Farmer.mobile_number == payload.mobile_number, Farmer.farmer_id != farmer.farmer_id)
            .first()
        )
        if duplicate:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This mobile number is already registered to another farmer account.",
            )
        farmer.mobile_number = payload.mobile_number
        farmer.mobile_verified = False
        farmer.mobile_verified_at = None
        farmer.otp_last_sent_at = None
        farmer.otp_resend_count = 0
        farmer.otp_verify_attempts = 0
    db.commit()
    db.refresh(farmer)
    return FarmerUserResponse.model_validate(farmer)


class LanguagePreferenceUpdate(BaseModel):
    preferred_language: str

    @field_validator("preferred_language")
    @classmethod
    def validate_language(cls, v: str) -> str:
        code = (v or "").strip().lower()
        if code not in ("en", "hi", "kn"):
            raise ValueError("Unsupported language code. Allowed values: 'en', 'hi', 'kn'.")
        return code


@router.put("/language", response_model=FarmerUserResponse)
def update_farmer_language(
    payload: LanguagePreferenceUpdate,
    farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Persist the authenticated farmer's preferred UI language in PostgreSQL."""
    farmer.preferred_language = payload.preferred_language
    db.commit()
    db.refresh(farmer)
    return FarmerUserResponse.model_validate(farmer)


@router.post("/logout")
def logout_farmer():
    """Stateless JWT logout confirmation endpoint (frontend clears the stored token)."""
    return {
        "status": "success",
        "message": "Logged out successfully. Authentication token cleared.",
    }
