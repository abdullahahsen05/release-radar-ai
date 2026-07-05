from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.models.api_cache import ApiCache

NPM_TTL = timedelta(hours=24)
GITHUB_RELEASES_TTL = timedelta(hours=12)
OSV_TTL = timedelta(hours=6)


def cache_get(session: Session, cache_key: str) -> dict[str, Any] | None:
    entry = session.execute(
        select(ApiCache).where(ApiCache.cache_key == cache_key)
    ).scalar_one_or_none()
    if entry is None:
        return None
    if entry.expires_at <= utcnow():
        session.delete(entry)
        session.flush()
        return None
    return entry.payload


def cache_set(session: Session, cache_key: str, payload: dict[str, Any], ttl: timedelta) -> None:
    entry = session.execute(
        select(ApiCache).where(ApiCache.cache_key == cache_key)
    ).scalar_one_or_none()
    expires_at = utcnow() + ttl
    if entry is None:
        session.add(ApiCache(cache_key=cache_key, payload=payload, expires_at=expires_at))
    else:
        entry.payload = payload
        entry.expires_at = expires_at
    session.flush()
