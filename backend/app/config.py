"""Settings read from the environment or a local .env file. Keys never live in the code."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = f"sqlite:///{(ROOT / 'agroorbit.db').as_posix()}"
    cors_origins: str = "http://localhost:5173"
    upload_dir: Path = ROOT / "uploads"
    # Soil photos: "local" (upload_dir, development) or "supabase" (private bucket, production)
    storage_backend: str = "local"
    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_bucket: str = "soil-photos"
    policy_dir: Path = ROOT / "policies"
    guide_dir: Path = ROOT / "data" / "guides"

    nvidia_api_key: str = ""
    nvidia_chat_model: str = "nvidia/nemotron-3.5-super-vl-120b-a12b"
    nvidia_embed_model: str = ""  # empty: guide search by word match (no NVIDIA embedding model worked, Dec 2026)

    langsmith_api_key: str = ""
    langsmith_project: str = "agroorbit"

    @property
    def has_llm(self) -> bool:
        return bool(self.nvidia_api_key)

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
