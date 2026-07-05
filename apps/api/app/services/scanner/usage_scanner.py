import re
from dataclasses import dataclass

from app.services.github.fetcher import SnapshotFile

# import defaultExport, { named } from "pkg";  /  import "pkg";
_IMPORT_RE = re.compile(
    r"""import\s+(?:type\s+)?(?:[\w${},*\s]+\s+from\s+)?["'](?P<module>[^"']+)["']"""
)
_REQUIRE_RE = re.compile(r"""require\(\s*["'](?P<module>[^"']+)["']\s*\)""")
_DYNAMIC_IMPORT_RE = re.compile(r"""import\(\s*["'](?P<module>[^"']+)["']\s*\)""")

MAX_SNIPPET_LENGTH = 300


@dataclass(frozen=True)
class UsageRecord:
    package_name: str
    file_path: str
    line_start: int
    line_end: int
    snippet: str
    usage_type: str


def module_to_package(module: str) -> str | None:
    """Map an import specifier to its npm package name.

    "stripe/webhooks" -> "stripe"; "@scope/pkg/sub" -> "@scope/pkg";
    relative paths and path aliases return None.
    """
    if not module or module.startswith((".", "/", "~", "#")):
        return None
    if module.startswith("@"):
        # "@/lib/db" style path aliases are not packages
        if module.startswith("@/"):
            return None
        parts = module.split("/")
        if len(parts) < 2:
            return None
        return "/".join(parts[:2])
    if module.startswith("node:"):
        return None
    return module.split("/")[0]


def scan_file_usages(file: SnapshotFile, known_packages: set[str]) -> list[UsageRecord]:
    """Find import/require/dynamic-import statements for known dependencies."""
    records: list[UsageRecord] = []
    for line_number, line in enumerate(file.content.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("//", "*", "/*")):
            continue
        for pattern, usage_type in (
            (_REQUIRE_RE, "require"),
            (_DYNAMIC_IMPORT_RE, "dynamic_import"),
            (_IMPORT_RE, "import"),
        ):
            matched = False
            for match in pattern.finditer(line):
                package = module_to_package(match.group("module"))
                if package is None or package not in known_packages:
                    continue
                records.append(
                    UsageRecord(
                        package_name=package,
                        file_path=file.path,
                        line_start=line_number,
                        line_end=line_number,
                        snippet=stripped[:MAX_SNIPPET_LENGTH],
                        usage_type=usage_type,
                    )
                )
                matched = True
            if matched:
                break  # avoid double-counting one line as import + dynamic_import
    return records


def scan_usages(files: list[SnapshotFile], known_packages: set[str]) -> list[UsageRecord]:
    """Scan all source/config files for dependency usage."""
    records: list[UsageRecord] = []
    for file in files:
        if file.file_type not in ("source", "config"):
            continue
        records.extend(scan_file_usages(file, known_packages))
    return records
