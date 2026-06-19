from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)

logger = logging.getLogger("github_mcp_calls")
logger.setLevel(logging.INFO)

if not logger.handlers:
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")

    file_handler = logging.FileHandler(LOG_DIR / "github_mcp_calls.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)


class GitHubMCPError(RuntimeError):
    pass


@dataclass(frozen=True)
class MCPToolInfo:
    name: str
    description: str
    input_schema: dict[str, Any]


def _mask_sensitive_values(data: Any) -> Any:
    if isinstance(data, dict):
        masked = {}
        for key, value in data.items():
            key_lower = str(key).lower()
            if any(secret_word in key_lower for secret_word in ["token", "password", "secret", "key"]):
                masked[key] = "***MASKED***"
            else:
                masked[key] = _mask_sensitive_values(value)
        return masked
    if isinstance(data, list):
        return [_mask_sensitive_values(item) for item in data]
    return data


def _safe_json(data: Any, max_chars: int = 4000) -> str:
    try:
        text = json.dumps(_mask_sensitive_values(data), ensure_ascii=False, indent=2, default=str)
    except Exception:
        text = str(data)
    return text[:max_chars] + "...<truncated>" if len(text) > max_chars else text


class GitHubMCPClient:
    """MCP-only client for the official GitHub MCP Server running through Docker.

    This class does not call GitHub CLI and does not call GitHub REST directly.
    """

    def __init__(self) -> None:
        load_dotenv()
        self.token = os.getenv("GITHUB_PERSONAL_ACCESS_TOKEN")
        self.image = os.getenv("GITHUB_MCP_DOCKER_IMAGE", "ghcr.io/github/github-mcp-server")
        self.toolsets = os.getenv("GITHUB_MCP_TOOLSETS", "repos,pull_requests,issues,actions,code_security")
        if not self.token:
            raise GitHubMCPError("GITHUB_PERSONAL_ACCESS_TOKEN is missing. Add it to .env")

    def _server_params(self) -> StdioServerParameters:
        logger.info(
            "MCP SERVER PARAMS | image=%s | toolsets=%s | transport=stdio/docker",
            self.image,
            self.toolsets,
        )
        return StdioServerParameters(
            command="docker",
            args=[
                "run",
                "-i",
                "--rm",
                "-e",
                "GITHUB_PERSONAL_ACCESS_TOKEN",
                "-e",
                "GITHUB_TOOLSETS",
                self.image,
            ],
            env={
                "GITHUB_PERSONAL_ACCESS_TOKEN": self.token,
                "GITHUB_TOOLSETS": self.toolsets,
            },
        )

    async def _list_tools_async(self) -> list[MCPToolInfo]:
        started = time.perf_counter()
        logger.info("MCP LIST_TOOLS | starting")
        try:
            async with stdio_client(self._server_params()) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.list_tools()
                    tools = [
                        MCPToolInfo(
                            name=tool.name,
                            description=tool.description or "",
                            input_schema=dict(tool.inputSchema or {}),
                        )
                        for tool in result.tools
                    ]
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.info(
                "MCP LIST_TOOLS | success | elapsed_ms=%s | tool_count=%s | tools=%s",
                elapsed_ms,
                len(tools),
                ", ".join(tool.name for tool in tools),
            )
            (LOG_DIR / "github_mcp_tool_schemas.json").write_text(
                json.dumps([tool.__dict__ for tool in tools], indent=2, ensure_ascii=False, default=str),
                encoding="utf-8",
            )
            return tools
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.exception("MCP LIST_TOOLS | failed | elapsed_ms=%s | error=%s", elapsed_ms, str(exc))
            raise

    async def _call_tool_async(self, tool_name: str, arguments: dict[str, Any]) -> str:
        started = time.perf_counter()
        logger.info("MCP CALL | tool=%s | args=%s", tool_name, _safe_json(arguments))
        try:
            async with stdio_client(self._server_params()) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool(tool_name, arguments)
            result_text = self.result_to_text(result)
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.info(
                "MCP RESULT | tool=%s | elapsed_ms=%s | preview=%s",
                tool_name,
                elapsed_ms,
                result_text[:3000].replace("\n", "\\n") if result_text else "",
            )
            return result_text
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.exception(
                "MCP ERROR | tool=%s | elapsed_ms=%s | args=%s | error=%s",
                tool_name,
                elapsed_ms,
                _safe_json(arguments),
                str(exc),
            )
            raise

    def list_tools(self) -> list[MCPToolInfo]:
        return asyncio.run(self._list_tools_async())

    def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> str:
        return asyncio.run(self._call_tool_async(tool_name, arguments))

    @staticmethod
    def result_to_text(result: Any) -> str:
        parts: list[str] = []
        for item in getattr(result, "content", []) or []:
            item_type = getattr(item, "type", None)
            if item_type == "text" and hasattr(item, "text"):
                parts.append(item.text)
            elif item_type == "resource" and hasattr(item, "resource"):
                resource = item.resource
                uri = getattr(resource, "uri", None)
                text = getattr(resource, "text", None)
                if uri:
                    parts.append(f"RESOURCE: {uri}")
                if text:
                    parts.append(str(text))
            else:
                try:
                    parts.append(json.dumps(item.model_dump(), indent=2, default=str))
                except Exception:
                    parts.append(str(item))
        return "\n\n".join(parts).strip()


def find_tool(tools: list[MCPToolInfo], candidates: list[str], contains_all: list[str] | None = None) -> MCPToolInfo:
    by_name = {tool.name: tool for tool in tools}
    for candidate in candidates:
        if candidate in by_name:
            return by_name[candidate]
    lowered = [(tool.name.lower(), tool) for tool in tools]
    for candidate in candidates:
        c = candidate.lower()
        for name, tool in lowered:
            if c in name:
                return tool
    if contains_all:
        required = [x.lower() for x in contains_all]
        for name, tool in lowered:
            if all(word in name for word in required):
                return tool
    available = ", ".join(sorted(by_name))
    raise GitHubMCPError(
        "Could not find required GitHub MCP tool. "
        f"Tried candidates={candidates}, contains_all={contains_all}. Available tools: {available}"
    )


def parse_json_or_none(text: str) -> Any | None:
    try:
        return json.loads(text)
    except Exception:
        return None


def extract_paths_from_text(text: str, max_paths: int = 8) -> list[str]:
    paths: list[str] = []
    pattern = re.compile(
        r"(?P<path>[A-Za-z0-9_./\\-]+\."
        r"(py|java|js|ts|tsx|jsx|go|rs|md|yml|yaml|json|xml|properties|gradle|sql))"
    )
    for match in pattern.finditer(text):
        path = match.group("path").replace("\\", "/")
        if path.startswith("http") or path.startswith("github.com"):
            continue
        if path not in paths:
            paths.append(path)
        if len(paths) >= max_paths:
            break
    return paths
