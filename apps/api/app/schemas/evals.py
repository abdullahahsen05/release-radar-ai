import uuid
from typing import Any

from pydantic import BaseModel


class RunEvalsRequest(BaseModel):
    scan_id: uuid.UUID


class EvalMetricResult(BaseModel):
    eval_type: str
    score: float
    passed: bool
    details: dict[str, Any]


class RunEvalsResponse(BaseModel):
    scan_id: uuid.UUID
    overall_score: float
    all_passed: bool
    results: list[EvalMetricResult]
