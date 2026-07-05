import json
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ExternalServiceError
from app.core.logging import get_logger
from app.models import Dependency, DependencyUsage, Repo, Report, RiskFinding, ScanJob
from app.models.evidence import EvidenceChunk
from app.services.providers.base import LLMProvider
from app.services.reports.markdown import render_markdown_report
from app.services.reports.prompts import PROMPT_VERSION, build_report_prompt

logger = get_logger(__name__)

MAX_FINDINGS_IN_PROMPT = 10
MAX_EVIDENCE_PER_FINDING = 3
MAX_EVIDENCE_SNIPPET_CHARS = 600


def _findings_block(findings: list[RiskFinding], deps: dict[uuid.UUID, Dependency]) -> str:
    lines = []
    for finding in findings[:MAX_FINDINGS_IN_PROMPT]:
        dep = deps.get(finding.dependency_id) if finding.dependency_id else None
        versions = ""
        if dep is not None:
            versions = f" ({dep.current_version or '?'} -> {dep.latest_version or '?'})"
        lines.append(
            f"- {finding.title}{versions} | risk={finding.risk_level} "
            f"score={finding.risk_score:.0f} confidence={finding.confidence}"
        )
    return "\n".join(lines) or "(no findings)"


def _evidence_block(
    findings: list[RiskFinding],
    evidence_by_dependency: dict[uuid.UUID | None, list[EvidenceChunk]],
) -> str:
    lines = []
    for finding in findings[:MAX_FINDINGS_IN_PROMPT]:
        for chunk in evidence_by_dependency.get(finding.dependency_id, [])[
            :MAX_EVIDENCE_PER_FINDING
        ]:
            source = chunk.source_url or chunk.source_type
            snippet = chunk.chunk_text[:MAX_EVIDENCE_SNIPPET_CHARS].replace("\n", " ")
            lines.append(f"- [{source}] {snippet}")
    return "\n".join(lines) or "(no evidence collected)"


def _parse_llm_json(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass
    logger.warning("llm_report_json_parse_failed", raw_length=len(raw))
    return {"executive_summary": text[:2000], "package_notes": {}}


def generate_report(
    session: Session,
    scan: ScanJob,
    llm_provider: LLMProvider,
) -> Report:
    """Generate and store the evidence-backed report for a completed scan."""
    repo = session.get(Repo, scan.repo_id)
    if repo is None:  # pragma: no cover - FK guarantees this
        raise ExternalServiceError("Repo missing for scan")

    findings = list(
        session.execute(
            select(RiskFinding)
            .where(RiskFinding.scan_id == scan.id)
            .order_by(RiskFinding.risk_score.desc())
        ).scalars()
    )
    dependencies = {
        d.id: d
        for d in session.execute(select(Dependency).where(Dependency.scan_id == scan.id)).scalars()
    }
    evidence = list(
        session.execute(select(EvidenceChunk).where(EvidenceChunk.scan_id == scan.id)).scalars()
    )
    usages = (
        list(
            session.execute(
                select(DependencyUsage).where(
                    DependencyUsage.dependency_id.in_(list(dependencies.keys()))
                )
            ).scalars()
        )
        if dependencies
        else []
    )

    evidence_by_dependency: dict[uuid.UUID | None, list[EvidenceChunk]] = {}
    for chunk in evidence:
        evidence_by_dependency.setdefault(chunk.dependency_id, []).append(chunk)
    usages_by_dependency: dict[uuid.UUID, list[DependencyUsage]] = {}
    for usage in usages:
        usages_by_dependency.setdefault(usage.dependency_id, []).append(usage)

    prompt = build_report_prompt(
        repo_full_name=f"{repo.owner}/{repo.name}",
        branch=scan.branch or repo.default_branch or "main",
        findings_block=_findings_block(findings, dependencies),
        evidence_block=_evidence_block(findings, evidence_by_dependency),
    )

    try:
        raw = llm_provider.generate(prompt)
        llm_output = _parse_llm_json(raw)
    except ExternalServiceError:
        logger.warning("llm_report_generation_failed", scan_id=str(scan.id))
        llm_output = {
            "executive_summary": (
                "AI narrative unavailable for this scan; the deterministic findings "
                "below are complete and unaffected."
            ),
            "package_notes": {},
        }

    executive_summary = str(llm_output.get("executive_summary") or "")
    package_notes = llm_output.get("package_notes")
    if not isinstance(package_notes, dict):
        package_notes = {}

    generated_at = datetime.now(UTC)
    title = f"Release risk report for {repo.owner}/{repo.name}"

    markdown = render_markdown_report(
        title=title,
        repo_full_name=f"{repo.owner}/{repo.name}",
        branch=scan.branch or repo.default_branch or "main",
        generated_at=generated_at,
        executive_summary=executive_summary,
        findings=findings,
        dependencies=dependencies,
        evidence_by_dependency=evidence_by_dependency,
        usages_by_dependency=usages_by_dependency,
        package_notes={str(k): str(v) for k, v in package_notes.items()},
    )

    json_report: dict[str, Any] = {
        "repo": f"{repo.owner}/{repo.name}",
        "scan_id": str(scan.id),
        "generated_at": generated_at.isoformat(),
        "prompt_version": PROMPT_VERSION,
        "llm_provider": llm_provider.name,
        "executive_summary": executive_summary,
        "totals": {
            "dependencies": len(dependencies),
            "findings": len(findings),
            "by_risk_level": _count_by_level(findings),
            "evidence_chunks": len(evidence),
        },
        "findings": [
            {
                "package": (
                    dependencies[f.dependency_id].package_name
                    if f.dependency_id and f.dependency_id in dependencies
                    else None
                ),
                "title": f.title,
                "risk_level": f.risk_level,
                "risk_score": f.risk_score,
                "finding_type": f.finding_type,
                "summary": f.summary,
                "recommended_action": f.recommended_action,
                "confidence": f.confidence,
                "scoring_details": f.scoring_details,
                "ai_note": package_notes.get(
                    dependencies[f.dependency_id].package_name
                    if f.dependency_id and f.dependency_id in dependencies
                    else ""
                ),
                "evidence": [
                    {
                        "source_type": c.source_type,
                        "source_url": c.source_url,
                        "snippet": c.chunk_text[:MAX_EVIDENCE_SNIPPET_CHARS],
                    }
                    for c in evidence_by_dependency.get(f.dependency_id, [])[
                        :MAX_EVIDENCE_PER_FINDING
                    ]
                ],
                "affected_files": sorted(
                    {u.file_path for u in usages_by_dependency.get(f.dependency_id, [])}
                    if f.dependency_id
                    else set()
                ),
            }
            for f in findings
        ],
    }

    report = Report(
        scan_id=scan.id,
        title=title,
        executive_summary=executive_summary,
        markdown_report=markdown,
        json_report=json_report,
    )
    session.add(report)
    session.flush()
    logger.info("report_generated", scan_id=str(scan.id), findings=len(findings))
    return report


def _count_by_level(findings: list[RiskFinding]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for finding in findings:
        counts[finding.risk_level] = counts.get(finding.risk_level, 0) + 1
    return counts
