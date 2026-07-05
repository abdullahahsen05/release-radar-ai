import json
import re
from dataclasses import dataclass

from app.core.logging import get_logger

logger = get_logger(__name__)

DEPENDENCY_GROUPS = (
    "dependencies",
    "devDependencies",
    "peerDependencies",
    "optionalDependencies",
)

_VERSION_IN_SPEC_RE = re.compile(r"(\d+\.\d+\.\d+(?:[-+][\w.]+)?|\d+\.\d+|\d+)")


@dataclass(frozen=True)
class ManifestDependency:
    name: str
    spec: str
    dependency_type: str
    source_file: str


def normalize_spec_version(spec: str) -> str | None:
    """Best-effort extraction of a concrete version from a semver range spec.

    "^13.4.0" -> "13.4.0"; "workspace:*", "latest", git/file specs -> None.
    """
    spec = spec.strip()
    if not spec or spec in ("*", "latest", "next"):
        return None
    if spec.startswith(("workspace:", "file:", "link:", "git", "npm:", "http")):
        return None
    match = _VERSION_IN_SPEC_RE.search(spec)
    return match.group(1) if match else None


def parse_package_json(content: str, source_file: str = "package.json") -> list[ManifestDependency]:
    """Extract all dependency groups from a package.json file."""
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        logger.warning("package_json_parse_failed", source_file=source_file)
        return []
    if not isinstance(data, dict):
        return []

    dependencies: list[ManifestDependency] = []
    seen: set[str] = set()
    for group in DEPENDENCY_GROUPS:
        entries = data.get(group)
        if not isinstance(entries, dict):
            continue
        for name, spec in entries.items():
            if not isinstance(name, str) or not isinstance(spec, str):
                continue
            # First group wins: runtime "dependencies" beats devDependencies.
            if name in seen:
                continue
            seen.add(name)
            dependencies.append(
                ManifestDependency(
                    name=name, spec=spec, dependency_type=group, source_file=source_file
                )
            )
    return dependencies


def detect_package_manager(file_paths: list[str]) -> str:
    names = {path.split("/")[-1] for path in file_paths}
    if "pnpm-lock.yaml" in names:
        return "pnpm"
    if "yarn.lock" in names:
        return "yarn"
    if "package-lock.json" in names:
        return "npm"
    return "npm"
