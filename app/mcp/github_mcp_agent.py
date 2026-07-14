from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import asdict
from typing import Any

from app.agents.prompts import CODE_QA_SYSTEM, CODE_REVIEW_SYSTEM
from app.config import get_settings
from app.guardrails.safety import validate_user_input
from app.llm.ollama_client import LocalLLM
from app.mcp.github_mcp_client import (
    GitHubMCPClient,
    GitHubMCPError,
    extract_paths_from_text,
    find_tool,
    parse_json_or_none,
)
from app.models import Finding, GitHubPullRequestInfo, GitHubRepoInfo, ReviewResponse
from app.tools.security_tool import scan_text

logger = logging.getLogger("github_mcp_agent")


JAVA_SAMPLE_DIRECT_PATHS = {
    "auth": [
        "src/main/java/com/demo/auth/AuthRest.java",
        "src/main/java/com/demo/auth/AuthService.java",
        "src/main/java/com/demo/auth/TokenValidator.java",
    ],
    "order": [
        "src/main/java/com/demo/order/OrderHistoryService.java",
        "src/main/java/com/demo/order/OrderRepository.java",
        "src/main/java/com/demo/order/OrderSummary.java",
    ],
    "payment": [
        "src/main/java/com/demo/payment/PaymentGateway.java",
        "src/main/java/com/demo/payment/PaymentResult.java",
        "src/main/java/com/demo/payment/PaymentService.java",
    ],
    "user": [
        "src/main/java/com/demo/user/UnauthorizedException.java",
        "src/main/java/com/demo/user/UserController.java",
        "src/main/java/com/demo/user/UserProfile.java",
        "src/main/java/com/demo/user/UserRepository.java",
        "src/main/java/com/demo/user/UserService.java",
    ],
}


class GitHubMCPAgent:
    """Agentic workflows backed by the official GitHub MCP Server.

    This class is pure MCP for GitHub data access:
    - No GitHub CLI
    - No direct GitHub REST calls
    - No local clone/ingest for RAG Q&A or PR Review
    """

    def __init__(self) -> None:
        self.client = GitHubMCPClient()
        self.llm = LocalLLM()
        self.settings = get_settings()

    def list_tools(self) -> list[dict[str, Any]]:
        started = time.perf_counter()
        logger.info("AGENT | list_tools | start")
        tools = [asdict(tool) for tool in self.client.list_tools()]
        logger.info("AGENT | list_tools | success | tool_count=%s | elapsed_ms=%s", len(tools), round((time.perf_counter() - started) * 1000, 2))
        return tools

    def _tools(self):
        tools = self.client.list_tools()
        return {
            "search_code": find_tool(tools, ["search_code"], contains_all=["search", "code"]),
            "get_file_contents": find_tool(tools, ["get_file_contents", "get_file_content", "get_contents"], contains_all=["file"]),
            "search_repositories": find_tool(tools, ["search_repositories"], contains_all=["search", "repositories"]),
            "list_pull_requests": find_tool(tools, ["list_pull_requests"], contains_all=["pull", "requests"]),
            "pull_request_read": find_tool(tools, ["pull_request_read", "get_pull_request"], contains_all=["pull", "request"]),
        }

    def list_repositories(self, owner: str | None = None) -> list[GitHubRepoInfo]:
        started = time.perf_counter()
        owner = owner or self.settings.default_github_owner
        validate_user_input(owner)
        logger.info("AGENT | list_repositories | start | owner=%s", owner)
        tools = self._tools()
        query = f"user:{owner}"
        raw = self.client.call_tool(tools["search_repositories"].name, {"query": query})
        data = parse_json_or_none(raw)
        repos: list[GitHubRepoInfo] = []

        items = []
        if isinstance(data, dict):
            items = data.get("items") or data.get("repositories") or []
        elif isinstance(data, list):
            items = data

        for item in items:
            if not isinstance(item, dict):
                continue
            full_name = item.get("full_name") or item.get("nameWithOwner") or item.get("name_with_owner") or item.get("name")
            if not full_name:
                continue
            name = str(full_name).split("/")[-1]
            repos.append(
                GitHubRepoInfo(
                    name=name,
                    name_with_owner=str(full_name),
                    url=item.get("html_url") or item.get("url"),
                    private=bool(item.get("private", False)),
                    default_branch=item.get("default_branch") or item.get("defaultBranchRef", {}).get("name") or "main",
                )
            )

        # Fallback: if GitHub search output shape changes, extract repo-like strings from raw text.
        if not repos:
            pattern = re.compile(rf"{re.escape(owner)}/[A-Za-z0-9_.-]+")
            for full_name in sorted(set(pattern.findall(raw))):
                repos.append(
                    GitHubRepoInfo(
                        name=full_name.split("/")[-1],
                        name_with_owner=full_name,
                        url=f"https://github.com/{full_name}",
                        private=False,
                        default_branch="main",
                    )
                )
        logger.info("AGENT | list_repositories | success | owner=%s | repo_count=%s | elapsed_ms=%s", owner, len(repos), round((time.perf_counter() - started) * 1000, 2))
        return repos

    def list_open_pull_requests(self, owner: str, repo: str) -> tuple[list[GitHubPullRequestInfo], str]:
        started = time.perf_counter()
        validate_user_input(owner)
        validate_user_input(repo)
        logger.info("AGENT | list_open_pull_requests | start | owner=%s | repo=%s", owner, repo)
        tools = self._tools()
        args_candidates = [
            {"owner": owner, "repo": repo, "state": "open"},
            {"owner": owner, "repo": repo},
        ]
        last_raw = ""
        for args in args_candidates:
            try:
                raw = self.client.call_tool(tools["list_pull_requests"].name, args)
                last_raw = raw
                prs = self._parse_prs(raw)
                if prs:
                    logger.info("AGENT | list_open_pull_requests | success | owner=%s | repo=%s | pr_count=%s | elapsed_ms=%s", owner, repo, len(prs), round((time.perf_counter() - started) * 1000, 2))
                    return prs, raw[:1500]
            except Exception as exc:
                logger.warning("AGENT | list_open_pull_requests | candidate_failed | owner=%s | repo=%s | args=%s | error=%s", owner, repo, args, exc)
                continue
        logger.info("AGENT | list_open_pull_requests | no_prs | owner=%s | repo=%s | elapsed_ms=%s", owner, repo, round((time.perf_counter() - started) * 1000, 2))
        return [], last_raw[:1500]

    def _parse_prs(self, raw: str) -> list[GitHubPullRequestInfo]:
        data = parse_json_or_none(raw)
        items: list[Any] = []
        if isinstance(data, dict):
            items = data.get("items") or data.get("pull_requests") or data.get("pullRequests") or data.get("nodes") or []
        elif isinstance(data, list):
            items = data
        prs: list[GitHubPullRequestInfo] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            number = item.get("number") or item.get("id")
            title = item.get("title") or f"PR #{number}"
            if number is None:
                continue
            user = item.get("user") or item.get("author") or {}
            author = user.get("login") if isinstance(user, dict) else str(user)
            prs.append(
                GitHubPullRequestInfo(
                    number=int(number),
                    title=str(title),
                    state=str(item.get("state") or "open"),
                    url=item.get("html_url") or item.get("url"),
                    author=author,
                )
            )
        if not prs:
            # Text fallback for uncommon MCP response shapes.
            for match in re.finditer(r"#(?P<number>\d+).*?(?P<title>[^\n]{3,120})", raw):
                prs.append(
                    GitHubPullRequestInfo(
                        number=int(match.group("number")),
                        title=match.group("title").strip(),
                        state="open",
                    )
                )
        return prs

    def _build_search_queries(self, owner: str, repo: str, question: str) -> list[str]:
        repo_scope = f"repo:{owner}/{repo}"
        q = question.lower()
        queries: list[str] = []

        explicit_terms = []
        for word in re.split(r"[\s/\\.,:;()\[\]{}'\"]+", question):
            cleaned = word.strip()
            if len(cleaned) >= 4 and (any(ch.isupper() for ch in cleaned) or cleaned.endswith("Service")):
                explicit_terms.append(cleaned)
        for term in explicit_terms:
            queries.append(f"{repo_scope} {term}")

        if any(term in q for term in ["auth", "authentication", "login", "token", "jwt", "security", "password"]):
            queries.extend([
                f"{repo_scope} AuthService",
                f"{repo_scope} AuthRest",
                f"{repo_scope} TokenValidator",
                f"{repo_scope} auth",
                f"{repo_scope} authentication",
                f"{repo_scope} login",
                f"{repo_scope} token",
                f"{repo_scope} jwt",
                f"{repo_scope} security",
            ])
        if any(term in q for term in ["order", "orders", "history"]):
            queries.extend([f"{repo_scope} OrderHistoryService", f"{repo_scope} OrderRepository", f"{repo_scope} order"])
        if any(term in q for term in ["payment", "amount", "gateway"]):
            queries.extend([f"{repo_scope} PaymentService", f"{repo_scope} PaymentGateway", f"{repo_scope} payment"])
        if any(term in q for term in ["user", "profile", "unauthorized"]):
            queries.extend([f"{repo_scope} UserService", f"{repo_scope} UserController", f"{repo_scope} user"])

        queries.append(f"{repo_scope} {question}")
        seen = set()
        unique = []
        for query in queries:
            if query not in seen:
                unique.append(query)
                seen.add(query)
        return unique[:12]

    def _direct_paths_for_question(self, question: str) -> list[str]:
        q = question.lower()
        paths = extract_paths_from_text(question, max_paths=12)
        if any(term in q for term in ["auth", "authentication", "login", "token", "jwt", "security", "password"]):
            paths.extend(JAVA_SAMPLE_DIRECT_PATHS["auth"])
        if any(term in q for term in ["order", "orders", "history"]):
            paths.extend(JAVA_SAMPLE_DIRECT_PATHS["order"])
        if any(term in q for term in ["payment", "amount", "gateway"]):
            paths.extend(JAVA_SAMPLE_DIRECT_PATHS["payment"])
        if any(term in q for term in ["user", "profile", "unauthorized"]):
            paths.extend(JAVA_SAMPLE_DIRECT_PATHS["user"])
        deduped = []
        for path in paths:
            if path not in deduped:
                deduped.append(path)
        return deduped[:15]

    def _read_file(self, owner: str, repo: str, path: str, branch: str | None, file_tool_name: str) -> str | None:
        candidates = []
        base = {"owner": owner, "repo": repo, "path": path}
        if branch:
            candidates.append({**base, "branch": branch})
            candidates.append({**base, "ref": branch})
        candidates.append(base)
        for args in candidates:
            try:
                content = self.client.call_tool(file_tool_name, args)
                if content and "not found" not in content.lower():
                    return content
            except Exception:
                continue
        return None

    def answer_repo_question(self, owner: str, repo: str, question: str, branch: str | None = None) -> dict[str, Any]:
        started = time.perf_counter()
        logger.info("AGENT | rag_qa | start | owner=%s | repo=%s | branch=%s | question_chars=%s", owner, repo, branch, len(question))
        validate_user_input(owner)
        validate_user_input(repo)
        validate_user_input(question)
        tools = self._tools()
        search_tool = tools["search_code"]
        file_tool = tools["get_file_contents"]

        mcp_tools_used: list[str] = []
        search_contexts: list[str] = []
        source_paths: list[str] = []

        for query in self._build_search_queries(owner, repo, question):
            logger.info("AGENT | rag_qa | search | owner=%s | repo=%s | query=%s", owner, repo, query)
            raw = self.client.call_tool(search_tool.name, {"query": query})
            mcp_tools_used.append(search_tool.name)
            if raw and '"total_count":0' not in raw.replace(" ", ""):
                search_contexts.append(f"SEARCH QUERY: {query}\n{raw[:5000]}")
                for path in extract_paths_from_text(raw, max_paths=8):
                    if path not in source_paths:
                        source_paths.append(path)
            if len(search_contexts) >= 3 or len(source_paths) >= 6:
                break

        for path in self._direct_paths_for_question(question):
            if path not in source_paths:
                source_paths.append(path)

        file_contexts: list[str] = []
        for path in source_paths[:10]:
            logger.info("AGENT | rag_qa | read_file | owner=%s | repo=%s | path=%s | branch=%s", owner, repo, path, branch)
            content = self._read_file(owner, repo, path, branch, file_tool.name)
            mcp_tools_used.append(file_tool.name)
            if content:
                file_contexts.append(f"SOURCE FILE: {path}\n{content[:7000]}")

        context = "\n\n--- MCP SEARCH RESULTS ---\n\n" + "\n\n".join(search_contexts)
        context += "\n\n--- MCP FILE CONTENTS ---\n\n" + "\n\n---\n\n".join(file_contexts)
        if not search_contexts and not file_contexts:
            context += "\nNo relevant MCP search results or file contents were retrieved."

        prompt = (
            f"GitHub repository: {owner}/{repo}\n"
            f"Branch/ref: {branch or 'default'}\n"
            f"Question: {question}\n\n"
            f"MCP retrieved context:\n{context}"
        )
        answer = self.llm.chat(CODE_QA_SYSTEM, prompt, max_tokens=1600)
        logger.info("AGENT | rag_qa | success | owner=%s | repo=%s | sources=%s | file_contexts=%s | tools=%s | elapsed_ms=%s", owner, repo, len(source_paths), len(file_contexts), sorted(set(mcp_tools_used), key=mcp_tools_used.index), round((time.perf_counter() - started) * 1000, 2))
        return {
            "answer": answer,
            "owner": owner,
            "repo": repo,
            "mcp_tools_used": sorted(set(mcp_tools_used), key=mcp_tools_used.index),
            "sources": source_paths,
            "retrieval_mode": "pure_github_mcp_runtime_retrieval",
        }

    def review_pull_request(self, owner: str, repo: str, pr_number: int) -> ReviewResponse:
        started = time.perf_counter()
        logger.info("AGENT | pr_review | start | owner=%s | repo=%s | pr_number=%s", owner, repo, pr_number)
        validate_user_input(owner)
        validate_user_input(repo)
        if pr_number <= 0:
            raise ValueError("pr_number must be positive")

        tools = self._tools()
        pr_tool = tools["pull_request_read"]
        file_tool = tools["get_file_contents"]

        def is_validation_or_schema_error(text: str) -> bool:
            lower = text.lower()
            return any(word in lower for word in ["missing required", "invalid arguments", "validation", "schema"]) and any(
                word in lower for word in ["pullnumber", "pull number", "pull_number", "method"]
            )

        # GitHub MCP pull_request_read uses camelCase `pullNumber`.
        # Review quality is much better when we collect multiple PR contexts, not only PR metadata.
        methods_to_try = ["get", "files", "get_files", "commits", "comments", "reviews"]
        context_blocks: list[str] = []
        last_error: Exception | None = None

        for method in methods_to_try:
            candidate_args = [
                {"owner": owner, "repo": repo, "pullNumber": pr_number, "method": method},
                {"owner": owner, "repo": repo, "pullNumber": pr_number},
            ] if method == "get" else [
                {"owner": owner, "repo": repo, "pullNumber": pr_number, "method": method},
            ]

            for args in candidate_args:
                try:
                    logger.info(
                        "AGENT | pr_review | read_pr_candidate | owner=%s | repo=%s | pr_number=%s | method=%s | args=%s",
                        owner,
                        repo,
                        pr_number,
                        method,
                        args,
                    )
                    candidate_text = self.client.call_tool(pr_tool.name, args)
                    if not candidate_text.strip():
                        continue
                    if is_validation_or_schema_error(candidate_text):
                        logger.warning(
                            "AGENT | pr_review | mcp_validation_text | owner=%s | repo=%s | pr_number=%s | method=%s | response_preview=%s",
                            owner,
                            repo,
                            pr_number,
                            method,
                            candidate_text[:500].replace("\n", "\\n"),
                        )
                        continue
                    context_blocks.append(f"MCP PULL REQUEST CONTEXT METHOD={method}\n{candidate_text[:9000]}")
                    break
                except Exception as exc:
                    logger.warning(
                        "AGENT | pr_review | read_pr_candidate_failed | owner=%s | repo=%s | pr_number=%s | method=%s | args=%s | error=%s",
                        owner,
                        repo,
                        pr_number,
                        method,
                        args,
                        exc,
                    )
                    last_error = exc

        if not context_blocks:
            raise GitHubMCPError(f"Could not fetch pull request through MCP. Last error: {last_error}")

        pr_context = "\n\n---\n\n".join(context_blocks)

        # If the MCP files response contains paths, read current contents for additional grounding.
        changed_paths = extract_paths_from_text(pr_context, max_paths=8)
        file_contexts: list[str] = []
        for path in changed_paths[:5]:
            content = self._read_file(owner, repo, path, None, file_tool.name)
            if content:
                file_contexts.append(f"CURRENT FILE CONTENT FROM MCP: {path}\n{content[:7000]}")

        combined_context = pr_context
        if file_contexts:
            combined_context += "\n\n--- CURRENT FILE CONTENTS FOR CHANGED PATHS ---\n\n" + "\n\n---\n\n".join(file_contexts)

        security = scan_text(combined_context).data
        findings: list[Finding] = []
        for item in security.get("findings", []):
            findings.append(
                Finding(
                    severity="High",
                    category="Security",
                    message=f"Potential {item['rule']} detected: {item['match']}",
                    recommendation="Remove risky code and use secure configuration or safer APIs.",
                )
            )

        lower_context = combined_context.lower()
        if "test" not in lower_context and "spec" not in lower_context:
            findings.append(
                Finding(
                    severity="Medium",
                    category="Test Gap",
                    message="No obvious test changes were found in the MCP pull request context.",
                    recommendation="Add or update unit/regression tests for the changed behavior.",
                )
            )

        grounding_instruction = """
IMPORTANT GROUNDING RULES:
- Review only what is visible in the MCP PR context and MCP file contents below.
- Do not invent filenames, technologies, packages, SQL queries, vulnerabilities, or changed files.
- If a diff/patch is not present, explicitly say the review is limited to PR metadata and current file contents.
- Every concrete issue must mention the exact file/path or state that the path was not provided by MCP.
- Do not mention JavaScript, npm, Express, models/user.js, or SQL injection unless those strings appear in the context.
""".strip()

        llm_summary = self.llm.chat(
            CODE_REVIEW_SYSTEM,
            f"{grounding_instruction}\n\nRepository: {owner}/{repo}\nPR number: {pr_number}\nGitHub MCP tool used: {pr_tool.name}\nChanged paths discovered: {changed_paths}\n\nPull request context:\n{combined_context[:20000]}",
            max_tokens=1400,
        )
        risk = "High" if any(f.severity == "High" for f in findings) else "Medium" if findings else "Low"
        logger.info(
            "AGENT | pr_review | success | owner=%s | repo=%s | pr_number=%s | risk=%s | findings=%s | changed_paths=%s | context_blocks=%s | file_contexts=%s | elapsed_ms=%s",
            owner,
            repo,
            pr_number,
            risk,
            len(findings),
            changed_paths,
            len(context_blocks),
            len(file_contexts),
            round((time.perf_counter() - started) * 1000, 2),
        )
        return ReviewResponse(
            risk_level=risk,
            summary=llm_summary,
            findings=findings,
            suggested_tests=[
                "Add or update unit tests for changed logic.",
                "Add negative tests for invalid/null input.",
                "Run regression tests for impacted APIs/modules.",
                "If this PR changes public APIs, add integration/API contract tests.",
            ],
            guardrail_status=f"passed_pure_github_mcp_tool={pr_tool.name};changed_paths={len(changed_paths)};context_blocks={len(context_blocks)}",
        )
