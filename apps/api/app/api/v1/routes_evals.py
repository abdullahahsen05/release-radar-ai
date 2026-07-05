from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.evals import RunEvalsRequest, RunEvalsResponse
from app.services import scans as scan_service
from app.services.evals.runner import run_scan_evals

router = APIRouter(prefix="/evals", tags=["evals"])


@router.post("/run", response_model=RunEvalsResponse)
def run_evals(payload: RunEvalsRequest, session: Session = Depends(get_db)) -> RunEvalsResponse:
    scan_service.get_scan(session, payload.scan_id)  # 404 if missing
    summary = run_scan_evals(session, payload.scan_id)
    session.commit()
    return RunEvalsResponse(**summary)
