import logging
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("kognit.config")

_INSECURE_JWT_DEFAULTS = {
    "",
    "CHANGE_THIS_IN_PRODUCTION",
    "<strong-random-secret>",
    "secret",
    "dev",
}

_INSECURE_DB_PASSWORDS = {
    "",
    "kognit_password",
    "postgres",
    "password",
    "changeme",
}


class Settings(BaseSettings):
    app_name: str = "KOGNIT"
    environment: str = "development"

    api_host: str = "0.0.0.0"
    api_port: int = 8000

    cors_origins: str = (
        "http://localhost:3000,http://127.0.0.1:3000,"
        "http://localhost:5500,http://127.0.0.1:5500,"
        "http://localhost:8000,http://127.0.0.1:8000"
    )

    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_api_key: str = ""
    qdrant_collection: str = "ecs_knowledge_base"

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "kognit_admin"
    postgres_password: str = "kognit_password"
    postgres_db: str = "kognit_db"

    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_password: str = ""

    jwt_secret_key: str = "CHANGE_THIS_IN_PRODUCTION"
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "kognit"
    jwt_audience: str = "kognit-api"
    jwt_access_token_expire_minutes: int = 60 * 24

    cookie_secure: bool | None = None
    cookie_samesite: str = "lax"
    cookie_domain: str = ""
    csrf_enabled: bool = True

    groq_api_key: str | None = None
    groq_model: str = "qwen/qwen3.8-27b"
    tavily_api_key: str | None = None

    dense_model: str = "BAAI/bge-large-en-v1.5"
    sparse_model: str = "Qdrant/bm25"
    reranker_model: str = "BAAI/bge-reranker-large"

    vision_ocr_enabled: bool = False
    vision_ocr_model: str = "qwen/qwen3.8-27b"

    max_upload_size_bytes: int = 25 * 1024 * 1024
    max_pdf_pages: int = 500

    rate_limit_enabled: bool = True
    rate_limit_fail_closed: bool | None = None
    rate_limit_chat_per_minute: int = 12
    rate_limit_chat_per_day: int = 150
    rate_limit_auth_per_minute: int = 10
    rate_limit_auth_account_per_minute: int = 8
    rate_limit_upload_per_minute: int = 10
    rate_limit_download_per_minute: int = 60
    rate_limit_admin_per_minute: int = 30
    trusted_proxies: str = ""

    # User Management, RBAC & Institutional Policies
    allowed_email_domains: str = ""
    registration_mode: str = "open"  # open | approval_required | invite_only
    invitation_expire_hours: int = 72
    password_reset_expire_minutes: int = 30
    enforce_course_enrollment: bool = False
    activity_retention_days: int = 30
    default_attendance_normal_threshold: float = 75.0
    default_attendance_reduced_threshold: float = 50.0
    default_attendance_reduced_ratio: float = 0.5
    default_attendance_below_action: str = "manual_review"
    quota_super_admin_per_minute: int = 60
    quota_super_admin_per_day: int = 1000
    quota_admin_per_minute: int = 40
    quota_admin_per_day: int = 500
    quota_teacher_per_minute: int = 25
    quota_teacher_per_day: int = 300
    quota_student_per_minute: int = 12
    quota_student_per_day: int = 150
    estimated_cost_per_1k_tokens_usd: float = 0.0005

    # Optional SMTP email delivery (password resets & invitations)
    app_public_url: str = "http://localhost:5500"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = "noreply@kognit.local"
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False

    # Optional Admin TOTP MFA (false locally so dev doesn't lock out; true recommended in prod)
    admin_mfa_required: bool | None = None
    mfa_encryption_key: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    @property
    def allowed_origins_list(self) -> list[str]:
        return [
            origin.strip().rstrip("/")
            for origin in (self.cors_origins or "").split(",")
            if origin.strip()
        ]

    @property
    def allowed_email_domains_list(self) -> list[str]:
        return [
            domain.strip().lower().lstrip("@")
            for domain in (self.allowed_email_domains or "").split(",")
            if domain.strip()
        ]

    @property
    def effective_cookie_secure(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.is_production

    @property
    def effective_rate_limit_fail_closed(self) -> bool:
        if self.rate_limit_fail_closed is not None:
            return self.rate_limit_fail_closed
        return self.is_production

    @property
    def effective_admin_mfa_required(self) -> bool:
        if self.admin_mfa_required is not None:
            return self.admin_mfa_required
        return self.is_production

    def validate_startup_settings(self) -> None:
        jwt_val = (self.jwt_secret_key or "").strip()
        db_pw = (self.postgres_password or "").strip()

        if self.is_production:
            if jwt_val in _INSECURE_JWT_DEFAULTS or len(jwt_val) < 32:
                raise RuntimeError(
                    "Production startup blocked: JWT_SECRET_KEY must be set to a "
                    "strong random secret of at least 32 characters."
                )
            if db_pw in _INSECURE_DB_PASSWORDS or len(db_pw) < 12:
                raise RuntimeError(
                    "Production startup blocked: POSTGRES_PASSWORD must be changed "
                    "from default and be at least 12 characters."
                )
            if "*" in self.allowed_origins_list:
                raise RuntimeError(
                    "Production startup blocked: CORS_ORIGINS cannot contain wildcard '*'."
                )
        else:
            if jwt_val in _INSECURE_JWT_DEFAULTS or len(jwt_val) < 32:
                logger.warning(
                    "SECURITY WARNING: JWT_SECRET_KEY is using a default or weak value "
                    "(acceptable only for local development)."
                )
            if db_pw in _INSECURE_DB_PASSWORDS:
                logger.warning(
                    "SECURITY WARNING: POSTGRES_PASSWORD is using a default value "
                    "(change before deployment)."
                )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
