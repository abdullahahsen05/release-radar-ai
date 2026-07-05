import base64

import httpx
import pytest
import respx

from app.core.errors import ExternalServiceError, NotFoundError
from app.services.github.client import GitHubClient
from app.services.github.fetcher import fetch_repo_snapshot

REPO_JSON = {
    "name": "demo",
    "owner": {"login": "example"},
    "default_branch": "main",
    "description": "demo repo",
    "stargazers_count": 42,
    "archived": False,
}

TREE_JSON = {
    "truncated": False,
    "tree": [
        {"path": "package.json", "type": "blob", "size": 300, "sha": "a1"},
        {"path": "src/index.ts", "type": "blob", "size": 100, "sha": "a2"},
        {"path": "src", "type": "tree", "sha": "a3"},
        {"path": "node_modules/x/package.json", "type": "blob", "size": 50, "sha": "a4"},
    ],
}


def _content_response(text: str, sha: str = "abc") -> dict[str, object]:
    return {
        "content": base64.b64encode(text.encode()).decode(),
        "encoding": "base64",
        "sha": sha,
    }


@respx.mock
def test_get_repo_metadata() -> None:
    respx.get("https://api.github.com/repos/example/demo").respond(json=REPO_JSON)
    with GitHubClient(token="") as client:
        meta = client.get_repo_metadata("example", "demo")
    assert meta.default_branch == "main"
    assert meta.stars == 42


@respx.mock
def test_missing_repo_raises_not_found() -> None:
    respx.get("https://api.github.com/repos/example/gone").respond(status_code=404)
    with GitHubClient(token="") as client, pytest.raises(NotFoundError):
        client.get_repo_metadata("example", "gone")


@respx.mock
def test_get_tree_filters_blobs() -> None:
    respx.get("https://api.github.com/repos/example/demo/git/trees/main").respond(json=TREE_JSON)
    with GitHubClient(token="") as client:
        tree = client.get_tree("example", "demo", "main")
    assert [e.path for e in tree] == [
        "package.json",
        "src/index.ts",
        "node_modules/x/package.json",
    ]


@respx.mock
def test_rate_limit_is_retried() -> None:
    route = respx.get("https://api.github.com/repos/example/demo")
    route.side_effect = [
        httpx.Response(429, json={"message": "rate limited"}),
        httpx.Response(200, json=REPO_JSON),
    ]
    with GitHubClient(token="") as client:
        meta = client.get_repo_metadata("example", "demo")
    assert meta.name == "demo"
    assert route.call_count == 2


@respx.mock
def test_server_error_exhausts_retries() -> None:
    respx.get("https://api.github.com/repos/example/demo").respond(status_code=500)
    with GitHubClient(token="") as client, pytest.raises(ExternalServiceError):
        client.get_repo_metadata("example", "demo")


@respx.mock
def test_fetch_repo_snapshot_selects_and_hashes() -> None:
    respx.get("https://api.github.com/repos/example/demo").respond(json=REPO_JSON)
    respx.get("https://api.github.com/repos/example/demo/git/trees/main").respond(json=TREE_JSON)
    respx.get("https://api.github.com/repos/example/demo/contents/package.json").respond(
        json=_content_response('{"name": "demo"}')
    )
    respx.get("https://api.github.com/repos/example/demo/contents/src/index.ts").respond(
        json=_content_response("export {}")
    )

    with GitHubClient(token="") as client:
        snapshot = fetch_repo_snapshot(client, "example", "demo")

    assert snapshot.ref == "main"
    assert {f.path for f in snapshot.files} == {"package.json", "src/index.ts"}
    manifest = next(f for f in snapshot.files if f.path == "package.json")
    assert manifest.file_type == "manifest"
    assert len(manifest.content_hash) == 64


@respx.mock
def test_fetch_repo_snapshot_skips_failed_files() -> None:
    respx.get("https://api.github.com/repos/example/demo").respond(json=REPO_JSON)
    respx.get("https://api.github.com/repos/example/demo/git/trees/main").respond(json=TREE_JSON)
    respx.get("https://api.github.com/repos/example/demo/contents/package.json").respond(
        json=_content_response('{"name": "demo"}')
    )
    respx.get("https://api.github.com/repos/example/demo/contents/src/index.ts").respond(
        json={"encoding": "none"}
    )

    with GitHubClient(token="") as client:
        snapshot = fetch_repo_snapshot(client, "example", "demo")

    assert {f.path for f in snapshot.files} == {"package.json"}
