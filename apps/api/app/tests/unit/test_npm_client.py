import pytest
import respx

from app.core.errors import NotFoundError
from app.services.npm.client import NpmClient, parse_github_repo_from_url

NPM_DOC = {
    "name": "next",
    "description": "The React Framework",
    "dist-tags": {"latest": "15.3.1"},
    "repository": {"type": "git", "url": "git+https://github.com/vercel/next.js.git"},
    "homepage": "https://nextjs.org",
    "time": {"15.3.1": "2026-04-01T00:00:00.000Z"},
}


@respx.mock
def test_get_package_info() -> None:
    respx.get("https://registry.npmjs.org/next").respond(json=NPM_DOC)
    with NpmClient() as client:
        info = client.get_package_info("next")
    assert info.latest_version == "15.3.1"
    assert info.repository_url == "git+https://github.com/vercel/next.js.git"
    assert info.latest_published_at == "2026-04-01T00:00:00.000Z"


@respx.mock
def test_missing_package_raises_not_found() -> None:
    respx.get("https://registry.npmjs.org/nope-not-real").respond(status_code=404)
    with NpmClient() as client, pytest.raises(NotFoundError):
        client.get_package_info("nope-not-real")


@respx.mock
def test_scoped_package_and_string_repository() -> None:
    respx.get("https://registry.npmjs.org/@prisma/client").respond(
        json={
            "name": "@prisma/client",
            "dist-tags": {"latest": "5.10.0"},
            "repository": "github:prisma/prisma",
        }
    )
    with NpmClient() as client:
        info = client.get_package_info("@prisma/client")
    assert info.latest_version == "5.10.0"


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("git+https://github.com/vercel/next.js.git", ("vercel", "next.js")),
        ("https://github.com/prisma/prisma", ("prisma", "prisma")),
        ("git://github.com/colinhacks/zod.git", ("colinhacks", "zod")),
        ("https://github.com/stripe/stripe-node#main", ("stripe", "stripe-node")),
        ("https://gitlab.com/owner/repo", None),
        (None, None),
        ("", None),
    ],
)
def test_parse_github_repo_from_url(url: str | None, expected: tuple[str, str] | None) -> None:
    assert parse_github_repo_from_url(url) == expected
