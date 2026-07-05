import re
from dataclasses import dataclass

from app.core.errors import InvalidRepoURLError

# owner: alphanumeric + hyphens (no leading/trailing hyphen enforced loosely)
# repo: alphanumeric, hyphens, underscores, dots
_GITHUB_URL_RE = re.compile(
    r"^(?:https?://)?(?:www\.)?github\.com/"
    r"(?P<owner>[A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/"
    r"(?P<name>[A-Za-z0-9._-]{1,100}?)"
    r"(?:\.git)?/?$"
)

_RESERVED_OWNERS = {"features", "topics", "collections", "trending", "sponsors", "marketplace"}


@dataclass(frozen=True)
class GitHubRepoRef:
    owner: str
    name: str

    @property
    def url(self) -> str:
        return f"https://github.com/{self.owner}/{self.name}"

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.name}"


def parse_github_url(repo_url: str) -> GitHubRepoRef:
    """Parse and validate a public GitHub repository URL.

    Raises InvalidRepoURLError for anything that is not a plain
    https://github.com/{owner}/{repo} style URL.
    """
    candidate = repo_url.strip()
    if not candidate:
        raise InvalidRepoURLError("Repository URL is required")

    match = _GITHUB_URL_RE.match(candidate)
    if not match:
        raise InvalidRepoURLError(
            "Only public GitHub repository URLs like https://github.com/owner/repo are supported",
            details={"repo_url": repo_url},
        )

    owner = match.group("owner")
    name = match.group("name")
    if owner.lower() in _RESERVED_OWNERS:
        raise InvalidRepoURLError(
            "URL does not point to a repository", details={"repo_url": repo_url}
        )

    return GitHubRepoRef(owner=owner, name=name)
