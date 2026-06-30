import os
import tempfile
import uuid

import pytest

_db_fd, _db_path = tempfile.mkstemp(suffix=".db")
os.close(_db_fd)
os.environ["DATABASE_URL"] = f"sqlite:///{_db_path}"

from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

Base.metadata.create_all(bind=engine)


@pytest.fixture(autouse=True)
def _clean_db():
    yield
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())


@pytest.fixture
def client():
    return TestClient(app)


def auth_headers(
    workspace_id: str,
    user_id: str = "user-1",
    actions: tuple[str, ...] = (
        "approval:read",
        "approval:create",
        "approval:decide",
        "approval:cancel",
    ),
) -> dict:
    return {
        "X-Workspace-Id": workspace_id,
        "X-User-Id": user_id,
        "X-User-Actions": ",".join(actions),
    }


def new_workspace_id() -> str:
    return f"ws_{uuid.uuid4().hex[:8]}"


def create_payload(**overrides) -> dict:
    payload = {
        "sourceType": "publication",
        "sourceId": "pub_123",
        "title": "Instagram reel draft",
        "description": "Needs final approval",
        "reviewerUserIds": ["usr_1", "usr_2"],
    }
    payload.update(overrides)
    return payload
