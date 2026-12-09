"""Environment configuration: secrets, .env loading, Gemini wiring, demo-only behaviour."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.core import config as config_module
from app.core.config import (
    DEMO_ONLY_SECRET,
    ENV_FILE,
    InsecureConfigurationError,
    Settings,
)
from helpers import ADMIN, login_headers

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent
STRONG = "a" * 16 + "b" * 16 + "c" * 8


def _settings(**kwargs) -> Settings:
    # _env_file=None: ignore any real backend/.env so the test is hermetic
    return Settings(_env_file=None, **kwargs)


# ------------------------------------------------------------------ secret handling
@pytest.mark.parametrize(
    "secret",
    [
        "",
        "short",
        "medsupply-ai-dev-secret-key-change-in-production",  # the old built-in default
        "change-this-to-a-secure-random-hex-string-in-production",  # the old .env.example placeholder
        "dev-docker-secret-key-change-in-prod",  # the old docker-compose value
        DEMO_ONLY_SECRET,
    ],
)
def test_non_demo_rejects_missing_or_insecure_secret(secret):
    with pytest.raises(InsecureConfigurationError):
        _ = _settings(DEMO_MODE=False, SECRET_KEY=secret).signing_secret


def test_non_demo_accepts_strong_secret():
    assert _settings(DEMO_MODE=False, SECRET_KEY=STRONG).signing_secret == STRONG


def test_demo_mode_may_fall_back_to_labelled_demo_secret():
    assert _settings(DEMO_MODE=True, SECRET_KEY="").signing_secret == DEMO_ONLY_SECRET
    assert _settings(DEMO_MODE=True, SECRET_KEY=STRONG).signing_secret == STRONG


def test_default_settings_are_not_demo_and_have_no_default_secret(monkeypatch):
    for var in ("DEMO_MODE", "SECRET_KEY"):
        monkeypatch.delenv(var, raising=False)
    defaults = _settings()
    assert defaults.DEMO_MODE is False
    assert defaults.SECRET_KEY == ""
    with pytest.raises(InsecureConfigurationError):
        _ = defaults.signing_secret


def test_get_settings_fails_fast_at_startup_for_non_demo(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "false")
    monkeypatch.setenv("SECRET_KEY", "")
    config_module.get_settings.cache_clear()
    try:
        with pytest.raises(InsecureConfigurationError):
            config_module.get_settings()
    finally:
        monkeypatch.undo()
        config_module.get_settings.cache_clear()


# ------------------------------------------------------------------ .env location / Gemini
def test_env_file_is_anchored_to_backend_directory_not_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert ENV_FILE == BACKEND_DIR / ".env"
    assert ENV_FILE.is_absolute()


def test_settings_load_gemini_configuration_from_env_file(tmp_path, monkeypatch):
    # real environment variables outrank the file, so clear the ones conftest.py sets
    for var in ("GEMINI_API_KEY", "GEMINI_MODEL", "DEMO_MODE"):
        monkeypatch.delenv(var, raising=False)
    env = tmp_path / ".env"
    env.write_text("DEMO_MODE=true\nGEMINI_API_KEY=unit-test-key\nGEMINI_MODEL=gemini-test\n")
    loaded = Settings(_env_file=str(env))
    assert loaded.GEMINI_API_KEY == "unit-test-key"
    assert loaded.GEMINI_MODEL == "gemini-test"


@pytest.mark.skipif((BACKEND_DIR / ".env").exists(), reason="refusing to overwrite a developer's backend/.env")
def test_backend_env_is_found_when_started_from_backend_dir_or_elsewhere(tmp_path):
    """Regression: the README told people to create a root .env, which uvicorn (run from backend/) never read."""
    env_file = BACKEND_DIR / ".env"
    env_file.write_text("DEMO_MODE=true\nGEMINI_API_KEY=from-backend-dotenv\n")
    try:
        clean_env = {"PATH": os.environ["PATH"], "PYTHONPATH": str(BACKEND_DIR)}
        code = "from app.core.config import get_settings; s=get_settings(); print(s.GEMINI_API_KEY)"
        for cwd in (BACKEND_DIR, tmp_path):
            out = subprocess.run([sys.executable, "-c", code], cwd=cwd, env=clean_env,
                                 capture_output=True, text=True, check=True)
            assert out.stdout.strip().splitlines()[-1] == "from-backend-dotenv", f"cwd={cwd}"
    finally:
        env_file.unlink(missing_ok=True)


def test_gemini_is_used_when_key_is_configured(client, db, monkeypatch):
    from app.services import ai_service

    calls = {}

    class FakeModels:
        def generate_content(self, model, contents, config):
            calls["model"] = model
            return SimpleNamespace(text=json.dumps({
                "problem_identified": "p", "relevant_evidence": ["e"], "affected_facilities": ["f"],
                "suggested_action": "a", "reasoning": "r", "limitations_or_uncertainty": "l",
            }))

    class FakeClient:
        def __init__(self, api_key):
            calls["api_key"] = api_key
            self.models = FakeModels()

    monkeypatch.setattr("google.genai.Client", FakeClient)
    monkeypatch.setattr(ai_service, "get_settings",
                        lambda: SimpleNamespace(GEMINI_API_KEY="cfg-key", GEMINI_MODEL="gemini-x"))

    answer = ai_service.answer_supply_question(db, "Which medicines are at risk?")
    assert answer["engine"] == "gemini"
    assert calls == {"api_key": "cfg-key", "model": "gemini-x"}


def test_gemini_failure_falls_back_to_deterministic_engine(client, db, monkeypatch):
    from app.services import ai_service

    class Boom:
        def __init__(self, api_key):
            raise RuntimeError("network down")

    monkeypatch.setattr("google.genai.Client", Boom)
    monkeypatch.setattr(ai_service, "get_settings",
                        lambda: SimpleNamespace(GEMINI_API_KEY="cfg-key", GEMINI_MODEL="gemini-x"))
    assert ai_service.answer_supply_question(db, "Which medicines are at risk?")["engine"] == "deterministic_fallback"


def test_app_info_never_returns_the_api_key(client, monkeypatch):
    from app.api.routes import settings as settings_routes

    monkeypatch.setattr(settings_routes, "get_settings", lambda: SimpleNamespace(
        APP_NAME="x", APP_VERSION="1", GEMINI_API_KEY="super-secret-key", DEMO_MODE=True))
    body = client.get("/api/v1/settings/app-info").text
    assert "super-secret-key" not in body


# ------------------------------------------------------------------ nothing secret in the frontend
def test_frontend_code_and_examples_contain_no_secrets():
    frontend = PROJECT_DIR / "frontend"
    if not frontend.exists():
        pytest.skip("frontend directory not present")
    scanned = []
    for folder in ("app", "components", "hooks", "lib", "types"):
        scanned += [p for p in (frontend / folder).rglob("*") if p.suffix in {".ts", ".tsx", ".js", ".mjs"}]
    scanned += [p for p in frontend.glob(".env*")] + [frontend / "next.config.ts", frontend / "Dockerfile"]
    assert scanned
    allowed_env = {"NEXT_PUBLIC_API_URL"}
    for path in scanned:
        if not path.is_file():
            continue
        text = path.read_text(errors="ignore")
        # (marketing copy may *mention* Gemini; what must never appear is a key, its variable or a secret)
        assert "GEMINI_API_KEY" not in text.upper(), f"Gemini key variable referenced in frontend file {path}"
        assert "SECRET_KEY" not in text, f"SECRET_KEY reference in frontend file {path}"
        assert not re.search(r"AIza[0-9A-Za-z_\-]{20,}", text), f"Google API key literal in {path}"
        for name in re.findall(r"process\.env\.([A-Z0-9_]+)", text):
            assert name in allowed_env, f"unexpected environment variable {name} read in {path}"
        for line in text.splitlines():
            name = line.split("=")[0].strip()
            assert not (name.startswith("NEXT_PUBLIC_") and any(w in name for w in ("KEY", "SECRET", "TOKEN", "PASSWORD"))), (
                f"secret-looking public variable in {path}: {name}"
            )


def test_env_examples_exist_and_are_safe():
    backend_example = (BACKEND_DIR / ".env.example").read_text()
    frontend_example = (PROJECT_DIR / "frontend" / ".env.local.example").read_text()
    assert "GEMINI_API_KEY=" in backend_example and "SECRET_KEY=" in backend_example
    assert "NEXT_PUBLIC_API_URL=" in frontend_example
    for line in backend_example.splitlines():
        if line.startswith("SECRET_KEY="):
            assert line.strip() == "SECRET_KEY=", "the example must not ship a usable secret"
        if line.startswith("GEMINI_API_KEY="):
            assert line.strip() == "GEMINI_API_KEY="
    assert "KEY" not in frontend_example.replace("NEXT_PUBLIC_API_URL", "")


# ------------------------------------------------------------------ demo-only behaviour
def test_demo_reset_endpoint_is_disabled_outside_demo_mode(client, monkeypatch):
    from app.api.routes import settings as settings_routes

    headers = login_headers(client, ADMIN)
    monkeypatch.setattr(settings_routes, "get_settings", lambda: SimpleNamespace(DEMO_MODE=False))
    res = client.post("/api/v1/settings/reset-demo", headers=headers)
    assert res.status_code == 403
    assert "DEMO_MODE" in res.json()["detail"]


def test_demo_accounts_are_not_seeded_outside_demo_mode(empty_db, monkeypatch):
    from app.database import seed
    from app.models.models import User

    monkeypatch.setattr(seed, "get_settings", lambda: SimpleNamespace(DEMO_MODE=False, SEED_ADMIN_EMAIL="", SEED_ADMIN_PASSWORD=""))
    seed.seed_database(empty_db, force_reset=True)
    assert empty_db.query(User).count() == 0


def test_non_demo_seed_can_bootstrap_one_admin_from_environment(empty_db, monkeypatch):
    from app.database import seed
    from app.models.models import User

    monkeypatch.setattr(seed, "get_settings", lambda: SimpleNamespace(
        DEMO_MODE=False, SEED_ADMIN_EMAIL="Boss@Example.org", SEED_ADMIN_PASSWORD="Str0ng-Passw0rd!"))
    seed.seed_database(empty_db, force_reset=True)
    users = empty_db.query(User).all()
    assert [(u.email, u.role) for u in users] == [("boss@example.org", "admin")]


def test_startup_does_not_auto_seed_outside_demo_mode(empty_db, monkeypatch):
    from fastapi.testclient import TestClient
    from app import main
    from app.models.models import Facility

    monkeypatch.setattr(main, "app_settings", SimpleNamespace(DEMO_MODE=False))
    with TestClient(main.app):  # runs the lifespan startup
        pass
    assert empty_db.query(Facility).count() == 0
