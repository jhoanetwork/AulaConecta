import os
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp())
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp / 'test.db'}"
os.environ["ENVIRONMENT"] = "test"
os.environ["STORAGE_ACCOUNT_URL"] = ""
os.environ["LOCAL_UPLOAD_DIR"] = str(_tmp / "uploads")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import seed  # noqa: E402
from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.security import login_limiter  # noqa: E402

PASSWORD = "AulaConecta2026!"


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    seed.run()
    login_limiter.reset()
    yield


def _client(email: str | None = None) -> TestClient:
    client = TestClient(app)
    if email:
        r = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
        assert r.status_code == 200, r.text
    return client


@pytest.fixture
def anon() -> TestClient:
    return _client()


@pytest.fixture
def valentina() -> TestClient:
    return _client("valentina.lopez@aulaconecta.edu.co")


@pytest.fixture
def daniel() -> TestClient:
    return _client("daniel.ruiz@aulaconecta.edu.co")


@pytest.fixture
def ana() -> TestClient:
    return _client("ana.torres@aulaconecta.edu.co")


@pytest.fixture
def carlos() -> TestClient:
    return _client("carlos.mendoza@aulaconecta.edu.co")


@pytest.fixture
def admin() -> TestClient:
    return _client("coordinacion@aulaconecta.edu.co")
