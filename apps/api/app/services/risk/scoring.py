import re
from dataclasses import dataclass, field
from typing import Any

from app.core.logging import get_logger
from app.services.intel import EnrichedDependency
from app.services.risk import rules
from app.services.scanner.usage_scanner import UsageRecord

logger = get_logger(__name__)

_SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)(?:\.(\d+))?")


@dataclass(frozen=True)
class Signal:
    name: str
    points: int
    detail: str


@dataclass
class RiskAssessment:
    package_name: str
    risk_score: float
    risk_level: str
    finding_type: str
    title: str
    summary: str
    recommended_action: str
    confidence: float
    signals: list[Signal] = field(default_factory=list)

    @property
    def scoring_details(self) -> dict[str, Any]:
        return {
            "signals": [
                {"signal": s.name, "points": s.points, "detail": s.detail} for s in self.signals
            ],
            "total_score": self.risk_score,
            "risk_level": self.risk_level,
        }


def parse_semver(version: str | None) -> tuple[int, int, int] | None:
    if not version:
        return None
    match = _SEMVER_RE.match(version.strip())
    if not match:
        return None
    major, minor, patch = match.groups()
    return int(major), int(minor), int(patch or 0)


def update_type(current: str | None, latest: str | None) -> str:
    """Classify the version gap: major | minor | patch | none | unknown."""
    current_v = parse_semver(current)
    latest_v = parse_semver(latest)
    if current_v is None or latest_v is None:
        return "unknown"
    if latest_v <= current_v:
        return "none"
    if latest_v[0] > current_v[0]:
        return "major"
    if latest_v[1] > current_v[1]:
        return "minor"
    return "patch"


def _release_notes_text(enriched: EnrichedDependency) -> str:
    return "\n".join(f"{release.tag}\n{release.body or ''}" for release in enriched.releases)


def assess_dependency(enriched: EnrichedDependency, usages: list[UsageRecord]) -> RiskAssessment:
    """Compute a deterministic risk assessment for one dependency."""
    dep = enriched.dependency
    signals: list[Signal] = []

    gap = update_type(dep.current_version, enriched.latest_version)
    if gap == "major":
        signals.append(
            Signal(
                "major_update_available",
                rules.MAJOR_UPDATE_POINTS,
                f"{dep.current_version} -> {enriched.latest_version}",
            )
        )
    elif gap == "minor":
        signals.append(
            Signal(
                "minor_update_available",
                rules.MINOR_UPDATE_POINTS,
                f"{dep.current_version} -> {enriched.latest_version}",
            )
        )
    elif gap == "patch":
        signals.append(
            Signal(
                "patch_update_available",
                rules.PATCH_UPDATE_POINTS,
                f"{dep.current_version} -> {enriched.latest_version}",
            )
        )

    worst_severity: str | None = None
    if enriched.vulnerabilities:
        severities = [v.severity for v in enriched.vulnerabilities]
        for level in ("critical", "high", "medium", "low"):
            if level in severities:
                worst_severity = level
                break
        points = rules.VULNERABILITY_POINTS[worst_severity]
        ids = ", ".join(v.osv_id for v in enriched.vulnerabilities[:3])
        signals.append(
            Signal(
                "known_vulnerability",
                points,
                f"{len(enriched.vulnerabilities)} advisory(ies), worst severity "
                f"{worst_severity or 'unknown'}: {ids}",
            )
        )

    notes = _release_notes_text(enriched)
    if notes.strip():
        if rules.BREAKING_CHANGE_TERMS.search(notes):
            signals.append(
                Signal(
                    "breaking_change_terms",
                    rules.BREAKING_TERMS_POINTS,
                    "Release notes mention breaking changes",
                )
            )
        if rules.MIGRATION_TERMS.search(notes):
            signals.append(
                Signal(
                    "migration_terms",
                    rules.MIGRATION_TERMS_POINTS,
                    "Release notes mention migration/deprecation",
                )
            )
    else:
        signals.append(
            Signal(
                "missing_release_notes",
                rules.LOW_CONFIDENCE_POINTS,
                "No release notes found; risk may be underestimated",
            )
        )

    usage_count = len(usages)
    if usage_count > 0:
        points = rules.usage_points(usage_count)
        if points:
            signals.append(
                Signal(
                    "usage_in_repo",
                    points,
                    f"used in {usage_count} location(s)",
                )
            )
    elif dep.dependency_type == "dependencies":
        signals.append(
            Signal(
                "package_appears_unused",
                rules.UNUSED_PACKAGE_POINTS,
                "No imports detected in scanned files",
            )
        )

    critical_points = 0
    critical_detail = []
    if dep.category in rules.CRITICAL_CATEGORY_POINTS:
        critical_points = rules.CRITICAL_CATEGORY_POINTS[dep.category]
        critical_detail.append(f"category={dep.category}")
    critical_usages = {u.usage_type for u in usages} & rules.CRITICAL_USAGE_TYPES
    if critical_usages:
        critical_points = max(critical_points, 20)
        critical_detail.append(f"critical usage: {', '.join(sorted(critical_usages))}")
    if critical_points and usage_count > 0:
        signals.append(
            Signal(
                "critical_path_usage",
                critical_points,
                "; ".join(critical_detail),
            )
        )

    score = float(max(0, min(100, sum(s.points for s in signals))))
    level = rules.score_to_level(score)

    if enriched.vulnerabilities:
        finding_type = "vulnerability"
    elif gap in ("major", "minor", "patch"):
        finding_type = "outdated_dependency"
    else:
        finding_type = "dependency_review"

    confidence = 0.5
    if dep.current_version:
        confidence += 0.2
    if enriched.latest_version:
        confidence += 0.1
    if notes.strip():
        confidence += 0.1
    if usage_count > 0:
        confidence += 0.1
    confidence = round(min(confidence, 0.95), 2)

    title = _build_title(dep.package_name, gap, enriched, worst_severity)
    summary = _build_summary(dep.package_name, gap, enriched, usage_count)
    action = _build_action(dep.package_name, gap, enriched)

    return RiskAssessment(
        package_name=dep.package_name,
        risk_score=score,
        risk_level=level,
        finding_type=finding_type,
        title=title,
        summary=summary,
        recommended_action=action,
        confidence=confidence,
        signals=signals,
    )


def _build_title(
    package: str, gap: str, enriched: EnrichedDependency, worst_severity: str | None
) -> str:
    if enriched.vulnerabilities:
        severity = worst_severity or "unknown severity"
        return f"{package}: known {severity} vulnerability in installed version"
    if gap == "major":
        return (
            f"{package}: major upgrade available "
            f"({enriched.dependency.current_version} -> {enriched.latest_version})"
        )
    if gap in ("minor", "patch"):
        return f"{package}: {gap} update available"
    return f"{package}: dependency review"


def _build_summary(package: str, gap: str, enriched: EnrichedDependency, usage_count: int) -> str:
    parts = []
    if gap in ("major", "minor", "patch"):
        parts.append(
            f"{package} {enriched.dependency.current_version or 'unknown'} is behind the "
            f"latest release {enriched.latest_version} ({gap} update)."
        )
    if enriched.vulnerabilities:
        ids = ", ".join(v.osv_id for v in enriched.vulnerabilities[:3])
        parts.append(f"Known advisories: {ids}.")
    parts.append(
        f"Detected in {usage_count} usage location(s) in this repository."
        if usage_count
        else "No direct usage was detected in scanned files."
    )
    return " ".join(parts)


def _build_action(package: str, gap: str, enriched: EnrichedDependency) -> str:
    vulns_fixed = [v.fixed_version for v in enriched.vulnerabilities if v.fixed_version]
    if vulns_fixed:
        return f"Upgrade {package} to at least {vulns_fixed[0]} to resolve known advisories."
    if gap == "major":
        return (
            f"Plan a staged major upgrade of {package} to {enriched.latest_version}; "
            "review the migration guide and test critical paths first."
        )
    if gap in ("minor", "patch"):
        return f"Upgrade {package} to {enriched.latest_version} in the next maintenance window."
    return f"No action required for {package} at this time."


def assess_all(
    enriched_dependencies: list[EnrichedDependency],
    usages: list[UsageRecord],
) -> list[RiskAssessment]:
    usage_map: dict[str, list[UsageRecord]] = {}
    for usage in usages:
        usage_map.setdefault(usage.package_name, []).append(usage)

    assessments = [
        assess_dependency(item, usage_map.get(item.dependency.package_name, []))
        for item in enriched_dependencies
    ]
    assessments.sort(key=lambda a: a.risk_score, reverse=True)
    return assessments
