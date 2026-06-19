from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

try:
    from rich.logging import RichHandler
except Exception:  # pragma: no cover
    RichHandler = None

LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)


def _formatter() -> logging.Formatter:
    return logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def _add_file_handler(logger: logging.Logger, filename: str) -> None:
    path = LOG_DIR / filename
    if any(isinstance(h, RotatingFileHandler) and getattr(h, "baseFilename", "") == str(path.resolve()) for h in logger.handlers):
        return
    handler = RotatingFileHandler(path, maxBytes=2_000_000, backupCount=5, encoding="utf-8")
    handler.setFormatter(_formatter())
    logger.addHandler(handler)


def configure_logging() -> None:
    """Configure application-wide structured logs.

    Log files created:
    - logs/app.log              All app events
    - logs/api.log              FastAPI endpoint calls
    - logs/github_mcp_calls.log MCP tool calls/results
    - logs/github_mcp_agent.log Agentic GitHub workflows
    - logs/llm.log              Ollama request lifecycle
    - logs/sdlc_agent.log       Test/risk/release workflows
    - logs/tools.log            Local mock Jira/CI/security tools
    - logs/ui.log               Streamlit API calls
    """
    root = logging.getLogger()
    root.setLevel(logging.INFO)

    if not any(getattr(h, "_ai_sdlc_console", False) for h in root.handlers):
        if RichHandler:
            console = RichHandler(rich_tracebacks=True, markup=False)
            console.setFormatter(logging.Formatter("%(message)s"))
        else:
            console = logging.StreamHandler()
            console.setFormatter(_formatter())
        console._ai_sdlc_console = True  # type: ignore[attr-defined]
        root.addHandler(console)

    _add_file_handler(root, "app.log")

    named_logs = {
        "api": "api.log",
        "github_mcp_calls": "github_mcp_calls.log",
        "github_mcp_agent": "github_mcp_agent.log",
        "llm": "llm.log",
        "sdlc_agent": "sdlc_agent.log",
        "tools": "tools.log",
        "ui": "ui.log",
    }

    for logger_name, filename in named_logs.items():
        logger = logging.getLogger(logger_name)
        logger.setLevel(logging.INFO)
        logger.propagate = True
        _add_file_handler(logger, filename)
