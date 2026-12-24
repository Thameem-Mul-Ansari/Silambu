"""Runs against a separate database, which is emptied first. Set TEST_DATABASE_URL to use another one."""
import os
import tempfile

URL = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://silambu:silambu@localhost:5432/silambu_test")
os.environ.update(DATABASE_URL=URL, STORAGE_DIR=tempfile.mkdtemp(), AI_ENABLED="false", DATA_MODE="mock", DEMO="true")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402


@pytest.fixture(scope="session")
def app():
    from app import db, models  # noqa: F401
    from app.main import app

    if not db.engine.url.database.endswith("_test"):
        raise RuntimeError("The test database name must end with _test, because the tests empty it.")
    db.Base.metadata.drop_all(db.engine)
    with TestClient(app):
        yield app
    with db.engine.connect() as c:
        c.execute(text("SELECT 1"))


@pytest.fixture(scope="session")
def people(app):
    out = {}
    for role in ("officer", "supervisor", "admin", "viewer"):
        c = TestClient(app)
        r = c.post("/api/auth/login", json=dict(email=f"{role}@silambu.demo", password="Silambu@2026"))
        assert r.status_code == 200, r.text
        out[role] = c
    return out
