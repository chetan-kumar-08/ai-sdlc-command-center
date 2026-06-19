from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    root_dir: Path = Path(__file__).resolve().parents[1]

    app_name: str = "AI SDLC Command Center"
    default_github_owner: str = "chetan-kumar-08"

    ollama_host: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.1:8b"

    max_input_chars: int = 12000

    github_personal_access_token: str = ""
    github_mcp_docker_image: str = "ghcr.io/github/github-mcp-server"
    github_mcp_toolsets: str = "repos,pull_requests,issues,actions,code_security"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
