
from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "Cozy Player"
    APP_ENV: str = "development"
    DEBUG: bool = True

    # PostgreSQL
    DATABASE_URL: str

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # MinIO
    MINIO_ENDPOINT: str = "http://localhost:9000"
    MINIO_ROOT_USER: str
    MINIO_ROOT_PASSWORD: SecretStr
    MINIO_BUCKET: str = "music"
    MINIO_REGION: str = "us-east-1"

    MAX_UPLOAD_SIZE: int = 500 * 1024 * 1024  # 500 MB

    # Celery
    CELERY_BROKER_URL: str = "redis://localhost:6379/2"

    # Authentication
    JWT_SECRET_KEY: SecretStr
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15

    REFRESH_TOKEN_IDLE_DAYS: int = 7
    REFRESH_TOKEN_ABSOLUTE_DAYS: int = 30

    REFRESH_TOKEN_COOKIE_NAME: str = "refresh_token"
    REFRESH_TOKEN_COOKIE_PATH: str = "/api/v1/auth"

    PASSWORD_HASH_CONCURRENCY: int = Field(
    default=4,
    ge=1,
    )


    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

