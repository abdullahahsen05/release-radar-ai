import pytest

from app.core.errors import InvalidRepoURLError
from app.services.github.parser import parse_github_url


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/vercel/next.js",
        "http://github.com/vercel/next.js",
        "https://www.github.com/vercel/next.js",
        "github.com/vercel/next.js",
        "https://github.com/vercel/next.js/",
        "https://github.com/vercel/next.js.git",
        "  https://github.com/vercel/next.js  ",
    ],
)
def test_parse_valid_urls(url: str) -> None:
    ref = parse_github_url(url)
    assert ref.owner == "vercel"
    assert ref.name == "next.js"
    assert ref.url == "https://github.com/vercel/next.js"
    assert ref.full_name == "vercel/next.js"


@pytest.mark.parametrize(
    "url",
    [
        "",
        "   ",
        "https://gitlab.com/owner/repo",
        "https://github.com/owner",
        "https://github.com/owner/repo/tree/main",
        "https://github.com/owner/repo/pull/1",
        "not a url",
        "ftp://github.com/owner/repo",
        "https://github.com/trending/python",
        "https://evil.com/github.com/owner/repo",
    ],
)
def test_parse_invalid_urls(url: str) -> None:
    with pytest.raises(InvalidRepoURLError):
        parse_github_url(url)


def test_git_suffix_stripped_once() -> None:
    ref = parse_github_url("https://github.com/owner/repo.git")
    assert ref.name == "repo"
