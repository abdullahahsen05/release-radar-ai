import json

from app.services.github.fetcher import SnapshotFile
from app.services.scanner.categories import categorize_package
from app.services.scanner.dependencies import scan_dependencies
from app.services.scanner.lockfiles import (
    parse_package_lock,
    parse_pnpm_lock,
    parse_yarn_lock,
)
from app.services.scanner.package_json import (
    detect_package_manager,
    normalize_spec_version,
    parse_package_json,
)


def _file(path: str, content: str, file_type: str) -> SnapshotFile:
    return SnapshotFile(path=path, file_type=file_type, content=content, content_hash="x" * 64)


PACKAGE_JSON = json.dumps(
    {
        "name": "demo",
        "dependencies": {"next": "^13.4.0", "react": "18.2.0", "stripe": "~12.0.0"},
        "devDependencies": {"typescript": "^5.1.0", "react": "18.2.0"},
        "peerDependencies": {"zod": ">=3.0.0"},
        "optionalDependencies": {"fsevents": "^2.3.2"},
    }
)


def test_parse_package_json_groups() -> None:
    deps = parse_package_json(PACKAGE_JSON)
    by_name = {d.name: d for d in deps}
    assert by_name["next"].dependency_type == "dependencies"
    assert by_name["typescript"].dependency_type == "devDependencies"
    assert by_name["zod"].dependency_type == "peerDependencies"
    assert by_name["fsevents"].dependency_type == "optionalDependencies"
    # duplicate react: runtime dependencies group wins
    assert by_name["react"].dependency_type == "dependencies"
    assert len(deps) == 6


def test_parse_package_json_invalid() -> None:
    assert parse_package_json("{not json") == []
    assert parse_package_json('"just a string"') == []


def test_normalize_spec_version() -> None:
    assert normalize_spec_version("^13.4.0") == "13.4.0"
    assert normalize_spec_version("~1.2.3") == "1.2.3"
    assert normalize_spec_version(">=3.0.0 <4") == "3.0.0"
    assert normalize_spec_version("18.2.0") == "18.2.0"
    assert normalize_spec_version("*") is None
    assert normalize_spec_version("latest") is None
    assert normalize_spec_version("workspace:*") is None
    assert normalize_spec_version("file:../local") is None


def test_parse_package_lock_v3() -> None:
    lock = json.dumps(
        {
            "lockfileVersion": 3,
            "packages": {
                "": {"name": "demo"},
                "node_modules/next": {"version": "13.4.19"},
                "node_modules/@types/react": {"version": "18.2.1"},
                "node_modules/next/node_modules/postcss": {"version": "8.4.14"},
            },
        }
    )
    resolved = parse_package_lock(lock)
    assert resolved["next"] == "13.4.19"
    assert resolved["@types/react"] == "18.2.1"


def test_parse_package_lock_v1() -> None:
    lock = json.dumps({"lockfileVersion": 1, "dependencies": {"react": {"version": "18.2.0"}}})
    assert parse_package_lock(lock)["react"] == "18.2.0"


def test_parse_pnpm_lock_v9() -> None:
    lock = """
lockfileVersion: '9.0'
importers:
  .:
    dependencies:
      next:
        specifier: ^13.4.0
        version: 13.4.19(react@18.2.0)
      zod:
        specifier: ^3.21.0
        version: 3.21.4
"""
    resolved = parse_pnpm_lock(lock)
    assert resolved["next"] == "13.4.19"
    assert resolved["zod"] == "3.21.4"


def test_parse_yarn_lock_classic() -> None:
    lock = """
# yarn lockfile v1

"next@^13.4.0":
  version "13.4.19"
  resolved "https://registry.yarnpkg.com/next/-/next-13.4.19.tgz"

"@types/react@^18.0.0", "@types/react@18.x":
  version "18.2.1"
"""
    resolved = parse_yarn_lock(lock)
    assert resolved["next"] == "13.4.19"
    assert resolved["@types/react"] == "18.2.1"


def test_detect_package_manager() -> None:
    assert detect_package_manager(["pnpm-lock.yaml"]) == "pnpm"
    assert detect_package_manager(["yarn.lock"]) == "yarn"
    assert detect_package_manager(["package-lock.json"]) == "npm"
    assert detect_package_manager([]) == "npm"


def test_categorize_known_packages() -> None:
    assert categorize_package("next") == "framework"
    assert categorize_package("prisma") == "database"
    assert categorize_package("stripe") == "payments"
    assert categorize_package("next-auth") == "auth"
    assert categorize_package("zod") == "validation"
    assert categorize_package("tailwindcss") == "styling"
    assert categorize_package("typescript") == "tooling"
    assert categorize_package("@types/lodash") == "tooling"
    assert categorize_package("some-unknown-package") is None


def test_scan_dependencies_combines_manifest_and_lockfile() -> None:
    lock = json.dumps(
        {
            "lockfileVersion": 3,
            "packages": {"node_modules/next": {"version": "13.4.19"}},
        }
    )
    result = scan_dependencies(
        [
            _file("package.json", PACKAGE_JSON, "manifest"),
            _file("package-lock.json", lock, "lockfile"),
        ]
    )
    assert result.package_manager == "npm"
    by_name = {d.package_name: d for d in result.dependencies}
    # lockfile resolved version wins over manifest spec
    assert by_name["next"].current_version == "13.4.19"
    # falls back to normalized spec when not in lockfile
    assert by_name["react"].current_version == "18.2.0"
    assert by_name["stripe"].category == "payments"
