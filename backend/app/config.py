from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://meridian:meridian@db:5432/meridian"
    database_url_sync: str = "postgresql://meridian:meridian@db:5432/meridian"

    spotify_client_id: str = ""
    spotify_client_secret: str = ""
    anthropic_api_key: str = ""

    sbert_model: str = "all-MiniLM-L6-v2"
    clip_model: str = "ViT-B/32"
    embedding_dim: int = 384

    similarity_threshold: float = 0.72
    max_connections_per_artifact: int = 20

    worker_poll_interval: int = 2
    worker_batch_size: int = 32

    cors_origins: str = "http://localhost:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",")]


settings = Settings()
