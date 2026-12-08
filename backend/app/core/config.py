from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SITEGUARD_",
        env_file=str(PROJECT_ROOT / ".env"),
        extra="ignore",
    )

    app_name: str = "SiteGuard AI"
    env: str = "development"
    secret_key: str = "dev-only-ephemeral-secret-key-replace-in-env-32chars"
    access_token_expire_minutes: int = 480

    database_url: str = f"sqlite:///{(PROJECT_ROOT / 'storage' / 'siteguard.db').as_posix()}"
    storage_dir: str = str(PROJECT_ROOT / "storage")
    models_dir: str = str(PROJECT_ROOT / "models")
    max_upload_mb: int = 15
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    enable_external_llm: bool = False
    llm_api_key: str = ""
    seed_demo_users: bool = False
    admin_email: str = ""
    admin_password: str = ""

    @property
    def storage_path(self) -> Path:
        p = Path(self.storage_dir)
        if not p.is_absolute():
            p = (PROJECT_ROOT / p).resolve()
        return p

    @property
    def evidence_dir(self) -> Path:
        path = self.storage_path / "evidence"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def reports_dir(self) -> Path:
        path = self.storage_path / "reports"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def previews_dir(self) -> Path:
        path = self.storage_path / "previews"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def models_path(self) -> Path:
        p = Path(self.models_dir)
        if not p.is_absolute():
            p = (PROJECT_ROOT / p).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    def validate_security_posture(self) -> None:
        if self.env.lower() == "production":
            weak_markers = ("dev-only-ephemeral-secret-key", "change-me-to-a-long-random-secret")
            if any(m in self.secret_key for m in weak_markers) or len(self.secret_key) < 32:
                raise RuntimeError("SITEGUARD_SECRET_KEY must be set to a strong random secret (>=32 chars) in production.")

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
