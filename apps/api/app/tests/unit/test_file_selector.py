from app.services.github.file_selector import classify_path, select_files


def test_classify_manifest_and_lockfiles() -> None:
    assert classify_path("package.json") == "manifest"
    assert classify_path("apps/web/package.json") == "manifest"
    assert classify_path("package-lock.json") == "lockfile"
    assert classify_path("pnpm-lock.yaml") == "lockfile"
    assert classify_path("yarn.lock") == "lockfile"


def test_classify_config_and_workflows() -> None:
    assert classify_path("tsconfig.json") == "config"
    assert classify_path("next.config.js") == "config"
    assert classify_path("next.config.mjs") == "config"
    assert classify_path(".github/workflows/ci.yml") == "workflow"


def test_classify_source_files() -> None:
    assert classify_path("app/api/billing/route.ts") == "source"
    assert classify_path("pages/index.tsx") == "source"
    assert classify_path("src/lib/db.ts") == "source"
    assert classify_path("components/Button.jsx") == "source"
    assert classify_path("middleware.ts") == "source"


def test_classify_excludes_irrelevant_paths() -> None:
    assert classify_path("node_modules/react/package.json") is None
    assert classify_path(".next/build-manifest.json") is None
    assert classify_path("dist/app.js") is None
    assert classify_path("README.md") is None
    assert classify_path("public/logo.png") is None
    assert classify_path("random/deep/file.ts") is None


def test_select_files_prioritizes_manifests_within_caps() -> None:
    tree = [
        ("src/a.ts", 100),
        ("src/b.ts", 100),
        ("package.json", 500),
        ("package-lock.json", 2000),
    ]
    result = select_files(tree, max_files=2, max_file_size_bytes=10_000, max_total_bytes=100_000)
    assert [f.path for f in result] == ["package.json", "package-lock.json"]


def test_select_files_skips_oversized_source_files() -> None:
    tree = [("src/huge.ts", 999_999), ("src/ok.ts", 10)]
    result = select_files(tree, max_files=10, max_file_size_bytes=1000, max_total_bytes=100_000)
    assert [f.path for f in result] == ["src/ok.ts"]


def test_select_files_respects_total_byte_cap_for_source() -> None:
    tree = [("package.json", 100), ("src/a.ts", 900), ("src/b.ts", 900)]
    result = select_files(tree, max_files=10, max_file_size_bytes=1000, max_total_bytes=1000)
    paths = [f.path for f in result]
    assert "package.json" in paths
    assert "src/b.ts" not in paths
