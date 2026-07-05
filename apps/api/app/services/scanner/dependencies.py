from dataclasses import dataclass

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.github.fetcher import SnapshotFile
from app.services.scanner.categories import categorize_package
from app.services.scanner.lockfiles import parse_lockfile
from app.services.scanner.package_json import (
    detect_package_manager,
    normalize_spec_version,
    parse_package_json,
)

logger = get_logger(__name__)


@dataclass(frozen=True)
class ParsedDependency:
    package_name: str
    current_version: str | None
    spec: str
    dependency_type: str
    category: str | None
    source_file: str
    ecosystem: str = "npm"


@dataclass(frozen=True)
class DependencyScanResult:
    package_manager: str
    dependencies: list[ParsedDependency]


def scan_dependencies(files: list[SnapshotFile]) -> DependencyScanResult:
    """Combine manifest and lockfile data into resolved dependency records.

    The manifest defines which packages exist; the lockfile (when present)
    provides the concrete installed version. Root manifest wins over nested
    workspace manifests for duplicate names.
    """
    settings = get_settings()

    manifests = sorted(
        (f for f in files if f.file_type == "manifest"),
        key=lambda f: f.path.count("/"),  # root package.json first
    )
    lockfiles = [f for f in files if f.file_type == "lockfile"]

    resolved_versions: dict[str, str] = {}
    for lockfile in lockfiles:
        parsed = parse_lockfile(lockfile.path, lockfile.content)
        for name, version in parsed.items():
            resolved_versions.setdefault(name, version)

    package_manager = detect_package_manager([f.path for f in lockfiles])

    dependencies: list[ParsedDependency] = []
    seen: set[str] = set()
    for manifest in manifests:
        for entry in parse_package_json(manifest.content, source_file=manifest.path):
            if entry.name in seen:
                continue
            seen.add(entry.name)
            current = resolved_versions.get(entry.name) or normalize_spec_version(entry.spec)
            dependencies.append(
                ParsedDependency(
                    package_name=entry.name,
                    current_version=current,
                    spec=entry.spec,
                    dependency_type=entry.dependency_type,
                    category=categorize_package(entry.name),
                    source_file=entry.source_file,
                )
            )
            if len(dependencies) >= settings.max_dependencies_per_scan:
                logger.warning("dependency_cap_reached", cap=settings.max_dependencies_per_scan)
                return DependencyScanResult(package_manager, dependencies)

    return DependencyScanResult(package_manager, dependencies)
