"""Deterministic risk scoring rules.

Weights follow docs/RELEASE_RADAR_MVP_PLAN.md §8. The LLM never invents or
adjusts these scores; it only explains them.
"""

import re

MAJOR_UPDATE_POINTS = 20
MINOR_UPDATE_POINTS = 8
PATCH_UPDATE_POINTS = 5

VULNERABILITY_POINTS = {
    "critical": 40,
    "high": 35,
    "medium": 30,
    "low": 25,
    None: 25,  # unknown severity still counts as a real vulnerability
}

BREAKING_TERMS_POINTS = 15
MIGRATION_TERMS_POINTS = 10

USAGE_POINTS_TIERS = [  # (min usage count, points)
    (11, 20),
    (6, 15),
    (3, 10),
    (1, 5),
]

CRITICAL_CATEGORY_POINTS = {
    "payments": 25,
    "auth": 25,
    "database": 20,
    "framework": 15,
    "security": 15,
}

CRITICAL_USAGE_TYPES = {
    "stripe_client",
    "stripe_webhook",
    "stripe_checkout",
    "prisma_client",
    "supabase_client",
    "supabase_auth",
    "nextauth_config",
    "next_middleware",
    "next_route_handler",
    "next_server_action",
}

LOW_CONFIDENCE_POINTS = 5
UNUSED_PACKAGE_POINTS = -10

RISK_LEVELS = [  # (min score, level)
    (80, "critical"),
    (60, "high"),
    (35, "medium"),
    (10, "low"),
    (0, "info"),
]

BREAKING_CHANGE_TERMS = re.compile(
    r"breaking change|breaking:|\bbreaking\b|removed support|has been removed"
    r"|no longer support|incompatible|major rewrite",
    re.IGNORECASE,
)

MIGRATION_TERMS = re.compile(
    r"\bmigrat(?:e|ion|ing)\b|\bdeprecat(?:e|ed|ion)\b|\brenamed\b|upgrade guide"
    r"|codemod",
    re.IGNORECASE,
)


def score_to_level(score: float) -> str:
    for minimum, level in RISK_LEVELS:
        if score >= minimum:
            return level
    return "info"


def usage_points(usage_count: int) -> int:
    for minimum, points in USAGE_POINTS_TIERS:
        if usage_count >= minimum:
            return points
    return 0
