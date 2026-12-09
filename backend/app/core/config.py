import logging
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import PrivateAttr
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("medsupply.config")

# Resolve the env file relative to the backend package (backend/.env) rather than the
# current working directory, so configuration loads no matter where the process starts.
BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"

# Only ever used when DEMO_MODE=true and no SECRET_KEY was provided.
DEMO_ONLY_SECRET = "medsupply-demo-only-insecure-secret-key-never-deploy"

# Values that must never be accepted as a real signing secret outside demo mode
# (includes the old built-in default and the old .env.example placeholder).
INSECURE_SECRETS = {
    "",
    DEMO_ONLY_SECRET,
    "medsupply-ai-dev-secret-key-change-in-production",
    "change-this-to-a-secure-random-hex-string-in-production",
    "dev-docker-secret-key-change-in-prod",
    "changeme",
    "secret",
}
MIN_SECRET_LENGTH = 32


class InsecureConfigurationError(RuntimeError):
    """Raised when a non-demo deployment is started with an unsafe configuration."""


class Settings(BaseSettings):
    APP_NAME: str = "MedSupply AI"
    APP_VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"

    # DEMO_MODE=true enables the seeded demo accounts/dataset, the demo reset endpoint
    # and (only if SECRET_KEY is blank) a clearly-labelled demo signing secret.
    # Any non-demo deployment MUST provide its own strong SECRET_KEY.
    DEMO_MODE: bool = False

    DATABASE_URL: str = "sqlite:///./medsupply.db"
    SECRET_KEY: str = ""
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Optional: bootstrap a first administrator in NON-demo deployments (used by seed_db.py).
    SEED_ADMIN_EMAIL: str = ""
    SEED_ADMIN_PASSWORD: str = ""

    _secret: str = PrivateAttr(default="")

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    def resolve_secret_key(self) -> str:
        """Return the JWT signing secret, refusing insecure values outside demo mode."""
        key = (self.SECRET_KEY or "").strip()
        if self.DEMO_MODE:
            if key in INSECURE_SECRETS or len(key) < MIN_SECRET_LENGTH:
                if key:
                    logger.warning("DEMO_MODE: SECRET_KEY is weak; acceptable for demos only.")
                else:
                    logger.warning(
                        "DEMO_MODE: no SECRET_KEY set; using a built-in demo secret. "
                        "Never deploy this configuration."
                    )
            return key or DEMO_ONLY_SECRET

        if key in INSECURE_SECRETS or len(key) < MIN_SECRET_LENGTH:
            raise InsecureConfigurationError(
                "SECRET_KEY is missing or insecure. Set a random value of at least "
                f"{MIN_SECRET_LENGTH} characters in backend/.env, e.g. "
                "`python -c \"import secrets; print(secrets.token_hex(32))\"`. "
                "For a local demo only, set DEMO_MODE=true instead."
            )
        return key

    @property
    def signing_secret(self) -> str:
        if not self._secret:
            self._secret = self.resolve_secret_key()
        return self._secret


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    # Fail fast at startup for non-demo deployments rather than at first login.
    _ = settings.signing_secret
    return settings
