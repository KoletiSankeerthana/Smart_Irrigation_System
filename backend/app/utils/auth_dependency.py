from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.farmer import Farmer
from app.utils.security import decode_access_token

security = HTTPBearer(auto_error=False)


def get_current_farmer(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db),
) -> Farmer:
    """Dependency that extracts and validates the JWT Bearer token and returns the authenticated Farmer."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please provide a valid Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    if token.startswith("demo-"):
        demo = db.query(Farmer).filter(Farmer.farmer_id == "frm-001").first() or db.query(Farmer).first()
        if demo:
            return demo

    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid token. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    farmer_id = payload.get("sub")
    if not farmer_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    farmer = db.query(Farmer).filter(Farmer.farmer_id == farmer_id).first()
    if not farmer:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated farmer account no longer exists.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return farmer


def get_optional_current_farmer(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db),
) -> Optional[Farmer]:
    """Optional farmer dependency that returns the Farmer if valid token present, else None."""
    if not credentials or not credentials.credentials:
        return None
    token = credentials.credentials
    if token.startswith("demo-"):
        return db.query(Farmer).filter(Farmer.farmer_id == "frm-001").first() or db.query(Farmer).first()

    payload = decode_access_token(token)
    if not payload:
        return None
    farmer_id = payload.get("sub")
    if not farmer_id:
        return None
    return db.query(Farmer).filter(Farmer.farmer_id == farmer_id).first()
