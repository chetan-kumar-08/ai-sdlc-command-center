from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Finding(BaseModel):
    severity: str
    category: str
    message: str
    recommendation: str


class ReviewResponse(BaseModel):
    risk_level: str
    summary: str
    findings: list[Finding]
    suggested_tests: list[str]
    guardrail_status: str = "passed"


class TestGenerationRequest(BaseModel):
    jira_id: str | None = None
    story_text: str | None = None


class TestGenerationResponse(BaseModel):
    story: str
    unit_tests: list[str]
    integration_tests: list[str]
    negative_tests: list[str]
    regression_tests: list[str]
    sample_test_code: str


class SprintRiskResponse(BaseModel):
    risk_score: int
    risk_level: str
    reasons: list[str]
    recommendations: list[str]
    metrics: dict[str, Any]


class ReleaseReadinessResponse(BaseModel):
    release_status: str
    risk_score: int
    blockers: list[str]
    quality_gates: dict[str, Any]
    recommendation: str


class GitHubRepoInfo(BaseModel):
    name: str
    name_with_owner: str
    url: str | None = None
    private: bool = False
    default_branch: str = "main"


class GitHubRepoListResponse(BaseModel):
    owner: str
    repos: list[GitHubRepoInfo]


class GitHubPullRequestInfo(BaseModel):
    number: int
    title: str
    state: str = "open"
    url: str | None = None
    author: str | None = None


class GitHubPullRequestListResponse(BaseModel):
    owner: str
    repo: str
    pull_requests: list[GitHubPullRequestInfo]
    raw_response_preview: str | None = None


class MCPRepoQuestionRequest(BaseModel):
    owner: str = Field(default="chetan-kumar-08", min_length=1)
    repo: str = Field(..., min_length=1)
    question: str = Field(..., min_length=3, max_length=12000)
    branch: str | None = None


class MCPRepoQuestionResponse(BaseModel):
    answer: str
    owner: str
    repo: str
    mcp_tools_used: list[str]
    sources: list[str]
    retrieval_mode: str


class MCPPullRequestReviewRequest(BaseModel):
    owner: str = Field(default="chetan-kumar-08", min_length=1)
    repo: str = Field(..., min_length=1)
    pr_number: int = Field(..., ge=1)


class MCPToolsResponse(BaseModel):
    tools: list[dict[str, Any]]
