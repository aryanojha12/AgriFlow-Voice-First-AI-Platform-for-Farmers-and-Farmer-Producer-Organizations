import os
import tempfile
from pathlib import Path

import pytest

# Isolated test database + fixed date, set BEFORE the app is imported.
_tmp = Path(tempfile.mkdtemp()) / "agriflow_test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp.as_posix()}"
os.environ["DEMO_DATE"] = "2026-11-29"
os.environ["ANTHROPIC_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.seed import reset_and_seed  # noqa: E402


@pytest.fixture()
def client():
    reset_and_seed()
    with TestClient(app) as c:
        yield c


def login(client, role: str, index: int = 0) -> dict:
    users = client.get("/api/auth/demo-users", params={"role": role}).json()
    token = client.post("/api/auth/demo-login", json={"user_id": users[index]["id"]}).json()["token"]
    return {"Authorization": f"Bearer {token}"}
