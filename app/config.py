from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central application settings.

    Values can be overridden through environment variables or a local .env file.
    """

    app_name: str = "Local AI SDLC Command Center"
    ollama_host: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.1:8b"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    chroma_path: str = ".chroma"
    collection_name: str = "sdlc_codebase"
    max_context_chunks: int = 6
    max_input_chars: int = 12000
    root_dir: Path = Path(__file__).resolve().parents[1]

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()
