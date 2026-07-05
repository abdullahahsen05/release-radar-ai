import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class CreateScanRequest(BaseModel):
    repo_url: str = Field(description="Public GitHub repository URL")
    branch: str | None = Field(
        default=None, description="Branch to scan; defaults to default branch"
    )


class CreateScanResponse(BaseModel):
    scan_id: uuid.UUID
    repo_id: uuid.UUID
    status: str


class ScanProgress(BaseModel):
    current_step: str | None
    completed_steps: int
    total_steps: int


class ScanStatusResponse(BaseModel):
    scan_id: uuid.UUID
    repo_id: uuid.UUID
    status: str
    branch: str | None
    progress: ScanProgress
    started_at: datetime | None
    finished_at: datetime | None
    error_message: str | None
    created_at: datetime


class FindingResponse(BaseModel):
    id: uuid.UUID
    dependency_id: uuid.UUID | None
    risk_level: str
    risk_score: float
    finding_type: str
    title: str
    summary: str | None
    reasoning: str | None
    recommended_action: str | None
    confidence: float | None
    scoring_details: dict[str, object] | None


class EvidenceResponse(BaseModel):
    id: uuid.UUID
    dependency_id: uuid.UUID | None
    source_type: str
    source_url: str | None
    chunk_text: str
    extra: dict[str, object] | None


class ReportResponse(BaseModel):
    id: uuid.UUID
    scan_id: uuid.UUID
    title: str
    executive_summary: str | None
    markdown_report: str | None
    json_report: dict[str, object] | None
    created_at: datetime
