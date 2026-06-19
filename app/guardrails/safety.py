from __future__ import annotations

import re
from app.config import get_settings

DANGEROUS_COMMANDS = [
    r"rm\s+-rf\s+/",
    r"format\s+[a-zA-Z]:",
    r"del\s+/f\s+/s\s+/q\s+C:\\\\",
    r"DROP\s+DATABASE",
    r"TRUNCATE\s+TABLE",
]


def validate_user_input(text: str) -> None:
    settings = get_settings()
    if not text or not text.strip():
        raise ValueError("Input cannot be empty")
    if len(text) > settings.max_input_chars:
        raise ValueError(f"Input is too long. Max allowed: {settings.max_input_chars} characters")
    for pattern in DANGEROUS_COMMANDS:
        if re.search(pattern, text, re.IGNORECASE):
            raise ValueError("Input contains a dangerous command pattern and was blocked")


def ensure_grounded_answer(answer: str, requires_sources: bool = True) -> str:
    if not requires_sources:
        return answer
    if "source" in answer.lower() or "file" in answer.lower():
        return answer
    return answer + "\n\nGuardrail note: verify this response against the listed retrieved source files before using it."
