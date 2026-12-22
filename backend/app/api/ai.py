"""AI-assisted root cause analysis API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.ai.service import analyze_incident
from app.core.deps import require_any_role, require_operator
from app.database.session import get_db
from app.models.incident import Incident
from app.models.notification import AIAnalysisHistory
from app.models.user import User
from app.schemas.incident import AIAnalysisResponse, AIAnalyzeRequest

router = APIRouter(prefix="/ai", tags=["AI Analysis"])


@router.post("/analyze-incident", response_model=AIAnalysisResponse)
async def run_incident_analysis(
    payload: AIAnalyzeRequest,
    current_user: User = Depends(require_operator),
    db: Session = Depends(get_db),
) -> AIAnalysisResponse:
    inc = db.scalar(
        select(Incident).options(joinedload(Incident.application)).where(Incident.id == payload.incident_id)
    )
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    record = await analyze_incident(db, inc, requested_by=current_user, force_local=payload.force_local)
    return AIAnalysisResponse.model_validate(record)


@router.get("/history", response_model=list[AIAnalysisResponse])
def get_analysis_history(
    incident_id: int | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    _current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db),
) -> list[AIAnalysisResponse]:
    q = select(AIAnalysisHistory)
    if incident_id is not None:
        q = q.where(AIAnalysisHistory.incident_id == incident_id)
    rows = list(db.scalars(q.order_by(desc(AIAnalysisHistory.created_at)).limit(limit)))
    return [AIAnalysisResponse.model_validate(r) for r in rows]
