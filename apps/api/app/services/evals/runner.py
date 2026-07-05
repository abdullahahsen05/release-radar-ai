"""Post-scan evaluation runner: computes metrics and stores EvalRun records."""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models import EvalRun
from app.services.evals.metrics import run_all_metrics

logger = get_logger(__name__)


def run_scan_evals(session: Session, scan_id: uuid.UUID) -> dict[str, Any]:
    """Run quality checks for a completed scan and store EvalRun records."""
    results = run_all_metrics(session, scan_id)

    for result in results:
        session.add(
            EvalRun(
                scan_id=scan_id,
                eval_type=result.eval_type,
                score=result.score,
                details={"passed": result.passed, **result.details},
            )
        )
    session.flush()

    overall = round(sum(r.score for r in results) / len(results), 3) if results else 0.0
    summary: dict[str, Any] = {
        "scan_id": str(scan_id),
        "overall_score": overall,
        "all_passed": all(r.passed for r in results),
        "results": [
            {
                "eval_type": r.eval_type,
                "score": r.score,
                "passed": r.passed,
                "details": r.details,
            }
            for r in results
        ],
    }
    logger.info(
        "scan_evals_completed",
        scan_id=str(scan_id),
        overall_score=overall,
        all_passed=summary["all_passed"],
    )
    return summary
