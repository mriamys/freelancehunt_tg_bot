from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr
from typing import List


class Settings(BaseSettings):
    FH_TOKEN: str
    BOT_TOKEN: SecretStr
    CHAT_ID: int
    GEMINI_KEYS: str
    GEMINI_MODELS: str = ""

    @property
    def gemini_keys_list(self) -> List[str]:
        return [k.strip() for k in self.GEMINI_KEYS.split(",") if k.strip()]

    @property
    def gemini_models_list(self) -> List[str]:
        return [m.strip() for m in self.GEMINI_MODELS.split(",") if m.strip()]

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )


settings = Settings()
