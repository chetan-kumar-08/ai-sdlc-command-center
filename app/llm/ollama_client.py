from __future__ import annotations

import logging
import time
from typing import Iterable

from ollama import Client

from app.config import get_settings

logger = logging.getLogger("llm")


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
        started = time.perf_counter()
        logger.info("LLM CALL | model=%s | user_chars=%s | system_chars=%s | max_tokens=%s", self.model, len(user), len(system), max_tokens)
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
                output = response.get("message", {}).get("content", "").strip()
            else:
                message = getattr(response, "message", None)
                if message and hasattr(message, "content"):
                    output = message.content.strip()
                else:
                    output = str(response).strip()
            logger.info("LLM RESULT | model=%s | output_chars=%s | elapsed_ms=%s", self.model, len(output), round((time.perf_counter() - started) * 1000, 2))
            return output
        except Exception as exc:  # pragma: no cover - depends on local Ollama
            logger.warning("LLM ERROR | model=%s | elapsed_ms=%s | error=%s", self.model, round((time.perf_counter() - started) * 1000, 2), exc)
            return (
                "[LLM fallback mode] Ollama is not available. "
                "Run `ollama serve` and `ollama pull llama3.1:8b` for full AI output."
            )
