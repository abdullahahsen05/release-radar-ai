import respx

from app.services.osv.client import OsvClient, parse_osv_vulnerability

OSV_VULN = {
    "id": "GHSA-fq54-2j52-jc42",
    "summary": "Next.js vulnerable to Denial of Service",
    "database_specific": {"severity": "HIGH"},
    "affected": [
        {
            "package": {"name": "next", "ecosystem": "npm"},
            "ranges": [
                {
                    "type": "SEMVER",
                    "events": [{"introduced": "13.4.0"}, {"fixed": "13.4.20"}],
                }
            ],
        }
    ],
    "references": [{"type": "ADVISORY", "url": "https://github.com/advisories/GHSA-x"}],
}


@respx.mock
def test_query_package_parses_vulnerabilities() -> None:
    respx.post("https://api.osv.dev/v1/query").respond(json={"vulns": [OSV_VULN]})
    with OsvClient() as client:
        vulns = client.query_package("next", "13.4.10")
    assert len(vulns) == 1
    vuln = vulns[0]
    assert vuln.osv_id == "GHSA-fq54-2j52-jc42"
    assert vuln.severity == "high"
    assert vuln.fixed_version == "13.4.20"
    assert vuln.affected_range == ">=13.4.0 <13.4.20"


@respx.mock
def test_query_package_no_vulns() -> None:
    respx.post("https://api.osv.dev/v1/query").respond(json={})
    with OsvClient() as client:
        assert client.query_package("safe-package", "1.0.0") == []


def test_severity_from_moderate() -> None:
    vuln = parse_osv_vulnerability(
        {"id": "X", "database_specific": {"severity": "MODERATE"}}, "pkg"
    )
    assert vuln.severity == "medium"


def test_severity_from_numeric_score() -> None:
    vuln = parse_osv_vulnerability(
        {"id": "X", "severity": [{"type": "CVSS_V3", "score": "9.8"}]}, "pkg"
    )
    assert vuln.severity == "critical"


def test_severity_from_vector_string_is_none() -> None:
    vuln = parse_osv_vulnerability(
        {"id": "X", "severity": [{"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L"}]}, "pkg"
    )
    assert vuln.severity is None
