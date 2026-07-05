"""Evaluation metrics for completed scans.

Each metric returns (score 0.0-1.0, passed, details). They check that reports
are evidence-backed and consistent — the "not just an LLM wrapper" guarantees.
"""

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Dependency, Report, RiskFinding, Vulnerability
from app.models.evidence import EvidenceChunk
from app.services.risk.rules import score_to_level


@dataclass(frozen=True)
class EvalResult:
    eval_type: str
    score: float
    passed: bool
    details: dict[str, Any]


def _scan_data(session: Session, scan_id: uuid.UUID) -> dict[str, Any]:
    dependencies = list(
        session.execute(select(Dependency).where(Dependency.scan_id == scan_id)).scalars()
    )
    findings = list(
        session.execute(select(RiskFinding).where(RiskFinding.scan_id == scan_id)).scalars()
    )
    evidence = list(
        session.execute(select(EvidenceChunk).where(EvidenceChunk.scan_id == scan_id)).scalars()
    )
    report = (
        session.execute(
            select(Report).where(Report.scan_id == scan_id).order_by(Report.created_at.desc())
        )
        .scalars()
        .first()
    )
    vulnerabilities = (
        list(
            session.execute(
                select(Vulnerability).where(
                    Vulnerability.dependency_id.in_([d.id for d in dependencies])
                )
            ).scalars()
        )
        if dependencies
        else []
    )
    return {
        "dependencies": dependencies,
        "findings": findings,
        "evidence": evidence,
        "report": report,
        "vulnerabilities": vulnerabilities,
    }


def eval_evidence_coverage(data: dict[str, Any]) -> EvalResult:
    """Every high/critical finding must have at least one evidence chunk."""
    findings = [f for f in data["findings"] if f.risk_level in ("high", "critical")]
    evidence_dep_ids = {c.dependency_id for c in data["evidence"]}
    covered = [f for f in findings if f.dependency_id in evidence_dep_ids]
    total = len(findings)
    score = len(covered) / total if total else 1.0
    return EvalResult(
        eval_type="evidence_coverage",
        score=round(score, 3),
        passed=score >= 1.0,
        details={
            "high_or_critical_findings": total,
            "covered": len(covered),
            "uncovered_titles": [
                f.title for f in findings if f.dependency_id not in evidence_dep_ids
            ],
        },
    )


def eval_unsupported_claims(data: dict[str, Any]) -> EvalResult:
    """Report must not mention packages that were not found in the scan."""
    report = data["report"]
    if report is None or not report.json_report:
        return EvalResult(
            eval_type="unsupported_claims",
            score=0.0,
            passed=False,
            details={"error": "no report found"},
        )
    scanned = {d.package_name for d in data["dependencies"]}
    report_packages = {
        f.get("package") for f in report.json_report.get("findings", []) if f.get("package")
    }
    unsupported = sorted(report_packages - scanned)
    score = 1.0 if not unsupported else 0.0
    return EvalResult(
        eval_type="unsupported_claims",
        score=score,
        passed=not unsupported,
        details={"unsupported_packages": unsupported, "scanned_count": len(scanned)},
    )


REQUIRED_REPORT_SECTIONS = [
    "# Release risk report",
    "## Executive summary",
    "## Risk overview",
    "## Findings",
]


def eval_report_completeness(data: dict[str, Any]) -> EvalResult:
    """The markdown report must contain all required sections."""
    report = data["report"]
    markdown = (report.markdown_report or "") if report else ""
    missing = [s for s in REQUIRED_REPORT_SECTIONS if s not in markdown]
    score = (len(REQUIRED_REPORT_SECTIONS) - len(missing)) / len(REQUIRED_REPORT_SECTIONS)
    return EvalResult(
        eval_type="report_completeness",
        score=round(score, 3),
        passed=not missing,
        details={"missing_sections": missing, "has_report": report is not None},
    )


def eval_risk_consistency(data: dict[str, Any]) -> EvalResult:
    """Stored risk level must match the deterministic level for the score."""
    findings = data["findings"]
    mismatched = [
        {"title": f.title, "level": f.risk_level, "expected": score_to_level(f.risk_score)}
        for f in findings
        if f.risk_level != score_to_level(f.risk_score)
    ]
    total = len(findings)
    score = (total - len(mismatched)) / total if total else 1.0
    return EvalResult(
        eval_type="risk_consistency",
        score=round(score, 3),
        passed=not mismatched,
        details={"findings": total, "mismatched": mismatched},
    )


def eval_vulnerability_recall(data: dict[str, Any]) -> EvalResult:
    """Every dependency with a stored vulnerability must yield a vulnerability finding."""
    vulnerable_dep_ids = {v.dependency_id for v in data["vulnerabilities"]}
    finding_map = {f.dependency_id: f for f in data["findings"] if f.dependency_id is not None}
    missed = [
        str(dep_id)
        for dep_id in vulnerable_dep_ids
        if dep_id not in finding_map or finding_map[dep_id].finding_type != "vulnerability"
    ]
    total = len(vulnerable_dep_ids)
    score = (total - len(missed)) / total if total else 1.0
    return EvalResult(
        eval_type="vulnerability_recall",
        score=round(score, 3),
        passed=not missed,
        details={"vulnerable_dependencies": total, "missed_dependency_ids": missed},
    )


ALL_METRICS = [
    eval_evidence_coverage,
    eval_unsupported_claims,
    eval_report_completeness,
    eval_risk_consistency,
    eval_vulnerability_recall,
]


def run_all_metrics(session: Session, scan_id: uuid.UUID) -> list[EvalResult]:
    data = _scan_data(session, scan_id)
    return [metric(data) for metric in ALL_METRICS]
