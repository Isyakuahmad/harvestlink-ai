from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "HarvestLink AI"
    environment: str = "development"
    debug: bool = False
    database_url: str = "sqlite:///./harvestlink.db"
    secret_key: str = "development-only-secret-change-before-deployment-32chars"
    access_token_expire_minutes: int = 30
    cors_origins: str = "http://localhost:3000"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def validate_production_security(self):
        if self.environment.lower() in {"production", "prod"}:
            unsafe_secrets = {
                "change-me-in-production",
                "development-only-secret-change-before-deployment-32chars",
                "replace-with-a-long-random-secret-before-deployment",
            }
            if self.secret_key in unsafe_secrets or len(self.secret_key) < 32:
                raise ValueError(
                    "Production requires a SECRET_KEY of at least 32 characters "
                    "that is not a known placeholder."
                )

        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
