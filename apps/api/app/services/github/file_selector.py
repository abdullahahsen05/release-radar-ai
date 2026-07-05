from dataclasses import dataclass

EXCLUDED_DIR_PARTS = {
    "node_modules",
    ".next",
    "dist",
    "build",
    "out",
    "vendor",
    ".git",
    "coverage",
    ".turbo",
}

SOURCE_EXTENSIONS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}

SOURCE_DIR_PREFIXES = (
    "app/",
    "pages/",
    "src/",
    "components/",
    "lib/",
    "server/",
    "middleware.",
)

LOCKFILE_NAMES = {"package-lock.json", "pnpm-lock.yaml", "yarn.lock"}

CONFIG_FILES = {"tsconfig.json"}
CONFIG_PREFIXES = ("next.config.",)


@dataclass(frozen=True)
class SelectedFile:
    path: str
    file_type: str  # manifest | lockfile | config | source | workflow


def classify_path(path: str) -> str | None:
    """Return the scan file type for a repo path, or None if not relevant."""
    parts = path.split("/")
    if any(part in EXCLUDED_DIR_PARTS for part in parts):
        return None

    filename = parts[-1]

    if filename == "package.json":
        return "manifest"
    if filename in LOCKFILE_NAMES:
        return "lockfile"
    if filename in CONFIG_FILES or filename.startswith(CONFIG_PREFIXES):
        return "config"
    if path.startswith(".github/workflows/") and filename.endswith((".yml", ".yaml")):
        return "workflow"

    ext = "." + filename.rsplit(".", 1)[-1] if "." in filename else ""
    if ext in SOURCE_EXTENSIONS and (
        path.startswith(SOURCE_DIR_PREFIXES) or filename.startswith("middleware.")
    ):
        return "source"

    return None


def select_files(
    tree_paths: list[tuple[str, int]],
    *,
    max_files: int,
    max_file_size_bytes: int,
    max_total_bytes: int,
) -> list[SelectedFile]:
    """Filter a repo tree down to scannable files within cost caps.

    tree_paths is a list of (path, size_in_bytes). Manifests and lockfiles are
    prioritized so caps never drop them in favor of source files.
    """
    selected: list[tuple[SelectedFile, int]] = []
    for path, size in tree_paths:
        file_type = classify_path(path)
        if file_type is None:
            continue
        if size > max_file_size_bytes and file_type not in ("manifest", "lockfile"):
            continue
        selected.append((SelectedFile(path=path, file_type=file_type), size))

    priority = {"manifest": 0, "lockfile": 1, "config": 2, "workflow": 3, "source": 4}
    selected.sort(key=lambda item: (priority[item[0].file_type], item[0].path))

    result: list[SelectedFile] = []
    total_bytes = 0
    for file, size in selected:
        if len(result) >= max_files:
            break
        if total_bytes + size > max_total_bytes and file.file_type == "source":
            continue
        result.append(file)
        total_bytes += size
    return result
