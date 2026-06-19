from __future__ import annotations

import json
import logging
import time

from app.agents.prompts import TEST_GEN_SYSTEM, RISK_SYSTEM
from app.agents.risk_engine import calculate_sprint_risk
from app.guardrails.safety import validate_user_input
from app.llm.ollama_client import LocalLLM
from app.models import ReleaseReadinessResponse, SprintRiskResponse, TestGenerationResponse
from app.tools.registry import build_tool_registry

logger = logging.getLogger("sdlc_agent")


class SDLCAgent:
    """Local non-GitHub workflows kept for the capstone dashboard.

    GitHub repository Q&A and PR Review are handled by GitHubMCPAgent.
    This class only handles Test Generator, Sprint Risk, and Release Dashboard.
    """

    def __init__(self) -> None:
        self.llm = LocalLLM()
        self.tools = build_tool_registry()

    def generate_tests(self, jira_id: str | None = None, story_text: str | None = None) -> TestGenerationResponse:
        started = time.perf_counter()
        logger.info("SDLC | generate_tests | start | jira_id=%s | story_chars=%s", jira_id, len(story_text or ""))
        if jira_id:
            validate_user_input(jira_id)
            issue_result = self.tools.call("jira.get_issue", jira_id=jira_id)
            issue = issue_result.data
            story = json.dumps(issue, indent=2) if issue else f"Issue {jira_id} not found"
        else:
            story = story_text or "No story provided"
        validate_user_input(story)

        llm_output = self.llm.chat(
            TEST_GEN_SYSTEM,
            f"Story or issue context:\n{story}\n\nGenerate production-style test coverage. No local codebase ingest is used in this cleaned version.",
            max_tokens=1200,
        )

        sample_test_code = """
import pytest


def test_happy_path_returns_success():
    payload = {"userId": "U100", "amount": 100}
    result = call_api_under_test(payload)
    assert result.status_code == 200


def test_invalid_input_returns_400():
    payload = {"userId": "", "amount": -1}
    result = call_api_under_test(payload)
    assert result.status_code == 400
""".strip()

        logger.info("SDLC | generate_tests | success | jira_id=%s | elapsed_ms=%s", jira_id, round((time.perf_counter() - started) * 1000, 2))
        return TestGenerationResponse(
            story=story,
            unit_tests=[
                "Validate happy path business logic.",
                "Validate null and empty input handling.",
                "Validate exception handling branch.",
            ],
            integration_tests=[
                "Verify API returns expected status and response body.",
                "Verify downstream dependency failure is handled gracefully.",
            ],
            negative_tests=[
                "Invalid payload should return 400.",
                "Unauthorized request should return 401/403.",
                "Duplicate request should not create duplicate state.",
            ],
            regression_tests=[
                "Existing authentication flow still works.",
                "Existing payment/user API contract remains backward compatible.",
            ],
            sample_test_code=sample_test_code + "\n\n# LLM notes:\n# " + llm_output.replace("\n", "\n# ")[:1800],
        )

    def analyze_sprint_risk(self) -> SprintRiskResponse:
        started = time.perf_counter()
        logger.info("SDLC | analyze_sprint_risk | start")
        issues = self.tools.call("jira.list_sprint_issues").data
        ci = self.tools.call("cicd.read_logs").data
        risk = calculate_sprint_risk(issues, ci_failure_count=ci["failure_count"])
        llm_summary = self.llm.chat(
            RISK_SYSTEM,
            f"Sprint issues:\n{json.dumps(issues, indent=2)}\n\nCI summary:\n{json.dumps(ci, indent=2)}",
            max_tokens=700,
        )
        if not llm_summary.startswith("[LLM fallback mode]"):
            risk["recommendations"].insert(0, llm_summary[:500])
        response = SprintRiskResponse(**risk)
        logger.info("SDLC | analyze_sprint_risk | success | risk_score=%s | risk_level=%s | elapsed_ms=%s", response.risk_score, response.risk_level, round((time.perf_counter() - started) * 1000, 2))
        return response

    def release_readiness(self) -> ReleaseReadinessResponse:
        started = time.perf_counter()
        logger.info("SDLC | release_readiness | start")
        risk = self.analyze_sprint_risk()
        blockers: list[str] = []
        if risk.metrics.get("blocked_issues", 0):
            blockers.append("Blocked Jira stories exist")
        if risk.metrics.get("ci_failure_count", 0):
            blockers.append("CI/CD failure signals exist")
        if risk.metrics.get("issues_without_tests", 0):
            blockers.append("Some stories do not have linked tests")
        status = "Ready" if risk.risk_score < 40 and not blockers else "Not Ready"
        quality_gates = {
            "blocked_issues": risk.metrics.get("blocked_issues", 0),
            "ci_failures": risk.metrics.get("ci_failure_count", 0),
            "test_gaps": risk.metrics.get("issues_without_tests", 0),
            "risk_level": risk.risk_level,
        }
        recommendation = (
            "Release can proceed with monitoring."
            if status == "Ready"
            else "Do not release until blockers, CI failures, and test gaps are resolved."
        )
        logger.info("SDLC | release_readiness | success | status=%s | risk_score=%s | blockers=%s | elapsed_ms=%s", status, risk.risk_score, len(blockers), round((time.perf_counter() - started) * 1000, 2))
        return ReleaseReadinessResponse(
            release_status=status,
            risk_score=risk.risk_score,
            blockers=blockers,
            quality_gates=quality_gates,
            recommendation=recommendation,
        )
