from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.farmer import Farmer
from app.schemas.farmer import FarmerCreate, FarmerResponse

router = APIRouter(prefix="/api/farmers", tags=["Farmers"])


@router.post("", response_model=FarmerResponse, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=FarmerResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def register_farmer(payload: FarmerCreate, db: Session = Depends(get_db)):
    """Register a new farmer in KrishiJal."""
    existing = (
        db.query(Farmer)
        .filter((Farmer.email == payload.email) | (Farmer.mobile_number == payload.mobile_number))
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A farmer with this email or mobile number is already registered.",
        )

    farmer = Farmer(
        farmer_name=payload.farmer_name,
        mobile_number=payload.mobile_number,
        email=payload.email,
    )
    if payload.farmer_id:
        farmer.farmer_id = payload.farmer_id.strip()

    db.add(farmer)
    db.commit()
    db.refresh(farmer)
    return farmer


@router.get("", response_model=List[FarmerResponse])
@router.get("/", response_model=List[FarmerResponse], include_in_schema=False)
def list_farmers(db: Session = Depends(get_db)):
    """Retrieve all registered farmers."""
    return db.query(Farmer).order_by(Farmer.created_at.desc()).all()

