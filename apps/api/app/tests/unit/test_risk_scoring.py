from app.services.intel import EnrichedDependency
from app.services.npm.client import NpmPackageInfo
from app.services.osv.client import OsvVulnerability
from app.services.releases.github_releases import ReleaseInfo
from app.services.risk.scoring import assess_all, assess_dependency, parse_semver, update_type
from app.services.scanner.dependencies import ParsedDependency
from app.services.scanner.usage_scanner import UsageRecord


def _dep(
    name: str = "pkg",
    current: str | None = "1.0.0",
    category: str | None = None,
    dependency_type: str = "dependencies",
) -> ParsedDependency:
    return ParsedDependency(
        package_name=name,
        current_version=current,
        spec=f"^{current}" if current else "*",
        dependency_type=dependency_type,
        category=category,
        source_file="package.json",
    )


def _npm(latest: str) -> NpmPackageInfo:
    return NpmPackageInfo(
        name="pkg",
        latest_version=latest,
        repository_url=None,
        homepage=None,
        description="test package",
        latest_published_at=None,
    )


def _usage(name: str, usage_type: str = "import", count: int = 1) -> list[UsageRecord]:
    return [
        UsageRecord(
            package_name=name,
            file_path=f"src/file{i}.ts",
            line_start=1,
            line_end=1,
            snippet="import x",
            usage_type=usage_type,
        )
        for i in range(count)
    ]


def test_parse_semver() -> None:
    assert parse_semver("13.4.19") == (13, 4, 19)
    assert parse_semver("v2.0.0") == (2, 0, 0)
    assert parse_semver("1.2") == (1, 2, 0)
    assert parse_semver("1.2.3-beta.1") == (1, 2, 3)
    assert parse_semver("not-a-version") is None
    assert parse_semver(None) is None


def test_update_type() -> None:
    assert update_type("1.0.0", "2.0.0") == "major"
    assert update_type("1.0.0", "1.1.0") == "minor"
    assert update_type("1.0.0", "1.0.1") == "patch"
    assert update_type("1.0.0", "1.0.0") == "none"
    assert update_type("2.0.0", "1.0.0") == "none"
    assert update_type(None, "1.0.0") == "unknown"


def test_safe_patch_update_is_low_risk() -> None:
    enriched = EnrichedDependency(dependency=_dep(current="1.0.0"), npm_info=_npm("1.0.2"))
    result = assess_dependency(enriched, _usage("pkg"))
    assert result.risk_level in ("low", "info")
    assert result.finding_type == "outdated_dependency"


def test_major_framework_update_with_usage_is_significant() -> None:
    enriched = EnrichedDependency(
        dependency=_dep(name="next", current="13.4.0", category="framework"),
        npm_info=_npm("15.3.1"),
        releases=[
            ReleaseInfo(
                tag="v15.0.0",
                name=None,
                body="## Breaking changes\nMiddleware API changed. See the migration guide.",
                url=None,
                published_at=None,
            )
        ],
    )
    result = assess_dependency(enriched, _usage("next", count=8))
    # 20 major + 15 breaking + 10 migration + 15 usage + 15 category = 75
    assert result.risk_level in ("high", "medium")
    assert result.risk_score >= 60
    signal_names = {s.name for s in result.signals}
    assert "major_update_available" in signal_names
    assert "breaking_change_terms" in signal_names
    assert "critical_path_usage" in signal_names


def test_critical_vulnerability_scores_high_or_critical() -> None:
    enriched = EnrichedDependency(
        dependency=_dep(name="lib", current="1.0.0"),
        npm_info=_npm("1.0.5"),
        vulnerabilities=[
            OsvVulnerability(
                osv_id="GHSA-x",
                summary="RCE",
                severity="critical",
                affected_range=">=1.0.0 <1.0.5",
                fixed_version="1.0.5",
            )
        ],
    )
    result = assess_dependency(enriched, _usage("lib", count=4))
    assert result.finding_type == "vulnerability"
    assert result.risk_level in ("high", "critical")
    assert "1.0.5" in result.recommended_action


def test_unused_package_reduces_risk() -> None:
    enriched = EnrichedDependency(dependency=_dep(current="1.0.0"), npm_info=_npm("2.0.0"))
    used = assess_dependency(enriched, _usage("pkg"))
    unused = assess_dependency(enriched, [])
    assert unused.risk_score < used.risk_score
    assert any(s.name == "package_appears_unused" for s in unused.signals)


def test_payment_usage_increases_risk() -> None:
    plain = EnrichedDependency(dependency=_dep(current="1.0.0"), npm_info=_npm("2.0.0"))
    stripe = EnrichedDependency(
        dependency=_dep(name="stripe", current="1.0.0", category="payments"),
        npm_info=_npm("2.0.0"),
    )
    plain_result = assess_dependency(plain, _usage("pkg"))
    stripe_result = assess_dependency(stripe, _usage("stripe", usage_type="stripe_webhook"))
    assert stripe_result.risk_score > plain_result.risk_score


def test_score_is_clamped_and_explainable() -> None:
    enriched = EnrichedDependency(
        dependency=_dep(name="next", current="10.0.0", category="framework"),
        npm_info=_npm("15.0.0"),
        releases=[
            ReleaseInfo(
                tag="v15.0.0",
                name=None,
                body="Breaking change. Migration required. Deprecated APIs removed.",
                url=None,
                published_at=None,
            )
        ],
        vulnerabilities=[
            OsvVulnerability(
                osv_id="GHSA-y",
                summary="DoS",
                severity="critical",
                affected_range=None,
                fixed_version=None,
            )
        ],
    )
    result = assess_dependency(enriched, _usage("next", count=20))
    assert result.risk_score <= 100
    assert result.risk_level == "critical"
    details = result.scoring_details
    assert details["total_score"] == result.risk_score
    assert len(details["signals"]) >= 4


def test_assess_all_sorts_by_score() -> None:
    low = EnrichedDependency(dependency=_dep(name="low-pkg"), npm_info=_npm("1.0.1"))
    high = EnrichedDependency(
        dependency=_dep(name="high-pkg", category="payments"),
        npm_info=_npm("2.0.0"),
        vulnerabilities=[
            OsvVulnerability(
                osv_id="GHSA-z",
                summary="bad",
                severity="high",
                affected_range=None,
                fixed_version=None,
            )
        ],
    )
    results = assess_all([low, high], _usage("high-pkg", count=3))
    assert results[0].package_name == "high-pkg"
    assert results[0].risk_score >= results[1].risk_score
