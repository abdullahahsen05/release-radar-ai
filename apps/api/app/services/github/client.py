import base64
from dataclasses import dataclass
from typing import Any

import httpx
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from app.core.config import get_settings
from app.core.errors import ExternalServiceError, NotFoundError
from app.core.http import create_http_client
from app.core.logging import get_logger

logger = get_logger(__name__)

GITHUB_API_BASE = "https://api.github.com"


@dataclass(frozen=True)
class RepoMetadata:
    owner: str
    name: str
    default_branch: str
    description: str | None
    stars: int
    archived: bool


@dataclass(frozen=True)
class TreeEntry:
    path: str
    size: int
    sha: str


@dataclass(frozen=True)
class FetchedFile:
    path: str
    content: str
    sha: str


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.TransportError):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        if status in (429, 500, 502, 503, 504):
            return True
        # Secondary rate limit responses use 403 with a Retry-After header.
        if status == 403 and "retry-after" in exc.response.headers:
            return True
    return False


_retry_policy = retry(
    retry=retry_if_exception(_is_retryable),
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=1, min=1, max=30),
    reraise=True,
)


class GitHubClient:
    """Minimal GitHub REST client for public repository scanning."""

    def __init__(self, token: str | None = None, timeout: float | None = None) -> None:
        settings = get_settings()
        self._token = token if token is not None else settings.github_token
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "release-radar",
        }
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        self._client = create_http_client(
            base_url=GITHUB_API_BASE,
            headers=headers,
            timeout=timeout or settings.external_api_timeout_seconds,
            follow_redirects=True,  # e.g. renamed/moved repos return 301
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "GitHubClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    @_retry_policy
    def _get(self, path: str, **params: Any) -> httpx.Response:
        response = self._client.get(path, params=params or None)
        if response.status_code == 404:
            raise NotFoundError("GitHub resource not found", details={"path": path})
        response.raise_for_status()
        return response

    def get_repo_metadata(self, owner: str, name: str) -> RepoMetadata:
        try:
            data = self._get(f"/repos/{owner}/{name}").json()
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                "GitHub repository lookup failed", details={"repo": f"{owner}/{name}"}
            ) from exc
        return RepoMetadata(
            owner=data["owner"]["login"],
            name=data["name"],
            default_branch=data.get("default_branch") or "main",
            description=data.get("description"),
            stars=int(data.get("stargazers_count") or 0),
            archived=bool(data.get("archived")),
        )

    def get_tree(self, owner: str, name: str, ref: str) -> list[TreeEntry]:
        """Fetch the full recursive file tree for a ref (blobs only)."""
        try:
            data = self._get(f"/repos/{owner}/{name}/git/trees/{ref}", recursive="1").json()
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                "GitHub tree fetch failed", details={"repo": f"{owner}/{name}", "ref": ref}
            ) from exc
        if data.get("truncated"):
            logger.warning("github_tree_truncated", repo=f"{owner}/{name}", ref=ref)
        return [
            TreeEntry(path=item["path"], size=int(item.get("size") or 0), sha=item["sha"])
            for item in data.get("tree", [])
            if item.get("type") == "blob"
        ]

    def get_file_content(self, owner: str, name: str, path: str, ref: str) -> FetchedFile:
        try:
            data = self._get(f"/repos/{owner}/{name}/contents/{path}", ref=ref).json()
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                "GitHub file fetch failed", details={"repo": f"{owner}/{name}", "path": path}
            ) from exc
        if data.get("encoding") != "base64" or "content" not in data:
            raise ExternalServiceError("Unexpected GitHub content response", details={"path": path})
        try:
            content = base64.b64decode(data["content"]).decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ExternalServiceError(
                "File is not valid UTF-8 text", details={"path": path}
            ) from exc
        return FetchedFile(path=path, content=content, sha=data["sha"])
