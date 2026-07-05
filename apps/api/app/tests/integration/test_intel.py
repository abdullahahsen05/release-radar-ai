from datetime import timedelta

import respx
from sqlalchemy.orm import Session

from app.services.cache.repository import cache_get, cache_set
from app.services.github.client import GitHubClient
from app.services.intel import enrich_dependencies
from app.services.npm.client import NpmClient
from app.services.osv.client import OsvClient
from app.services.scanner.dependencies import ParsedDependency
from app.tests.integration.conftest import requires_database


@requires_database
def test_cache_set_and_get(db_session: Session) -> None:
    assert cache_get(db_session, "test:key") is None
    cache_set(db_session, "test:key", {"value": 1}, timedelta(hours=1))
    assert cache_get(db_session, "test:key") == {"value": 1}

    cache_set(db_session, "test:key", {"value": 2}, timedelta(hours=1))
    assert cache_get(db_session, "test:key") == {"value": 2}


@requires_database
def test_cache_expiry(db_session: Session) -> None:
    cache_set(db_session, "test:expired", {"value": 1}, timedelta(seconds=-10))
    assert cache_get(db_session, "test:expired") is None


def _clear_next_cache(db_session: Session) -> None:
    """Remove cached intel for 'next' left behind by live scans against the
    shared dev database; the deletion rolls back with the test transaction."""
    from sqlalchemy import delete, or_

    from app.models.api_cache import ApiCache

    db_session.execute(
        delete(ApiCache).where(
            or_(
                ApiCache.cache_key == "npm:next",
                ApiCache.cache_key.like("osv:next@%"),
                ApiCache.cache_key == "gh_releases:vercel/next.js",
            )
        )
    )
    db_session.flush()


@requires_database
@respx.mock
def test_enrich_dependencies_uses_cache(db_session: Session) -> None:
    _clear_next_cache(db_session)
    npm_route = respx.get("https://registry.npmjs.org/next").respond(
        json={
            "name": "next",
            "dist-tags": {"latest": "15.3.1"},
            "repository": {"url": "git+https://github.com/vercel/next.js.git"},
        }
    )
    releases_route = respx.get("https://api.github.com/repos/vercel/next.js/releases").respond(
        json=[]
    )
    osv_route = respx.post("https://api.osv.dev/v1/query").respond(
        json={
            "vulns": [{"id": "GHSA-1", "summary": "bad", "database_specific": {"severity": "HIGH"}}]
        }
    )

    dep = ParsedDependency(
        package_name="next",
        current_version="13.4.0",
        spec="^13.4.0",
        dependency_type="dependencies",
        category="framework",
        source_file="package.json",
    )

    with NpmClient() as npm, GitHubClient(token="") as github, OsvClient() as osv:
        first = enrich_dependencies(db_session, [dep], npm=npm, github=github, osv=osv)
        second = enrich_dependencies(db_session, [dep], npm=npm, github=github, osv=osv)

    assert first[0].latest_version == "15.3.1"
    assert first[0].vulnerabilities[0].osv_id == "GHSA-1"
    assert second[0].latest_version == "15.3.1"
    # second run served entirely from DB cache
    assert npm_route.call_count == 1
    assert releases_route.call_count == 1
    assert osv_route.call_count == 1
