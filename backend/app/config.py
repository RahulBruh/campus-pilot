from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://campuspilot:campuspilot@localhost:5433/campuspilot"
    test_database_url: str = "postgresql+psycopg://campuspilot:campuspilot@localhost:5433/campuspilot_test"

    jwt_secret: str = "dev-only-insecure-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24

    cors_origins: str = "http://localhost:5173"
    # Public prefix the API is served under when a proxy strips it (e.g. "/api" on Vercel), for /docs links.
    root_path: str = ""
    storage_dir: str = "storage"
    # "disk" keeps uploads under storage_dir; "db" keeps them in Postgres (for stateless hosts).
    storage_backend: str = "disk"
    # Process uploads inside the request instead of a background task (stateless hosts).
    ingest_inline: bool = False
    max_upload_bytes: int = 20 * 1024 * 1024

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-opus-5-5"
    openai_api_key: str | None = None
    openai_model: str = "gpt-5-mini"
    # "anthropic" or "openai"; empty picks whichever key is set, Anthropic first.
    llm_provider: str = ""

    # Public demo: POST /auth/demo creates a seeded sandbox account. AI calls are capped.
    demo_enabled: bool = False
    demo_account_ttl_hours: int = 24
    demo_accounts_per_day: int = 300
    demo_ai_calls_per_user: int = 15
    ai_calls_per_day: int = 0  # all users, rolling 24h; 0 = unlimited

    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dim: int = 384
    chunk_size_chars: int = 1500
    chunk_overlap_chars: int = 200
    retrieval_top_k: int = 6
    retrieval_min_score: float = 0.5

    @field_validator("database_url", "test_database_url")
    @classmethod
    def _psycopg3(cls, v: str) -> str:
        # Hosted Postgres (Neon, Heroku...) hands out postgres:// or postgresql:// URLs; use the psycopg 3 driver.
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix):]
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
