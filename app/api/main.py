from __future__ import annotations

from fastapi import FastAPI, HTTPException

from app.config import get_settings
from app.logging_config import configure_logging
from app.models import (
    AskRequest,
    AskResponse,
    IngestRequest,
    IngestResponse,
    ReleaseReadinessResponse,
    ReviewRequest,
    ReviewResponse,
    SprintRiskResponse,
    TestGenerationRequest,
    TestGenerationResponse,
)
from app.rag.ingest import ingest_codebase
from app.agents.sdlc_agent import SDLCAgent

configure_logging()
settings = get_settings()
app = FastAPI(title=settings.app_name, version="1.0.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "app": settings.app_name}


@app.post("/ingest", response_model=IngestResponse)
def ingest(request: IngestRequest) -> IngestResponse:
    try:
        count = ingest_codebase(request.source_path, request.reset)
        return IngestResponse(
            indexed_chunks=count,
            collection_name=settings.collection_name,
            source_path=request.source_path,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    try:
        return SDLCAgent().answer_code_question(request.question)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/review", response_model=ReviewResponse)
def review(request: ReviewRequest) -> ReviewResponse:
    try:
        return SDLCAgent().review_diff(request.diff_text)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/tests", response_model=TestGenerationResponse)
def tests(request: TestGenerationRequest) -> TestGenerationResponse:
    try:
        return SDLCAgent().generate_tests(request.jira_id, request.story_text)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/risk", response_model=SprintRiskResponse)
def risk() -> SprintRiskResponse:
    return SDLCAgent().analyze_sprint_risk()


@app.get("/release", response_model=ReleaseReadinessResponse)
def release() -> ReleaseReadinessResponse:
    return SDLCAgent().release_readiness()
