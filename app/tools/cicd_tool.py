from __future__ import annotations

from pathlib import Path

from app.config import get_settings
from app.tools.base import ToolResult


def _log_path() -> Path:
    return get_settings().root_dir / "app" / "data" / "ci_logs.txt"


def read_ci_logs() -> ToolResult:
    path = _log_path()
    text = path.read_text(encoding="utf-8", errors="ignore")
    failures = []
    for line in text.splitlines():
        upper = line.upper()
        if "FAIL" in upper or "ERROR" in upper or "TIMEOUT" in upper:
            failures.append(line)
    return ToolResult(
        "cicd.read_logs",
        {"raw": text, "failures": failures, "failure_count": len(failures)},
        f"Detected {len(failures)} CI/CD failure signals",
    )
