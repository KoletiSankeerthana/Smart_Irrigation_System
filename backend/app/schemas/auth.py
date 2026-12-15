from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator
import re
from app.utils.validation import normalize_mobile_number


class FarmerRegisterRequest(BaseModel):
    farmer_name: str = Field(..., min_length=2, max_length=150, description="Full name of the farmer")
    email: EmailStr = Field(..., description="Valid email address")
    mobile_number: str = Field(..., min_length=10, max_length=20, description="10-digit mobile number")
    password: str = Field(..., min_length=6, max_length=100, description="Farmer account password")
    confirm_password: str = Field(..., min_length=6, max_length=100, description="Confirmation password")
    state: Optional[str] = Field("Karnataka", max_length=100)
    district: Optional[str] = Field("Dharwad", max_length=100)
    village: Optional[str] = Field(None, max_length=100)
    latitude: Optional[float] = Field(None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(None, ge=-180.0, le=180.0)
    preferred_language: Optional[str] = Field("en", max_length=10)

    @field_validator("farmer_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        name = v.strip()
        if len(name) < 2:
            raise ValueError("Farmer name must contain at least 2 characters.")
        return name

    @field_validator("mobile_number")
    @classmethod
    def clean_mobile(cls, v: str) -> str:
        return normalize_mobile_number(v)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if len(v) < 6:
            raise ValueError("Password must be at least 6 characters long.")
        return v

    @model_validator(mode="after")
    def check_passwords_match(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self


class FarmerLoginRequest(BaseModel):
    identifier: str = Field(..., description="Email address or 10-digit mobile number")
    password: str = Field(..., min_length=1, description="Farmer password")

    @field_validator("identifier")
    @classmethod
    def clean_identifier(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Email or mobile number is required.")
        return cleaned


class FarmerUserResponse(BaseModel):
    farmer_id: str
    farmer_name: str
    email: str
    mobile_number: str
    state: Optional[str] = None
    district: Optional[str] = None
    village: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    preferred_language: str = "en"
    email_notifications_enabled: bool = True
    sms_notifications_enabled: bool = False
    mobile_verified: bool = False
    mobile_verified_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class FarmerProfileUpdateRequest(BaseModel):
    farmer_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[EmailStr] = Field(default=None, max_length=255)
    mobile_number: Optional[str] = Field(default=None, min_length=10, max_length=20)
    state: Optional[str] = Field(default=None, max_length=100)
    district: Optional[str] = Field(default=None, max_length=100)
    village: Optional[str] = Field(default=None, max_length=100)

    @field_validator("farmer_name")
    @classmethod
    def validate_optional_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Farmer name must contain at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_optional_email(cls, v: Optional[EmailStr]) -> Optional[str]:
        if v is None:
            return None
        return str(v).strip().lower()

    @field_validator("mobile_number")
    @classmethod
    def validate_optional_mobile(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return normalize_mobile_number(v)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    farmer: FarmerUserResponse
