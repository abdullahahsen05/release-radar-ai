from dataclasses import asdict, dataclass
from typing import Any

import httpx

from app.core.errors import ExternalServiceError, NotFoundError
from app.core.logging import get_logger
from app.services.github.client import GitHubClient

logger = get_logger(__name__)


@dataclass(frozen=True)
class ReleaseInfo:
    tag: str
    name: str | None
    body: str | None
    url: str | None
    published_at: str | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ReleaseInfo":
        return cls(**data)


def fetch_releases(
    client: GitHubClient, owner: str, name: str, *, limit: int = 5
) -> list[ReleaseInfo]:
    """Fetch the most recent GitHub releases for a package repository."""
    try:
        response = client._get(f"/repos/{owner}/{name}/releases", per_page=str(limit))
    except NotFoundError:
        return []
    except httpx.HTTPError as exc:
        raise ExternalServiceError(
            "GitHub releases fetch failed", details={"repo": f"{owner}/{name}"}
        ) from exc

    releases: list[ReleaseInfo] = []
    for item in response.json():
        if not isinstance(item, dict) or item.get("draft"):
            continue
        releases.append(
            ReleaseInfo(
                tag=str(item.get("tag_name") or ""),
                name=item.get("name"),
                body=(item.get("body") or "")[:20_000] or None,
                url=item.get("html_url"),
                published_at=item.get("published_at"),
            )
        )
        if len(releases) >= limit:
            break
    return releases
