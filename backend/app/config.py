from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    chroma_path: str = "./data/chroma"
    database_path: str = "./data/app.db"
    source_path: str = "./data/source"
    frontend_origin: str = "http://localhost:3000"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    def resolve(self, value: str) -> Path:
        path = Path(value)
        return path if path.is_absolute() else Path.cwd() / path


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
