from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):  #solves from does KOGIT gets its configurations

    app_name: str = "KOGNIT"
    environment: str = "development"

    api_host: str = "0.0.0.0"
    api_port: int = 8000

    qdrant_host: str = "localhost"
    qdrant_port: int = 6333

    qdrant_collection: str = "ecs_knowledge_base"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "kognit_admin"
    postgres_password: str = "kognit_password"
    postgres_db: str = "kognit_db"

    redis_host: str = "localhost"
    redis_port: int = 6379

    jwt_secret_key: str = "CHANGE_THIS_IN_PRODUCTION"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60 * 24

    groq_api_key: str | None = None

    groq_model: str = "qwen/qwen3.8-27b"

    tavily_api_key: str | None = None

    dense_model: str = "BAAI/bge-large-en-v1.5"

    sparse_model: str = "Qdrant/bm25"

    reranker_model: str = "BAAI/bge-reranker-large"

    vision_ocr_enabled: bool = False
    vision_ocr_model: str = "qwen/qwen3.8-27b"

    rate_limit_enabled: bool = True
    rate_limit_chat_per_minute: int = 12
    rate_limit_chat_per_day: int = 150
    rate_limit_auth_per_minute: int = 10
    trusted_proxies: str = ""


    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings: #allows environment variables and .env values to populate the configuration
    return Settings()


settings = get_settings()