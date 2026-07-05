import uuid

from fastapi import APIRouter, Depends, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.scans import (
    CreateScanRequest,
    CreateScanResponse,
    EvidenceResponse,
    FindingResponse,
    ReportResponse,
    ScanProgress,
    ScanStatusResponse,
)
from app.services import scans as scan_service

router = APIRouter(prefix="/scans", tags=["scans"])


@router.post("", response_model=CreateScanResponse, status_code=status.HTTP_201_CREATED)
def create_scan(
    payload: CreateScanRequest, session: Session = Depends(get_db)
) -> CreateScanResponse:
    job = scan_service.create_scan(session, payload.repo_url, payload.branch)
    return CreateScanResponse(scan_id=job.id, repo_id=job.repo_id, status=job.status)


@router.get("/{scan_id}", response_model=ScanStatusResponse)
def get_scan(scan_id: uuid.UUID, session: Session = Depends(get_db)) -> ScanStatusResponse:
    job = scan_service.get_scan(session, scan_id)
    return ScanStatusResponse(
        scan_id=job.id,
        repo_id=job.repo_id,
        status=job.status,
        branch=job.branch,
        progress=ScanProgress(
            current_step=job.current_step,
            completed_steps=job.completed_steps,
            total_steps=job.total_steps,
        ),
        started_at=job.started_at,
        finished_at=job.finished_at,
        error_message=job.error_message,
        created_at=job.created_at,
    )


@router.get("/{scan_id}/findings", response_model=list[FindingResponse])
def get_findings(scan_id: uuid.UUID, session: Session = Depends(get_db)) -> list[FindingResponse]:
    findings = scan_service.get_findings(session, scan_id)
    return [
        FindingResponse(
            id=f.id,
            dependency_id=f.dependency_id,
            risk_level=f.risk_level,
            risk_score=f.risk_score,
            finding_type=f.finding_type,
            title=f.title,
            summary=f.summary,
            reasoning=f.reasoning,
            recommended_action=f.recommended_action,
            confidence=f.confidence,
            scoring_details=f.scoring_details,
        )
        for f in findings
    ]


@router.get("/{scan_id}/evidence", response_model=list[EvidenceResponse])
def get_evidence(scan_id: uuid.UUID, session: Session = Depends(get_db)) -> list[EvidenceResponse]:
    chunks = scan_service.get_evidence(session, scan_id)
    return [
        EvidenceResponse(
            id=c.id,
            dependency_id=c.dependency_id,
            source_type=c.source_type,
            source_url=c.source_url,
            chunk_text=c.chunk_text,
            extra=c.extra,
        )
        for c in chunks
    ]


@router.get("/{scan_id}/report", response_model=ReportResponse)
def get_report(scan_id: uuid.UUID, session: Session = Depends(get_db)) -> ReportResponse:
    report = scan_service.get_report(session, scan_id)
    return ReportResponse(
        id=report.id,
        scan_id=report.scan_id,
        title=report.title,
        executive_summary=report.executive_summary,
        markdown_report=report.markdown_report,
        json_report=report.json_report,
        created_at=report.created_at,
    )


@router.get("/{scan_id}/report.md", response_class=PlainTextResponse)
def export_report_markdown(scan_id: uuid.UUID, session: Session = Depends(get_db)) -> str:
    report = scan_service.get_report(session, scan_id)
    return report.markdown_report or ""
