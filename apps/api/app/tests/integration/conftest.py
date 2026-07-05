from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_db, get_engine
from app.main import create_app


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
    """Session wrapped in a transaction that is always rolled back.

    join_transaction_mode="create_savepoint" lets code under test call
    session.commit() without escaping the outer rollback.
    """
    connection = get_engine().connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def api_client(db_session: Session) -> Iterator[TestClient]:
    """Test client whose request sessions share the rolled-back transaction."""
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
