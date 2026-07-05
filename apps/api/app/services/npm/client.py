import re
from dataclasses import asdict, dataclass
from typing import Any

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from app.core.config import get_settings
from app.core.errors import ExternalServiceError, NotFoundError
from app.core.http import create_http_client
from app.core.logging import get_logger

logger = get_logger(__name__)

NPM_REGISTRY_BASE = "https://registry.npmjs.org"

_GITHUB_REPO_URL_RE = re.compile(
    r"github\.com[:/](?P<owner>[A-Za-z0-9-]+)/(?P<name>[A-Za-z0-9._-]+?)(?:\.git)?(?:[#/].*)?$"
)


@dataclass(frozen=True)
class NpmPackageInfo:
    name: str
    latest_version: str | None
    repository_url: str | None
    homepage: str | None
    description: str | None
    latest_published_at: str | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "NpmPackageInfo":
        return cls(**data)


def parse_github_repo_from_url(url: str | None) -> tuple[str, str] | None:
    """Extract (owner, name) from an npm repository/homepage URL if it is GitHub."""
    if not url:
        return None
    match = _GITHUB_REPO_URL_RE.search(url)
    if not match:
        return None
    return match.group("owner"), match.group("name")


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.TransportError):
        return True
    return isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in (
        429,
        500,
        502,
        503,
        504,
    )


class NpmClient:
    """Read-only client for the public npm registry."""

    def __init__(self, timeout: float | None = None) -> None:
        settings = get_settings()
        self._client = create_http_client(
            base_url=NPM_REGISTRY_BASE,
            headers={"User-Agent": "release-radar"},
            timeout=timeout or settings.external_api_timeout_seconds,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "NpmClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    @retry(
        retry=retry_if_exception(_is_retryable),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=1, min=1, max=30),
        reraise=True,
    )
    def _get(self, path: str) -> httpx.Response:
        response = self._client.get(path)
        if response.status_code == 404:
            raise NotFoundError("npm package not found", details={"path": path})
        response.raise_for_status()
        return response

    def get_package_info(self, package_name: str) -> NpmPackageInfo:
        try:
            data = self._get(f"/{package_name}").json()
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                "npm registry lookup failed", details={"package": package_name}
            ) from exc

        latest = None
        dist_tags = data.get("dist-tags")
        if isinstance(dist_tags, dict):
            latest = dist_tags.get("latest")

        repository_url = None
        repository = data.get("repository")
        if isinstance(repository, dict):
            repository_url = repository.get("url")
        elif isinstance(repository, str):
            repository_url = repository

        published_at = None
        time_info = data.get("time")
        if isinstance(time_info, dict) and latest:
            published_at = time_info.get(latest)

        return NpmPackageInfo(
            name=data.get("name") or package_name,
            latest_version=latest,
            repository_url=repository_url,
            homepage=data.get("homepage"),
            description=data.get("description"),
            latest_published_at=published_at,
        )
