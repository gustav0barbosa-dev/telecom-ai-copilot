from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # O .env fica na raiz do projeto; no Docker as variáveis chegam pelo compose.
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    database_url: str
    jwt_secret: str = Field(min_length=32)
    jwt_hours: int = 8
    admin_email: str = "admin@copilot.local"
    admin_password: str = Field(min_length=10)

    embedding_provider: Literal["fastembed", "hash"] = "fastembed"
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    min_similarity: float = 0.35

    llm_provider: Literal["none", "openai_compatible"] = "none"
    llm_base_url: str = ""
    llm_model: str = ""
    llm_api_key: str = ""
    llm_max_tokens: int = 700
    llm_max_tokens_param: str = "max_tokens"
    llm_timeout_seconds: float = 60
    llm_price_input: float = 0
    llm_price_output: float = 0

    max_messages_per_minute: int = 15
    max_upload_mb: int = 10


@lru_cache
def get_settings() -> Settings:
    return Settings()
