"""Authenticated Server-Side PDF Report Download API Routes for KrishiJal."""
from datetime import datetime, timezone
import io
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.farmer import Farmer
from app.services.pdf_report_service import VALID_REPORT_TYPES, generate_farmer_pdf_report
from app.utils.auth_dependency import get_current_farmer

router = APIRouter(prefix="/api/reports", tags=["PDF Reports"])

_DATE_ONLY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse_query_datetime(raw: Optional[str], end_of_day: bool = False) -> Optional[datetime]:
    cleaned = (raw or "").strip()
    if not cleaned:
        return None
    try:
        if _DATE_ONLY_RE.fullmatch(cleaned):
            suffix = "T23:59:59+00:00" if end_of_day else "T00:00:00+00:00"
            return datetime.fromisoformat(cleaned + suffix)
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid date parameter '{cleaned}'. Expected YYYY-MM-DD or ISO-8601 datetime.",
        ) from exc


@router.get("/types")
def list_supported_pdf_report_types(
    current_farmer: Farmer = Depends(get_current_farmer),
):
    """Return supported report types for authenticated farmers."""
    _ = current_farmer
    return {
        "report_types": sorted(VALID_REPORT_TYPES),
        "supported_languages": ["en", "hi", "kn"],
    }


@router.get("/pdf")
def download_farmer_pdf_report(
    report_type: str = Query(..., description="One of: field_monitoring, irrigation_history, water_usage, soil_moisture_analytics, alert_summary, comprehensive_farmer, sustainability_analytics"),
    field_id: Optional[str] = Query(default=None, description="Optional field_id owned by farmer or 'all'"),
    start_date: Optional[str] = Query(default=None, description="Optional start date (YYYY-MM-DD or ISO datetime)"),
    end_date: Optional[str] = Query(default=None, description="Optional end date (YYYY-MM-DD or ISO datetime)"),
    language: Optional[str] = Query(default=None, description="Optional language override: en, hi, kn"),
    current_farmer: Farmer = Depends(get_current_farmer),
    db: Session = Depends(get_db),
):
    """Generate and stream an authenticated, farmer-isolated A4 PDF report directly from PostgreSQL records."""
    parsed_start = _parse_query_datetime(start_date, end_of_day=False)
    parsed_end = _parse_query_datetime(end_date, end_of_day=True)
    if language is not None and language.strip():
        lang_clean = language.strip().lower()
        if lang_clean not in ("en", "hi", "kn"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid language. Expected one of: en, hi, kn.",
            )
    else:
        lang_clean = None

    pdf_bytes, filename = generate_farmer_pdf_report(
        db=db,
        farmer=current_farmer,
        report_type=report_type,
        field_id=field_id,
        start_date=parsed_start,
        end_date=parsed_end,
        language=lang_clean,
    )

    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
            "X-Report-Type": report_type.strip().lower(),
        },
    )
