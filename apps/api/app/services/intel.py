from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ExternalServiceError, NotFoundError
from app.core.logging import get_logger
from app.services.cache.repository import (
    GITHUB_RELEASES_TTL,
    NPM_TTL,
    OSV_TTL,
    cache_get,
    cache_set,
)
from app.services.github.client import GitHubClient
from app.services.npm.client import NpmClient, NpmPackageInfo, parse_github_repo_from_url
from app.services.osv.client import OsvClient, OsvVulnerability
from app.services.releases.github_releases import ReleaseInfo, fetch_releases
from app.services.scanner.dependencies import ParsedDependency

logger = get_logger(__name__)


@dataclass
class EnrichedDependency:
    dependency: ParsedDependency
    npm_info: NpmPackageInfo | None = None
    releases: list[ReleaseInfo] = field(default_factory=list)
    vulnerabilities: list[OsvVulnerability] = field(default_factory=list)

    @property
    def latest_version(self) -> str | None:
        return self.npm_info.latest_version if self.npm_info else None


def _get_npm_info(session: Session, npm: NpmClient, package_name: str) -> NpmPackageInfo | None:
    cache_key = f"npm:{package_name}"
    cached = cache_get(session, cache_key)
    if cached is not None:
        return NpmPackageInfo.from_dict(cached)
    try:
        info = npm.get_package_info(package_name)
    except (NotFoundError, ExternalServiceError):
        logger.warning("npm_lookup_failed", package=package_name)
        return None
    cache_set(session, cache_key, info.to_dict(), NPM_TTL)
    return info


def _get_releases(
    session: Session, github: GitHubClient, owner: str, name: str, limit: int
) -> list[ReleaseInfo]:
    cache_key = f"gh_releases:{owner}/{name}"
    cached = cache_get(session, cache_key)
    if cached is not None:
        return [ReleaseInfo.from_dict(item) for item in cached.get("releases", [])]
    try:
        releases = fetch_releases(github, owner, name, limit=limit)
    except ExternalServiceError:
        logger.warning("github_releases_failed", repo=f"{owner}/{name}")
        return []
    cache_set(
        session,
        cache_key,
        {"releases": [r.to_dict() for r in releases]},
        GITHUB_RELEASES_TTL,
    )
    return releases


def _get_vulnerabilities(
    session: Session, osv: OsvClient, package_name: str, version: str | None
) -> list[OsvVulnerability]:
    cache_key = f"osv:{package_name}@{version or 'any'}"
    cached = cache_get(session, cache_key)
    if cached is not None:
        return [OsvVulnerability.from_dict(item) for item in cached.get("vulns", [])]
    try:
        vulns = osv.query_package(package_name, version)
    except ExternalServiceError:
        logger.warning("osv_query_failed", package=package_name)
        return []
    cache_set(session, cache_key, {"vulns": [v.to_dict() for v in vulns]}, OSV_TTL)
    return vulns


def enrich_dependencies(
    session: Session,
    dependencies: list[ParsedDependency],
    *,
    npm: NpmClient,
    github: GitHubClient,
    osv: OsvClient,
) -> list[EnrichedDependency]:
    """Enrich dependencies with npm metadata, GitHub releases, and OSV data.

    All lookups go through the DB cache so repeated scans stay cheap.
    """
    settings = get_settings()
    enriched: list[EnrichedDependency] = []

    for dep in dependencies:
        item = EnrichedDependency(dependency=dep)
        item.npm_info = _get_npm_info(session, npm, dep.package_name)

        if item.npm_info is not None:
            repo_ref = parse_github_repo_from_url(
                item.npm_info.repository_url
            ) or parse_github_repo_from_url(item.npm_info.homepage)
            if repo_ref is not None:
                item.releases = _get_releases(
                    session,
                    github,
                    repo_ref[0],
                    repo_ref[1],
                    settings.max_release_sources_per_dependency,
                )

        item.vulnerabilities = _get_vulnerabilities(
            session, osv, dep.package_name, dep.current_version
        )
        enriched.append(item)

    logger.info(
        "dependencies_enriched",
        count=len(enriched),
        with_vulns=sum(1 for e in enriched if e.vulnerabilities),
    )
    return enriched
