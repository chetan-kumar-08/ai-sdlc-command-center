from __future__ import annotations

import json
from typing import Any

from app.agents.prompts import CODE_QA_SYSTEM, CODE_REVIEW_SYSTEM, TEST_GEN_SYSTEM, RISK_SYSTEM
from app.agents.risk_engine import calculate_sprint_risk
from app.guardrails.safety import ensure_grounded_answer, validate_user_input
from app.llm.ollama_client import LocalLLM
from app.models import (
    AskResponse,
    Finding,
    ReleaseReadinessResponse,
    ReviewResponse,
    SprintRiskResponse,
    TestGenerationResponse,
)
from app.rag.retriever import CodeRetriever
from app.tools.registry import build_tool_registry


class SDLCAgent:
    """Agentic orchestrator for SDLC workflows.

    This is intentionally written as simple Python so it is easy to explain in
    your capstone. It uses deterministic tool calls plus LLM reasoning.
    """

    def __init__(self) -> None:
        self.llm = LocalLLM()
        self.retriever = CodeRetriever()
        self.tools = build_tool_registry()

    def answer_code_question(self, question: str) -> AskResponse:
        validate_user_input(question)
        context, sources = self.retriever.search(question)
        if not context.strip():
            return AskResponse(
                answer="I could not find relevant indexed code. Please run the ingest step first.",
                sources=[],
                guardrail_status="blocked_no_context",
            )

        user_prompt = f"Question:\n{question}\n\nRetrieved context:\n{context}"
        answer = self.llm.chat(CODE_QA_SYSTEM, user_prompt)
        answer = ensure_grounded_answer(answer, requires_sources=True)
        return AskResponse(answer=answer, sources=sources, guardrail_status="passed")

    def review_diff(self, diff_text: str) -> ReviewResponse:
        validate_user_input(diff_text)
        security = self.tools.call("security.scan_text", text=diff_text).data

        static_findings: list[Finding] = []
        for item in security.get("findings", []):
            static_findings.append(
                Finding(
                    severity="High",
                    category="Security",
                    message=f"Potential {item['rule']} detected: {item['match']}",
                    recommendation="Remove hardcoded secret/risky construct and use secure configuration or safer API.",
                )
            )

        if "TODO" in diff_text or "todo" in diff_text:
            static_findings.append(
                Finding(
                    severity="Medium",
                    category="Maintainability",
                    message="TODO found in changed code.",
                    recommendation="Resolve TODO or create a tracked follow-up ticket before merge.",
                )
            )

        if "test" not in diff_text.lower():
            static_findings.append(
                Finding(
                    severity="Medium",
                    category="Test Gap",
                    message="No obvious test file changes were found in the diff.",
                    recommendation="Add or update unit and regression tests for the changed behavior.",
                )
            )

        llm_review = self.llm.chat(
            CODE_REVIEW_SYSTEM,
            f"Review this diff:\n```diff\n{diff_text}\n```",
            max_tokens=900,
        )

        high_count = sum(1 for f in static_findings if f.severity.lower() == "high")
        risk_level = "High" if high_count else "Medium" if static_findings else "Low"
        suggested_tests = [
            "Add unit tests for changed business logic.",
            "Add negative tests for invalid/null input.",
            "Add regression test for the affected API flow.",
        ]
        return ReviewResponse(
            risk_level=risk_level,
            summary=llm_review,
            findings=static_findings,
            suggested_tests=suggested_tests,
            guardrail_status="passed",
        )

    def generate_tests(self, jira_id: str | None = None, story_text: str | None = None) -> TestGenerationResponse:
        if jira_id:
            validate_user_input(jira_id)
            issue_result = self.tools.call("jira.get_issue", jira_id=jira_id)
            issue = issue_result.data
            story = json.dumps(issue, indent=2) if issue else f"Issue {jira_id} not found"
        else:
            story = story_text or "No story provided"
        validate_user_input(story)

        context, _ = self.retriever.search(story, top_k=4)
        llm_output = self.llm.chat(
            TEST_GEN_SYSTEM,
            f"Story:\n{story}\n\nTechnical context:\n{context}",
            max_tokens=1200,
        )

        sample_test_code = """
import pytest


def test_happy_path_returns_success():
    # Arrange
    payload = {"userId": "U100", "amount": 100}

    # Act
    result = call_api_under_test(payload)

    # Assert
    assert result.status_code == 200


def test_invalid_input_returns_400():
    payload = {"userId": "", "amount": -1}
    result = call_api_under_test(payload)
    assert result.status_code == 400
""".strip()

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
            sample_test_code=sample_test_code + "\n\n# LLM notes:\n# " + llm_output.replace("\n", "\n# ")[:1500],
        )

    def analyze_sprint_risk(self) -> SprintRiskResponse:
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

        return SprintRiskResponse(**risk)

    def release_readiness(self) -> ReleaseReadinessResponse:
        risk = self.analyze_sprint_risk()
        blockers = []
        if risk.metrics.get("blocked_issues", 0):
            blockers.append("Blocked Jira stories exist")
        if risk.metrics.get("ci_failure_count", 0):
            blockers.append("CI/CD failure signals exist")
        if risk.metrics.get("issues_without_tests", 0):
            blockers.append("Some stories do not have linked tests")

        status = "Ready" if risk.risk_score < 40 and not blockers else "Not Ready"
        quality_gates: dict[str, Any] = {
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
        return ReleaseReadinessResponse(
            release_status=status,
            risk_score=risk.risk_score,
            blockers=blockers,
            quality_gates=quality_gates,
            recommendation=recommendation,
        )
