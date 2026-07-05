"""Framework-specific usage detectors.

These add higher-signal usage records ("stripe_webhook", "prisma_client", ...)
on top of plain import detection, so the risk engine can weight usage in
critical paths (payments, auth, database, server routes).
"""

import re
from dataclasses import dataclass
from re import Pattern

from app.services.github.fetcher import SnapshotFile
from app.services.scanner.usage_scanner import MAX_SNIPPET_LENGTH, UsageRecord


@dataclass(frozen=True)
class Detector:
    usage_type: str
    package_name: str  # dependency this signal is attributed to
    pattern: Pattern[str]
    path_pattern: Pattern[str] | None = None


DETECTORS: list[Detector] = [
    Detector(
        usage_type="stripe_client",
        package_name="stripe",
        pattern=re.compile(r"new\s+Stripe\s*\("),
    ),
    Detector(
        usage_type="stripe_webhook",
        package_name="stripe",
        pattern=re.compile(r"\bwebhooks\.constructEvent\s*\(|stripe\.webhooks\b"),
    ),
    Detector(
        usage_type="stripe_checkout",
        package_name="stripe",
        pattern=re.compile(r"checkout\.sessions\.create\s*\("),
    ),
    Detector(
        usage_type="prisma_client",
        package_name="@prisma/client",
        pattern=re.compile(r"new\s+PrismaClient\s*\(|prisma\.\$(?:connect|transaction|queryRaw)"),
    ),
    Detector(
        usage_type="supabase_client",
        package_name="@supabase/supabase-js",
        pattern=re.compile(r"createClient(?:<[^>]*>)?\s*\("),
    ),
    Detector(
        usage_type="supabase_auth",
        package_name="@supabase/supabase-js",
        pattern=re.compile(r"supabase\.auth\.\w+"),
    ),
    Detector(
        usage_type="nextauth_config",
        package_name="next-auth",
        pattern=re.compile(r"NextAuth\s*\(|getServerSession\s*\(|authOptions"),
    ),
    Detector(
        usage_type="zod_schema",
        package_name="zod",
        pattern=re.compile(r"\bz\.(?:object|string|number|array|enum|union)\s*\("),
    ),
    Detector(
        usage_type="next_middleware",
        package_name="next",
        pattern=re.compile(
            r"export\s+(?:default\s+)?(?:async\s+)?function\s+middleware|export\s+const\s+config"
        ),
        path_pattern=re.compile(r"(^|/)middleware\.(ts|js|mjs)$"),
    ),
    Detector(
        usage_type="next_server_action",
        package_name="next",
        pattern=re.compile(r"[\"']use server[\"']"),
    ),
    Detector(
        usage_type="next_route_handler",
        package_name="next",
        pattern=re.compile(r"export\s+(?:async\s+)?function\s+(?:GET|POST|PUT|PATCH|DELETE)\b"),
        path_pattern=re.compile(r"(^|/)route\.(ts|js|tsx|jsx)$"),
    ),
]


def detect_special_usages(files: list[SnapshotFile], known_packages: set[str]) -> list[UsageRecord]:
    records: list[UsageRecord] = []
    for file in files:
        if file.file_type not in ("source", "config"):
            continue
        lines = file.content.splitlines()
        for detector in DETECTORS:
            if detector.package_name not in known_packages:
                continue
            if detector.path_pattern is not None and not detector.path_pattern.search(file.path):
                continue
            for line_number, line in enumerate(lines, start=1):
                if detector.pattern.search(line):
                    records.append(
                        UsageRecord(
                            package_name=detector.package_name,
                            file_path=file.path,
                            line_start=line_number,
                            line_end=line_number,
                            snippet=line.strip()[:MAX_SNIPPET_LENGTH],
                            usage_type=detector.usage_type,
                        )
                    )
                    break  # one record per detector per file is enough signal
    return records
