from __future__ import annotations

import logging
from pathlib import Path

from app.config import get_settings
from app.tools.base import ToolResult

logger = logging.getLogger("tools")


def _log_path() -> Path:
    return get_settings().root_dir / "app" / "data" / "ci_logs.txt"


def read_ci_logs() -> ToolResult:
    path = _log_path()
    logger.info("TOOLS | cicd.read_logs | path=%s", path)
    text = path.read_text(encoding="utf-8", errors="ignore")
    lines = text.splitlines()
    failures = []
    for line in lines:
        upper = line.upper()
        if "FAIL" in upper or "ERROR" in upper or "TIMEOUT" in upper:
            failures.append(line)
    logger.info("TOOLS | cicd.read_logs | failure_count=%s | lines=%s", len(failures), len(lines))
    return ToolResult(
        "cicd.read_logs",
        {"raw": text, "failures": failures, "failure_count": len(failures)},
        f"Detected {len(failures)} CI/CD failure signals",
    )
