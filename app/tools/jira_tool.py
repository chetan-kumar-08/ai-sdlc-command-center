from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.tools.base import ToolResult


def _jira_path() -> Path:
    return get_settings().root_dir / "app" / "data" / "mock_jira.json"


def load_issues() -> list[dict[str, Any]]:
    path = _jira_path()
    return json.loads(path.read_text(encoding="utf-8"))


def get_issue(jira_id: str) -> ToolResult:
    issues = load_issues()
    for issue in issues:
        if issue["id"].lower() == jira_id.lower():
            return ToolResult("jira.get_issue", issue, f"Found issue {jira_id}")
    return ToolResult("jira.get_issue", None, f"Issue {jira_id} not found")


def list_sprint_issues() -> ToolResult:
    issues = load_issues()
    return ToolResult("jira.list_sprint_issues", issues, f"Loaded {len(issues)} sprint issues")
