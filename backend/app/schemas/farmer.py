from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, field_validator
from app.utils.validation import normalize_mobile_number


class FarmerCreate(BaseModel):
    farmer_id: Optional[str] = None
    farmer_name: str = Field(..., min_length=2, max_length=150)
    mobile_number: str = Field(..., min_length=10, max_length=20)
    email: EmailStr

    @field_validator("farmer_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        name = v.strip()
        if len(name) < 2:
            raise ValueError("Farmer name must be at least 2 characters.")
        return name

    @field_validator("mobile_number")
    @classmethod
    def validate_mobile(cls, v: str) -> str:
        return normalize_mobile_number(v)


class FarmerResponse(BaseModel):
    farmer_id: str
    farmer_name: str
    mobile_number: str
    email: str
    created_at: datetime

    model_config = {"from_attributes": True}

