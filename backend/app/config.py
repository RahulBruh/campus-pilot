from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://campuspilot:campuspilot@localhost:5433/campuspilot"
    test_database_url: str = "postgresql+psycopg://campuspilot:campuspilot@localhost:5433/campuspilot_test"

    jwt_secret: str = "dev-only-insecure-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24

    cors_origins: str = "http://localhost:5173"
    storage_dir: str = "storage"
    max_upload_bytes: int = 20 * 1024 * 1024

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-opus-5-5"

    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dim: int = 384
    chunk_size_chars: int = 1500
    chunk_overlap_chars: int = 200
    retrieval_top_k: int = 6
    retrieval_min_score: float = 0.5

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
