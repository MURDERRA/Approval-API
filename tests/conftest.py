import os
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("CONFIG_PATH", os.path.join(
    os.path.dirname(__file__), "..", "config.yaml"))


@pytest.fixture()
def app_client(monkeypatch):
    db_fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(db_fd)
    database_url = f"sqlite:///{db_path}"

    engine = create_engine(database_url, connect_args={"check_same_thread": False}, future=True)
    TestSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

    from app.models import Base
    Base.metadata.create_all(bind=engine)

    from app import database
    from app.main import app

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[database.get_db] = override_get_db

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()
    engine.dispose()
    os.remove(db_path)


def auth_headers(workspace_id: str, user_id: str, actions: list[str]) -> dict:
    return {
        "X-Workspace-Id": workspace_id,
        "X-User-Id": user_id,
        "X-Actions": ",".join(actions),
    }


ALL_ACTIONS = ["approval:read", "approval:create", "approval:decide", "approval:cancel"]
