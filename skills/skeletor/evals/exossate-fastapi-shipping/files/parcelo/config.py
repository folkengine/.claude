from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    database_url: str
    redis_url: str
    jwt_secret: str
    jwt_ttl_minutes: int = 60
    stripe_api_key: str
    stripe_webhook_secret: str
    carrier_base_url: str
    carrier_token: str
    enable_debug_routes: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
