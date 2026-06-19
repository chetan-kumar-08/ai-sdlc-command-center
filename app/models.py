from typing import Any, Optional
from pydantic import BaseModel, Field


class SourceRef(BaseModel):
    file_path: str
    start_line: int | None = None
    end_line: int | None = None
    score: float | None = None


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=12000)


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceRef] = []
    guardrail_status: str = "passed"


class ReviewRequest(BaseModel):
    diff_text: str = Field(..., min_length=3, max_length=20000)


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
    jira_id: Optional[str] = None
    story_text: Optional[str] = None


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


class IngestRequest(BaseModel):
    source_path: str = "sample_project"
    reset: bool = False


class IngestResponse(BaseModel):
    indexed_chunks: int
    collection_name: str
    source_path: str
