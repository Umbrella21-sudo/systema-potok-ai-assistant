from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    openai_api_key: str = ""
    openai_model: str = "gpt-5.6-luna"
    crm_api_token: str = "change-me"
    crm_base_url: str = "http://127.0.0.1:8000"
    telegram_bot_token: str = ""
    allowed_telegram_user_ids: str = ""
    database_url: str = "sqlite:///data/crm.db"
    request_timeout_seconds: int = 15
    max_user_message_length: int = 3000
    max_tool_calls_per_request: int = 12
    telegram_requests_per_minute: int = 8
    telegram_global_concurrency: int = 4

    @property
    def database_path(self) -> Path:
        return Path(self.database_url.removeprefix("sqlite:///"))

    @property
    def allowed_users(self) -> set[int]:
        return {int(x) for x in self.allowed_telegram_user_ids.split(",") if x.strip().isdigit()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
