from typing import Any

import httpx

from app.core.config import get_settings


def create_http_client(**kwargs: Any) -> httpx.Client:
    """Build an httpx.Client honoring global HTTP settings.

    FORCE_IPV4 binds outgoing sockets to IPv4. httpx has no happy-eyeballs
    fallback, so on networks with a broken IPv6 route every request to a
    dual-stack host stalls until the connect timeout before failing.
    """
    settings = get_settings()
    if settings.force_ipv4 and "transport" not in kwargs:
        kwargs["transport"] = httpx.HTTPTransport(local_address="0.0.0.0")
    return httpx.Client(**kwargs)
