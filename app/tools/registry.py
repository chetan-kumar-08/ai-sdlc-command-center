from app.tools.base import ToolRegistry
from app.tools.cicd_tool import read_ci_logs
from app.tools.codebase_tool import get_git_diff, get_repo_summary
from app.tools.jira_tool import get_issue, list_sprint_issues
from app.tools.security_tool import scan_text


def build_tool_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register("jira.get_issue", get_issue)
    registry.register("jira.list_sprint_issues", list_sprint_issues)
    registry.register("cicd.read_logs", read_ci_logs)
    registry.register("codebase.summary", get_repo_summary)
    registry.register("git.diff", get_git_diff)
    registry.register("security.scan_text", scan_text)
    return registry
