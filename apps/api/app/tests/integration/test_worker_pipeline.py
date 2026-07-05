import base64
import json
import uuid

import httpx
import pytest
import respx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ExternalServiceError
from app.models import (
    Dependency,
    DependencyUsage,
    Repo,
    Report,
    RiskFinding,
    ScanJob,
    Vulnerability,
)
from app.models.evidence import EvidenceChunk
from app.models.scan_job import ScanStatus
from app.services.github.client import GitHubClient
from app.services.npm.client import NpmClient
from app.services.osv.client import OsvClient
from app.services.providers.mock import MockEmbeddingProvider, MockLLMProvider
from app.tests.integration.conftest import requires_database
from app.workers.pipeline import run_pipeline
from app.workers.scan_worker import claim_next_job

PACKAGE_JSON = json.dumps(
    {
        "name": "demo-app",
        "dependencies": {"next": "^13.4.0", "stripe": "^12.0.0"},
    }
)

BILLING_ROUTE = (
    'import Stripe from "stripe";\n'
    "const stripe = new Stripe(key);\n"
    "export async function POST() {\n"
    "  return stripe.checkout.sessions.create({});\n"
    "}\n"
)


def _b64(text: str) -> dict[str, object]:
    return {"content": base64.b64encode(text.encode()).decode(), "encoding": "base64", "sha": "s"}


def _mock_external_apis() -> None:
    respx.get("https://api.github.com/repos/example/pipeline-repo").respond(
        json={
            "name": "pipeline-repo",
            "owner": {"login": "example"},
            "default_branch": "main",
            "stargazers_count": 1,
            "archived": False,
        }
    )
    respx.get("https://api.github.com/repos/example/pipeline-repo/git/trees/main").respond(
        json={
            "truncated": False,
            "tree": [
                {"path": "package.json", "type": "blob", "size": 200, "sha": "a"},
                {"path": "app/api/billing/route.ts", "type": "blob", "size": 150, "sha": "b"},
            ],
        }
    )
    respx.get("https://api.github.com/repos/example/pipeline-repo/contents/package.json").respond(
        json=_b64(PACKAGE_JSON)
    )
    respx.get(
        "https://api.github.com/repos/example/pipeline-repo/contents/app/api/billing/route.ts"
    ).respond(json=_b64(BILLING_ROUTE))

    respx.get("https://registry.npmjs.org/next").respond(
        json={
            "name": "next",
            "dist-tags": {"latest": "15.3.1"},
            "description": "The React Framework",
            "repository": {"url": "git+https://github.com/vercel/next.js.git"},
        }
    )
    respx.get("https://registry.npmjs.org/stripe").respond(
        json={
            "name": "stripe",
            "dist-tags": {"latest": "14.0.0"},
            "description": "Stripe API wrapper",
        }
    )
    respx.get("https://api.github.com/repos/vercel/next.js/releases").respond(
        json=[
            {
                "tag_name": "v15.0.0",
                "name": "Next.js 15",
                "body": "## Breaking changes\nMiddleware API changed; see migration guide.",
                "html_url": "https://github.com/vercel/next.js/releases/tag/v15.0.0",
                "published_at": "2026-01-01T00:00:00Z",
                "draft": False,
            }
        ]
    )
    respx.post("https://api.osv.dev/v1/query").mock(side_effect=_osv_response)


def _osv_response(request: httpx.Request) -> httpx.Response:
    body = json.loads(request.content)
    if body["package"]["name"] == "next":
        return httpx.Response(
            200,
            json={
                "vulns": [
                    {
                        "id": "GHSA-test-next",
                        "summary": "Next.js DoS vulnerability",
                        "database_specific": {"severity": "HIGH"},
                        "affected": [
                            {
                                "package": {"name": "next", "ecosystem": "npm"},
                                "ranges": [
                                    {
                                        "type": "SEMVER",
                                        "events": [
                                            {"introduced": "13.0.0"},
                                            {"fixed": "13.5.0"},
                                        ],
                                    }
                                ],
                            }
                        ],
                        "references": [{"url": "https://github.com/advisories/GHSA-test-next"}],
                    }
                ]
            },
        )
    return httpx.Response(200, json={})


def _clear_intel_cache(db_session: Session) -> None:
    """Drop cached intel for packages used here so respx mocks are actually hit.

    The cache lives in the shared dev database and may hold real API responses
    from previous live scans; the deletion rolls back with the test transaction.
    """
    from sqlalchemy import delete, or_

    from app.models.api_cache import ApiCache

    db_session.execute(
        delete(ApiCache).where(
            or_(
                ApiCache.cache_key.in_(["npm:next", "npm:stripe"]),
                ApiCache.cache_key.like("osv:next@%"),
                ApiCache.cache_key.like("osv:stripe@%"),
                ApiCache.cache_key == "gh_releases:vercel/next.js",
            )
        )
    )
    db_session.flush()


def _create_scan(db_session: Session) -> ScanJob:
    repo = Repo(
        owner="example", name="pipeline-repo", url="https://github.com/example/pipeline-repo"
    )
    db_session.add(repo)
    db_session.flush()
    scan = ScanJob(repo_id=repo.id, branch="main")
    db_session.add(scan)
    db_session.commit()
    return scan


def _run(db_session: Session, scan_id: uuid.UUID) -> None:
    with GitHubClient(token="") as github, NpmClient() as npm, OsvClient() as osv:
        run_pipeline(
            db_session,
            scan_id,
            github=github,
            npm=npm,
            osv=osv,
            embedding_provider=MockEmbeddingProvider(),
            llm_provider=MockLLMProvider(),
        )


@requires_database
@respx.mock
def test_full_pipeline_with_mocked_apis(db_session: Session) -> None:
    _mock_external_apis()
    _clear_intel_cache(db_session)
    scan = _create_scan(db_session)

    _run(db_session, scan.id)

    assert scan.completed_steps == scan.total_steps

    deps = list(
        db_session.execute(select(Dependency).where(Dependency.scan_id == scan.id)).scalars()
    )
    assert {d.package_name for d in deps} == {"next", "stripe"}
    next_dep = next(d for d in deps if d.package_name == "next")
    assert next_dep.latest_version == "15.3.1"

    vulns = list(
        db_session.execute(
            select(Vulnerability).where(Vulnerability.dependency_id == next_dep.id)
        ).scalars()
    )
    assert vulns and vulns[0].osv_id == "GHSA-test-next"

    usages = list(
        db_session.execute(
            select(DependencyUsage).where(DependencyUsage.dependency_id.in_([d.id for d in deps]))
        ).scalars()
    )
    usage_types = {u.usage_type for u in usages}
    assert "import" in usage_types
    assert "stripe_checkout" in usage_types

    evidence_count = db_session.execute(
        select(func.count()).select_from(EvidenceChunk).where(EvidenceChunk.scan_id == scan.id)
    ).scalar_one()
    assert evidence_count > 0

    findings = list(
        db_session.execute(select(RiskFinding).where(RiskFinding.scan_id == scan.id)).scalars()
    )
    assert len(findings) == 2
    next_finding = next(f for f in findings if f.dependency_id == next_dep.id)
    assert next_finding.finding_type == "vulnerability"
    assert next_finding.risk_level in ("high", "critical")

    report = db_session.execute(select(Report).where(Report.scan_id == scan.id)).scalar_one()
    assert "next" in (report.markdown_report or "")


@requires_database
@respx.mock
def test_pipeline_is_idempotent_on_retry(db_session: Session) -> None:
    _mock_external_apis()
    _clear_intel_cache(db_session)
    scan = _create_scan(db_session)

    _run(db_session, scan.id)
    _run(db_session, scan.id)  # simulated retry

    dep_count = db_session.execute(
        select(func.count()).select_from(Dependency).where(Dependency.scan_id == scan.id)
    ).scalar_one()
    assert dep_count == 2  # no duplicates

    finding_count = db_session.execute(
        select(func.count()).select_from(RiskFinding).where(RiskFinding.scan_id == scan.id)
    ).scalar_one()
    assert finding_count == 2


@requires_database
@respx.mock
def test_pipeline_failure_propagates(db_session: Session) -> None:
    respx.get("https://api.github.com/repos/example/pipeline-repo").respond(status_code=500)
    scan = _create_scan(db_session)

    with pytest.raises(ExternalServiceError):
        _run(db_session, scan.id)


@requires_database
def test_claim_next_job_claims_oldest_queued(db_session: Session) -> None:
    scan = _create_scan(db_session)

    claimed = claim_next_job(db_session)
    assert claimed == scan.id
    db_session.refresh(scan)
    assert scan.status == ScanStatus.RUNNING
    assert scan.started_at is not None

    assert claim_next_job(db_session) is None
