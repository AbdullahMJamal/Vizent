from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    gcp_project_id: str = ""
    gcp_region: str = "asia-south1"
    gcs_bucket: str = ""

    gemini_api_key: str = ""
    gemini_model_fast: str = "gemini-3.5-flash-lite"
    gemini_model_reasoning: str = "gemini-3.5-flash-lite"

    frontend_origin: str = "http://localhost:3000"
    port: int = 8000
    demo_mode: bool = True

    auth_manager_email: str = "manager@vizent.store"
    auth_manager_password: str = "Vizent@2026"
    auth_receiver_email: str = "receiver@vizent.store"
    auth_receiver_password: str = "Vizent@2026"

    app_name: str = "VIZENT"
    app_tagline: str = "See clearly. Operate intelligently."


@lru_cache
def get_settings() -> Settings:
    return Settings()
