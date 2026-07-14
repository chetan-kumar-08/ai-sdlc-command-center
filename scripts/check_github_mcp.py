from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.mcp.github_mcp_client import GitHubMCPClient


def main() -> None:
    client = GitHubMCPClient()
    tools = client.list_tools()
    print("\nAvailable GitHub MCP tools:\n")
    for tool in tools:
        print(f"- {tool.name}: {(tool.description or '')[:120]}")
    print("\nTool schemas written to logs/github_mcp_tool_schemas.json")


if __name__ == "__main__":
    main()
