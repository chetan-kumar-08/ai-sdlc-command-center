from __future__ import annotations

import logging

from app.tools.base import ToolRegistry
from app.tools.cicd_tool import read_ci_logs
from app.tools.jira_tool import get_issue, list_sprint_issues
from app.tools.security_tool import scan_text

logger = logging.getLogger("tools")


def build_tool_registry() -> ToolRegistry:
    """Build only the local tools still used in the cleaned project.

    Removed old tools:
    - codebase.summary
    - git.diff
    - local ingest/RAG tools

    GitHub code and PR data now come only from GitHub MCP.
    """
    registry = ToolRegistry()
    registry.register("jira.get_issue", get_issue)
    registry.register("jira.list_sprint_issues", list_sprint_issues)
    registry.register("cicd.read_logs", read_ci_logs)
    registry.register("security.scan_text", scan_text)
    logger.info("TOOLS | registry.build | tools=%s", registry.names())
    return registry
