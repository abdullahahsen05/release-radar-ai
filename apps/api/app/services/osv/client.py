from dataclasses import asdict, dataclass, field
from typing import Any

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from app.core.config import get_settings
from app.core.errors import ExternalServiceError
from app.core.http import create_http_client
from app.core.logging import get_logger

logger = get_logger(__name__)

OSV_API_BASE = "https://api.osv.dev"

_SEVERITY_ORDER = ["critical", "high", "medium", "low"]


@dataclass(frozen=True)
class OsvVulnerability:
    osv_id: str
    summary: str | None
    severity: str | None
    affected_range: str | None
    fixed_version: str | None
    references: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "OsvVulnerability":
        return cls(**data)


def _cvss_score_to_level(score: float) -> str:
    if score >= 9.0:
        return "critical"
    if score >= 7.0:
        return "high"
    if score >= 4.0:
        return "medium"
    return "low"


def _extract_severity(vuln: dict[str, Any]) -> str | None:
    database_specific = vuln.get("database_specific")
    if isinstance(database_specific, dict):
        raw = database_specific.get("severity")
        if isinstance(raw, str) and raw.lower() in [*_SEVERITY_ORDER, "moderate"]:
            return "medium" if raw.lower() == "moderate" else raw.lower()

    severities = vuln.get("severity")
    if isinstance(severities, list):
        for entry in severities:
            if not isinstance(entry, dict):
                continue
            score_str = entry.get("score")
            if isinstance(score_str, str):
                # CVSS vector strings can't be scored without a parser; only
                # accept plain numeric scores here.
                try:
                    return _cvss_score_to_level(float(score_str))
                except ValueError:
                    continue
    return None


def _extract_fix_info(vuln: dict[str, Any], package_name: str) -> tuple[str | None, str | None]:
    """Return (affected_range, fixed_version) for the given package."""
    affected_list = vuln.get("affected")
    if not isinstance(affected_list, list):
        return None, None
    for affected in affected_list:
        if not isinstance(affected, dict):
            continue
        package = affected.get("package")
        if not isinstance(package, dict) or package.get("name") != package_name:
            continue
        for range_info in affected.get("ranges") or []:
            if not isinstance(range_info, dict):
                continue
            introduced: str | None = None
            fixed: str | None = None
            for event in range_info.get("events") or []:
                if not isinstance(event, dict):
                    continue
                introduced = event.get("introduced", introduced)
                fixed = event.get("fixed", fixed)
            if introduced is not None or fixed is not None:
                affected_range = f">={introduced or '0'}" + (f" <{fixed}" if fixed else "")
                return affected_range, fixed
    return None, None


def parse_osv_vulnerability(vuln: dict[str, Any], package_name: str) -> OsvVulnerability:
    affected_range, fixed_version = _extract_fix_info(vuln, package_name)
    references = [ref for ref in (vuln.get("references") or []) if isinstance(ref, dict)][:10]
    return OsvVulnerability(
        osv_id=str(vuln.get("id", "unknown")),
        summary=vuln.get("summary") or (vuln.get("details") or "")[:500] or None,
        severity=_extract_severity(vuln),
        affected_range=affected_range,
        fixed_version=fixed_version,
        references=references,
    )


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.TransportError):
        return True
    return isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in (
        429,
        500,
        502,
        503,
        504,
    )


class OsvClient:
    """Client for the OSV vulnerability database."""

    def __init__(self, timeout: float | None = None) -> None:
        settings = get_settings()
        self._client = create_http_client(
            base_url=OSV_API_BASE,
            headers={"User-Agent": "release-radar"},
            timeout=timeout or settings.external_api_timeout_seconds,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "OsvClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    @retry(
        retry=retry_if_exception(_is_retryable),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=1, min=1, max=30),
        reraise=True,
    )
    def _post(self, path: str, payload: dict[str, Any]) -> httpx.Response:
        response = self._client.post(path, json=payload)
        response.raise_for_status()
        return response

    def query_package(self, package_name: str, version: str | None) -> list[OsvVulnerability]:
        """Query OSV for vulnerabilities affecting an npm package version."""
        query: dict[str, Any] = {"package": {"name": package_name, "ecosystem": "npm"}}
        if version:
            query["version"] = version
        try:
            data = self._post("/v1/query", query).json()
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                "OSV query failed", details={"package": package_name}
            ) from exc
        vulns = data.get("vulns")
        if not isinstance(vulns, list):
            return []
        return [parse_osv_vulnerability(v, package_name) for v in vulns if isinstance(v, dict)]
