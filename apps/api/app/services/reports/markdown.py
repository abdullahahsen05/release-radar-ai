import uuid
from datetime import datetime

from app.models import Dependency, DependencyUsage, RiskFinding
from app.models.evidence import EvidenceChunk

_LEVEL_BADGES = {
    "critical": "🔴 CRITICAL",
    "high": "🟠 HIGH",
    "medium": "🟡 MEDIUM",
    "low": "🟢 LOW",
    "info": "⚪ INFO",
}


def render_markdown_report(
    *,
    title: str,
    repo_full_name: str,
    branch: str,
    generated_at: datetime,
    executive_summary: str,
    findings: list[RiskFinding],
    dependencies: dict[uuid.UUID, Dependency],
    evidence_by_dependency: dict[uuid.UUID | None, list[EvidenceChunk]],
    usages_by_dependency: dict[uuid.UUID, list[DependencyUsage]],
    package_notes: dict[str, str],
) -> str:
    lines: list[str] = [
        f"# {title}",
        "",
        f"- **Repository:** `{repo_full_name}` (branch `{branch}`)",
        f"- **Generated:** {generated_at.strftime('%Y-%m-%d %H:%M UTC')}",
        f"- **Findings:** {len(findings)}",
        "",
        "## Executive summary",
        "",
        executive_summary or "_No summary available._",
        "",
        "## Risk overview",
        "",
        "| Package | Risk | Score | Type | Current | Latest |",
        "|---|---|---:|---|---|---|",
    ]

    for finding in findings:
        dep = dependencies.get(finding.dependency_id) if finding.dependency_id else None
        lines.append(
            f"| {dep.package_name if dep else '-'} "
            f"| {_LEVEL_BADGES.get(finding.risk_level, finding.risk_level)} "
            f"| {finding.risk_score:.0f} "
            f"| {finding.finding_type} "
            f"| {dep.current_version if dep else '-'} "
            f"| {dep.latest_version if dep else '-'} |"
        )

    lines.extend(["", "## Findings", ""])

    for index, finding in enumerate(findings, start=1):
        dep = dependencies.get(finding.dependency_id) if finding.dependency_id else None
        package = dep.package_name if dep else "unknown"
        lines.extend(
            [
                f"### {index}. {finding.title}",
                "",
                f"**Risk:** {_LEVEL_BADGES.get(finding.risk_level, finding.risk_level)} "
                f"(score {finding.risk_score:.0f}/100, confidence "
                f"{finding.confidence if finding.confidence is not None else 'n/a'})",
                "",
            ]
        )
        if finding.summary:
            lines.extend([finding.summary, ""])

        note = package_notes.get(package)
        if note:
            lines.extend(["**Why this matters here:**", "", note, ""])

        signals = (finding.scoring_details or {}).get("signals") or []
        if signals:
            lines.append("**Score breakdown:**")
            lines.append("")
            for signal in signals:
                points = signal.get("points", 0)
                sign = "+" if points >= 0 else ""
                lines.append(f"- `{sign}{points}` {signal.get('signal')}: {signal.get('detail')}")
            lines.append("")

        usages = (
            usages_by_dependency.get(finding.dependency_id, []) if finding.dependency_id else []
        )
        if usages:
            lines.append("**Affected files:**")
            lines.append("")
            seen_paths: set[str] = set()
            for usage in usages:
                if usage.file_path in seen_paths:
                    continue
                seen_paths.add(usage.file_path)
                lines.append(f"- `{usage.file_path}:{usage.line_start}` ({usage.usage_type})")
                if len(seen_paths) >= 10:
                    break
            lines.append("")

        evidence = evidence_by_dependency.get(finding.dependency_id, [])
        if evidence:
            lines.append("**Evidence:**")
            lines.append("")
            for chunk in evidence[:3]:
                source = f" — {chunk.source_url}" if chunk.source_url else ""
                snippet = chunk.chunk_text[:400].replace("\n", " ")
                lines.append(f"> {snippet}")
                lines.append(f"> <sub>{chunk.source_type}{source}</sub>")
                lines.append(">")
            lines.append("")

        if finding.recommended_action:
            lines.extend(["**Recommended action:**", "", finding.recommended_action, ""])

    lines.extend(
        [
            "---",
            "",
            "_Risk scores are deterministic and computed from version gaps, known "
            "vulnerabilities, release note signals, and repository usage. The AI "
            "narrative only explains stored evidence and never changes scores._",
            "",
        ]
    )
    return "\n".join(lines)
