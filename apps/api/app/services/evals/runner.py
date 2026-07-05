"""Post-scan evaluation checks (expanded by the evaluation harness phase)."""

import uuid

from sqlalchemy.orm import Session

from app.core.logging import get_logger

logger = get_logger(__name__)


def run_scan_evals(session: Session, scan_id: uuid.UUID) -> None:
    """Run quality checks for a completed scan and store EvalRun records."""
    logger.info("eval_checks_pending_implementation", scan_id=str(scan_id))
