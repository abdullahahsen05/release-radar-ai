import json
import re

import yaml

from app.core.logging import get_logger

logger = get_logger(__name__)

_YARN_ENTRY_RE = re.compile(r'^"?(?P<selectors>[^\n]+?)"?:\s*$')
_YARN_VERSION_RE = re.compile(r'^\s{2}version:?\s+"?(?P<version>[^"\s]+)"?\s*$')
_PNPM_PEER_SUFFIX_RE = re.compile(r"\(.*\)$")


def parse_package_lock(content: str) -> dict[str, str]:
    """Extract resolved versions from npm package-lock.json (v1/v2/v3)."""
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        logger.warning("package_lock_parse_failed")
        return {}
    if not isinstance(data, dict):
        return {}

    resolved: dict[str, str] = {}

    packages = data.get("packages")
    if isinstance(packages, dict):  # lockfile v2/v3
        for path, info in packages.items():
            if not isinstance(info, dict) or not path.startswith("node_modules/"):
                continue
            name = path.rsplit("node_modules/", 1)[-1]
            version = info.get("version")
            if isinstance(version, str) and name and name not in resolved:
                resolved[name] = version
        if resolved:
            return resolved

    dependencies = data.get("dependencies")  # lockfile v1
    if isinstance(dependencies, dict):
        for name, info in dependencies.items():
            if isinstance(info, dict) and isinstance(info.get("version"), str):
                resolved.setdefault(name, info["version"])
    return resolved


def parse_pnpm_lock(content: str) -> dict[str, str]:
    """Extract resolved versions from pnpm-lock.yaml (v6/v9 formats)."""
    try:
        data = yaml.safe_load(content)
    except yaml.YAMLError:
        logger.warning("pnpm_lock_parse_failed")
        return {}
    if not isinstance(data, dict):
        return {}

    resolved: dict[str, str] = {}

    def _collect(dep_map: object) -> None:
        if not isinstance(dep_map, dict):
            return
        for name, entry in dep_map.items():
            version: str | None = None
            if isinstance(entry, dict):
                raw = entry.get("version")
                version = raw if isinstance(raw, str) else None
            elif isinstance(entry, str):
                version = entry
            if version is None or not isinstance(name, str):
                continue
            version = _PNPM_PEER_SUFFIX_RE.sub("", version)
            if version and not version.startswith(("link:", "workspace:")):
                resolved.setdefault(name, version)

    importers = data.get("importers")
    if isinstance(importers, dict):
        for importer in importers.values():
            if isinstance(importer, dict):
                for group in ("dependencies", "devDependencies", "optionalDependencies"):
                    _collect(importer.get(group))
    for group in ("dependencies", "devDependencies", "optionalDependencies"):
        _collect(data.get(group))
    return resolved


def parse_yarn_lock(content: str) -> dict[str, str]:
    """Best-effort resolved versions from yarn.lock (classic v1 format)."""
    resolved: dict[str, str] = {}
    current_names: list[str] = []
    for line in content.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line.startswith((" ", "\t")):
            entry = _YARN_ENTRY_RE.match(line.rstrip())
            current_names = []
            if entry:
                for selector in entry.group("selectors").split(","):
                    selector = selector.strip().strip('"')
                    # "pkg@^1.0.0" or "@scope/pkg@^1.0.0" -> package name
                    at_index = selector.rfind("@")
                    if at_index > 0:
                        current_names.append(selector[:at_index])
            continue
        version_match = _YARN_VERSION_RE.match(line)
        if version_match and current_names:
            for name in current_names:
                resolved.setdefault(name, version_match.group("version"))
            current_names = []
    return resolved


def parse_lockfile(filename: str, content: str) -> dict[str, str]:
    if filename.endswith("package-lock.json"):
        return parse_package_lock(content)
    if filename.endswith("pnpm-lock.yaml"):
        return parse_pnpm_lock(content)
    if filename.endswith("yarn.lock"):
        return parse_yarn_lock(content)
    return {}
