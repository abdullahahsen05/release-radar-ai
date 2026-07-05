from collections.abc import Iterator

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_engine


def _database_reachable() -> bool:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


requires_database = pytest.mark.skipif(
    not _database_reachable(), reason="database is not reachable"
)


@pytest.fixture
def db_session() -> Iterator[Session]:
    """Session wrapped in a transaction that is always rolled back."""
    connection = get_engine().connect()
    transaction = connection.begin()
    session = Session(bind=connection)
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
