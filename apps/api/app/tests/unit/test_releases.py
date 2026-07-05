import respx

from app.services.github.client import GitHubClient
from app.services.releases.github_releases import fetch_releases

RELEASES_JSON = [
    {
        "tag_name": "v15.3.1",
        "name": "v15.3.1",
        "body": "## Breaking changes\n- removed legacy API",
        "html_url": "https://github.com/vercel/next.js/releases/tag/v15.3.1",
        "published_at": "2026-04-01T00:00:00Z",
        "draft": False,
    },
    {
        "tag_name": "v15.3.0-draft",
        "draft": True,
    },
    {
        "tag_name": "v15.3.0",
        "name": None,
        "body": None,
        "html_url": "https://github.com/vercel/next.js/releases/tag/v15.3.0",
        "published_at": "2026-03-20T00:00:00Z",
        "draft": False,
    },
]


@respx.mock
def test_fetch_releases_skips_drafts() -> None:
    respx.get("https://api.github.com/repos/vercel/next.js/releases").respond(json=RELEASES_JSON)
    with GitHubClient(token="") as client:
        releases = fetch_releases(client, "vercel", "next.js", limit=5)
    assert [r.tag for r in releases] == ["v15.3.1", "v15.3.0"]
    assert "Breaking changes" in (releases[0].body or "")


@respx.mock
def test_fetch_releases_missing_repo_returns_empty() -> None:
    respx.get("https://api.github.com/repos/gone/gone/releases").respond(status_code=404)
    with GitHubClient(token="") as client:
        assert fetch_releases(client, "gone", "gone") == []
