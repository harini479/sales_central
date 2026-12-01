from typing import Optional
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/postgres"
    SUPABASE_URL: Optional[str] = None
    SUPABASE_SERVICE_ROLE_KEY: Optional[str] = None
    SUPABASE_ANON_KEY: Optional[str] = None

    JWT_SECRET: str = "CHANGE_ME_SET_JWT_SECRET_IN_ENV"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    PHONE_HASH_SALT: str = "CHANGE_ME_SET_PHONE_HASH_SALT_IN_ENV"
    PHONE_ENCRYPTION_KEY: str = "CHANGE_ME_SET_PHONE_ENCRYPTION_KEY_IN_ENV"

    LOCAL_EMBEDDING_MODEL: str = "BAAI/bge-m3"

    # Optional separate FSM Supabase PostgreSQL URL (if omitted, runs in DEMO_FALLBACK mode)
    FSM_DATABASE_URL: Optional[str] = None
    INTERNAL_SYNC_SECRET: str = "CHANGE_ME_SET_INTERNAL_SYNC_SECRET_IN_ENV"

    ENVIRONMENT: str = "development"
    PORT: int = 8000
    HOST: str = "0.0.0.0"

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.ENVIRONMENT.lower() == "production":
            for field_name in (
                "JWT_SECRET",
                "PHONE_HASH_SALT",
                "PHONE_ENCRYPTION_KEY",
                "INTERNAL_SYNC_SECRET",
            ):
                val = getattr(self, field_name, "")
                if not val or val.startswith("CHANGE_ME_"):
                    raise ValueError(f"{field_name} must be configured securely in production.")
        return self

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
