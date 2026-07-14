from __future__ import annotations

import logging
import time

from fastapi import FastAPI, HTTPException

from app.agents.sdlc_agent import SDLCAgent
from app.config import get_settings
from app.logging_config import configure_logging
from app.mcp.github_mcp_agent import GitHubMCPAgent
from app.models import (
    GitHubPullRequestListResponse,
    GitHubRepoInfo,
    GitHubRepoListResponse,
    MCPPullRequestReviewRequest,
    MCPRepoQuestionRequest,
    MCPRepoQuestionResponse,
    MCPToolsResponse,
    ReleaseReadinessResponse,
    ReviewResponse,
    SprintRiskResponse,
    TestGenerationRequest,
    TestGenerationResponse,
)

configure_logging()
logger = logging.getLogger("api")
settings = get_settings()
app = FastAPI(title=settings.app_name, version="2.1.0")


def _elapsed_ms(started: float) -> float:
    return round((time.perf_counter() - started) * 1000, 2)


@app.on_event("startup")
def on_startup() -> None:
    logger.info("APPLICATION STARTUP | app=%s | default_owner=%s", settings.app_name, settings.default_github_owner)


@app.get("/health")
def health() -> dict[str, str]:
    logger.info("API CALL | GET /health")
    return {"status": "ok", "app": settings.app_name, "default_owner": settings.default_github_owner}


@app.get("/mcp/github/tools", response_model=MCPToolsResponse)
def mcp_github_tools() -> MCPToolsResponse:
    started = time.perf_counter()
    logger.info("API CALL | GET /mcp/github/tools")
    try:
        response = MCPToolsResponse(tools=GitHubMCPAgent().list_tools())
        logger.info("API SUCCESS | GET /mcp/github/tools | elapsed_ms=%s | tool_count=%s", _elapsed_ms(started), len(response.tools))
        return response
    except Exception as exc:
        logger.exception("API ERROR | GET /mcp/github/tools | elapsed_ms=%s | error=%s", _elapsed_ms(started), str(exc))
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/mcp/github/repos", response_model=GitHubRepoListResponse)
def mcp_github_repos(owner: str | None = None) -> GitHubRepoListResponse:
    started = time.perf_counter()
    resolved_owner = owner or settings.default_github_owner
    logger.info("API CALL | GET /mcp/github/repos | owner=%s", resolved_owner)
    try:
        repos = GitHubMCPAgent().list_repositories(resolved_owner)
        response = GitHubRepoListResponse(owner=resolved_owner, repos=[GitHubRepoInfo(**repo.model_dump()) for repo in repos])
        logger.info("API SUCCESS | GET /mcp/github/repos | owner=%s | repo_count=%s | elapsed_ms=%s", resolved_owner, len(response.repos), _elapsed_ms(started))
        return response
    except Exception as exc:
        logger.exception("API ERROR | GET /mcp/github/repos | owner=%s | elapsed_ms=%s | error=%s", resolved_owner, _elapsed_ms(started), str(exc))
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/mcp/github/pull-requests", response_model=GitHubPullRequestListResponse)
def mcp_github_pull_requests(owner: str, repo: str) -> GitHubPullRequestListResponse:
    started = time.perf_counter()
    logger.info("API CALL | GET /mcp/github/pull-requests | owner=%s | repo=%s", owner, repo)
    try:
        prs, raw_preview = GitHubMCPAgent().list_open_pull_requests(owner, repo)
        response = GitHubPullRequestListResponse(owner=owner, repo=repo, pull_requests=prs, raw_response_preview=raw_preview)
        logger.info("API SUCCESS | GET /mcp/github/pull-requests | owner=%s | repo=%s | pr_count=%s | elapsed_ms=%s", owner, repo, len(prs), _elapsed_ms(started))
        return response
    except Exception as exc:
        logger.exception("API ERROR | GET /mcp/github/pull-requests | owner=%s | repo=%s | elapsed_ms=%s | error=%s", owner, repo, _elapsed_ms(started), str(exc))
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/mcp/github/rag-qa", response_model=MCPRepoQuestionResponse)
def mcp_github_rag_qa(request: MCPRepoQuestionRequest) -> MCPRepoQuestionResponse:
    started = time.perf_counter()
    logger.info("API CALL | POST /mcp/github/rag-qa | owner=%s | repo=%s | question_chars=%s", request.owner, request.repo, len(request.question))
    try:
        result = GitHubMCPAgent().answer_repo_question(owner=request.owner, repo=request.repo, question=request.question, branch=request.branch)
        response = MCPRepoQuestionResponse(**result)
        logger.info("API SUCCESS | POST /mcp/github/rag-qa | owner=%s | repo=%s | sources=%s | tools=%s | elapsed_ms=%s", request.owner, request.repo, len(response.sources), response.mcp_tools_used, _elapsed_ms(started))
        return response
    except Exception as exc:
        logger.exception("API ERROR | POST /mcp/github/rag-qa | owner=%s | repo=%s | elapsed_ms=%s | error=%s", request.owner, request.repo, _elapsed_ms(started), str(exc))
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/mcp/github/pr-review", response_model=ReviewResponse)
def mcp_github_pr_review(request: MCPPullRequestReviewRequest) -> ReviewResponse:
    started = time.perf_counter()
    logger.info("API CALL | POST /mcp/github/pr-review | owner=%s | repo=%s | pr_number=%s", request.owner, request.repo, request.pr_number)
    try:
        response = GitHubMCPAgent().review_pull_request(owner=request.owner, repo=request.repo, pr_number=request.pr_number)
        logger.info("API SUCCESS | POST /mcp/github/pr-review | owner=%s | repo=%s | pr_number=%s | risk=%s | findings=%s | elapsed_ms=%s", request.owner, request.repo, request.pr_number, response.risk_level, len(response.findings), _elapsed_ms(started))
        return response
    except Exception as exc:
        logger.exception("API ERROR | POST /mcp/github/pr-review | owner=%s | repo=%s | pr_number=%s | elapsed_ms=%s | error=%s", request.owner, request.repo, request.pr_number, _elapsed_ms(started), str(exc))
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/tests", response_model=TestGenerationResponse)
def tests(request: TestGenerationRequest) -> TestGenerationResponse:
    started = time.perf_counter()
    logger.info("API CALL | POST /tests | jira_id=%s | story_chars=%s", request.jira_id, len(request.story_text or ""))
    try:
        response = SDLCAgent().generate_tests(request.jira_id, request.story_text)
        logger.info("API SUCCESS | POST /tests | jira_id=%s | elapsed_ms=%s", request.jira_id, _elapsed_ms(started))
        return response
    except Exception as exc:
        logger.exception("API ERROR | POST /tests | elapsed_ms=%s | error=%s", _elapsed_ms(started), str(exc))
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/risk", response_model=SprintRiskResponse)
def risk() -> SprintRiskResponse:
    started = time.perf_counter()
    logger.info("API CALL | GET /risk")
    response = SDLCAgent().analyze_sprint_risk()
    logger.info("API SUCCESS | GET /risk | risk_score=%s | risk_level=%s | elapsed_ms=%s", response.risk_score, response.risk_level, _elapsed_ms(started))
    return response


@app.get("/release", response_model=ReleaseReadinessResponse)
def release() -> ReleaseReadinessResponse:
    started = time.perf_counter()
    logger.info("API CALL | GET /release")
    response = SDLCAgent().release_readiness()
    logger.info("API SUCCESS | GET /release | status=%s | risk_score=%s | elapsed_ms=%s", response.release_status, response.risk_score, _elapsed_ms(started))
    return response
