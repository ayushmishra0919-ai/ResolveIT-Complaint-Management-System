"""Application configuration classes for Development, Testing, and Production."""

import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def normalize_database_url(raw_url: str | None) -> str | None:
    """Normalize PostgreSQL URLs to use the psycopg v3 SQLAlchemy driver.

    Hosting providers like Render often supply `postgres://` or `postgresql://`
    connection strings. SQLAlchemy 2.x expects `postgresql+psycopg://` when
    using psycopg 3.
    """
    if not raw_url:
        return None
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql+psycopg://", 1)
    if raw_url.startswith("postgresql://"):
        return raw_url.replace("postgresql://", "postgresql+psycopg://", 1)
    return raw_url


def _env_bool(key: str, default: bool = False) -> bool:
    value = os.environ.get(key)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(key: str, default: int) -> int:
    try:
        return int(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


class BaseConfig:
    """Shared defaults across all environments."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-insecure-secret-change-me")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
    }

    # Session & CSRF security
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", default=False)
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", default=False)

    # Pagination
    ITEMS_PER_PAGE = 10

    # Password Reset
    PASSWORD_RESET_EXPIRES_MINUTES = _env_int("PASSWORD_RESET_EXPIRES_MINUTES", 15)

    # Email / SMTP Configuration (environment-driven, never hardcoded)
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "").strip()
    MAIL_PORT = _env_int("MAIL_PORT", 587)
    MAIL_USE_TLS = _env_bool("MAIL_USE_TLS", default=True)
    MAIL_USE_SSL = _env_bool("MAIL_USE_SSL", default=False)
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "").strip()
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER", "no-reply@resolveit.local").strip()
    MAIL_DEV_CONSOLE_MODE = _env_bool("MAIL_DEV_CONSOLE_MODE", default=True)

    # File Upload Configuration
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", str(BASE_DIR / "instance" / "uploads"))
    MAX_CONTENT_LENGTH = _env_int("MAX_UPLOAD_MB", 5) * 1024 * 1024
    ALLOWED_UPLOAD_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp", "pdf", "txt", "doc", "docx"}

    # SLA Target Hours (used to compute overdue tickets)
    SLA_HOURS = {
        "High": _env_int("SLA_HIGH_HOURS", 24),
        "Medium": _env_int("SLA_MEDIUM_HOURS", 72),
        "Low": _env_int("SLA_LOW_HOURS", 120),
    }

    # Rate Limiting (max_attempts, window_seconds)
    RATELIMIT_ENABLED = _env_bool("RATELIMIT_ENABLED", default=True)
    LOGIN_RATE_LIMIT = (_env_int("LOGIN_MAX_ATTEMPTS", 10), _env_int("LOGIN_WINDOW_SECONDS", 300))
    RESET_RATE_LIMIT = (_env_int("RESET_MAX_ATTEMPTS", 5), _env_int("RESET_WINDOW_SECONDS", 900))


class DevelopmentConfig(BaseConfig):
    """Local development configuration."""

    DEBUG = True
    SQLALCHEMY_DATABASE_URI = (
        normalize_database_url(os.environ.get("DATABASE_URL"))
        or f"sqlite:///{BASE_DIR / 'instance' / 'resolveit_dev.db'}"
    )


class TestingConfig(BaseConfig):
    """Automated test configuration."""

    TESTING = True
    DEBUG = False
    WTF_CSRF_ENABLED = True
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_SECURE = False
    RATELIMIT_ENABLED = False
    MAIL_DEV_CONSOLE_MODE = False
    SQLALCHEMY_DATABASE_URI = (
        normalize_database_url(os.environ.get("TEST_DATABASE_URL")) or "sqlite:///:memory:"
    )
    SQLALCHEMY_ENGINE_OPTIONS = {}


class ProductionConfig(BaseConfig):
    """Production configuration for Render / PostgreSQL deployment."""

    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", default=True)
    REMEMBER_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", default=True)
    MAIL_DEV_CONSOLE_MODE = False  # Never print reset links to logs in production
    SQLALCHEMY_DATABASE_URI = normalize_database_url(os.environ.get("DATABASE_URL"))

    @classmethod
    def validate(cls) -> None:
        secret = os.environ.get("SECRET_KEY", "")
        if not secret or secret == "dev-only-insecure-secret-change-me":
            raise RuntimeError("SECRET_KEY must be set to a strong value in production.")
        if not cls.SQLALCHEMY_DATABASE_URI:
            raise RuntimeError("DATABASE_URL must be configured in production.")


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
