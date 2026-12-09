"""Shared pytest configuration.

The environment is prepared BEFORE the application is imported so tests always run against an
isolated temporary SQLite database in DEMO_MODE and never touch ``backend/medsupply.db`` or a
developer's ``backend/.env``.
"""
import atexit
import os
import shutil
import tempfile

_TMP_DIR = tempfile.mkdtemp(prefix="medsupply_tests_")
atexit.register(shutil.rmtree, _TMP_DIR, ignore_errors=True)

os.environ["DEMO_MODE"] = "true"
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DIR}/test_medsupply.db"
os.environ["SECRET_KEY"] = "pytest-only-secret-key-0123456789abcdef0123456789abcdef"
os.environ["GEMINI_API_KEY"] = ""  # tests exercise the deterministic engine unless they opt in
os.environ.pop("SEED_ADMIN_EMAIL", None)
os.environ.pop("SEED_ADMIN_PASSWORD", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database.seed import seed_database  # noqa: E402
from app.database.session import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.intelligence_pipeline import run_full_intelligence_pipeline  # noqa: E402


def reseed_database() -> None:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db, force_reset=True)
        run_full_intelligence_pipeline(db)
    finally:
        db.close()


@pytest.fixture(scope="module")
def client():
    """Seeded demo network, re-created once per test module."""
    reseed_database()
    yield TestClient(app)


@pytest.fixture()
def fresh_client():
    """Seeded demo network, re-created for every test (use when a test mutates data)."""
    reseed_database()
    yield TestClient(app)


@pytest.fixture()
def db():
    """Plain DB session on the (seeded) test database."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def empty_db():
    """Empty schema for engine-level tests that build their own tiny scenario."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
