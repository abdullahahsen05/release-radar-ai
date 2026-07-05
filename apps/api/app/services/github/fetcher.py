import hashlib
from dataclasses import dataclass

from app.core.config import get_settings
from app.core.errors import ExternalServiceError
from app.core.logging import get_logger
from app.services.github.client import GitHubClient, RepoMetadata
from app.services.github.file_selector import select_files

logger = get_logger(__name__)


@dataclass(frozen=True)
class RepoSnapshot:
    metadata: RepoMetadata
    ref: str
    files: list["SnapshotFile"]


@dataclass(frozen=True)
class SnapshotFile:
    path: str
    file_type: str
    content: str
    content_hash: str


def fetch_repo_snapshot(
    client: GitHubClient, owner: str, name: str, branch: str | None = None
) -> RepoSnapshot:
    """Fetch repo metadata and the scannable subset of files within cost caps."""
    settings = get_settings()
    metadata = client.get_repo_metadata(owner, name)
    ref = branch or metadata.default_branch

    tree = client.get_tree(owner, name, ref)
    selected = select_files(
        [(entry.path, entry.size) for entry in tree],
        max_files=settings.max_files_per_scan,
        max_file_size_bytes=settings.max_file_size_bytes,
        max_total_bytes=settings.max_total_fetch_bytes,
    )

    files: list[SnapshotFile] = []
    for item in selected:
        try:
            fetched = client.get_file_content(owner, name, item.path, ref)
        except ExternalServiceError:
            logger.warning("github_file_fetch_skipped", path=item.path, repo=f"{owner}/{name}")
            continue
        files.append(
            SnapshotFile(
                path=item.path,
                file_type=item.file_type,
                content=fetched.content,
                content_hash=hashlib.sha256(fetched.content.encode("utf-8")).hexdigest(),
            )
        )

    logger.info(
        "repo_snapshot_fetched",
        repo=f"{owner}/{name}",
        ref=ref,
        selected_files=len(selected),
        fetched_files=len(files),
    )
    return RepoSnapshot(metadata=metadata, ref=ref, files=files)
