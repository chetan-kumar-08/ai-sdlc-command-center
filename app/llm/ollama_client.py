from __future__ import annotations

import logging
from typing import Iterable

from ollama import Client

from app.config import get_settings

logger = logging.getLogger(__name__)


class LocalLLM:
    """Small wrapper around Ollama.

    The wrapper keeps the rest of the application independent from a specific LLM
    provider. If Ollama is unavailable, it returns a safe fallback so the demo can
    still run.
    """

    def __init__(self) -> None:
        settings = get_settings()
        self.model = settings.ollama_model
        self.client = Client(host=settings.ollama_host)

    def chat(
        self,
        system: str,
        user: str,
        temperature: float = 0.1,
        max_tokens: int = 1200,
    ) -> str:
        try:
            response = self.client.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                options={"temperature": temperature, "num_predict": max_tokens},
                stream=False,
            )
            if isinstance(response, dict):
                return response.get("message", {}).get("content", "").strip()
            message = getattr(response, "message", None)
            if message and hasattr(message, "content"):
                return message.content.strip()
            return str(response).strip()
        except Exception as exc:  # pragma: no cover - depends on local Ollama
            logger.warning("Ollama unavailable or model not pulled: %s", exc)
            return (
                "[LLM fallback mode] Ollama is not available. "
                "Run `ollama serve` and `ollama pull llama3.1:8b` for full AI output."
            )
