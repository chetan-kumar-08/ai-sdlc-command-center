from __future__ import annotations

from typing import Any


def score_issue(issue: dict[str, Any]) -> tuple[int, list[str]]:
    score = 0
    reasons: list[str] = []

    if issue.get("blocked"):
        score += 25
        reasons.append(f"{issue['id']} is blocked")
    if issue.get("priority", "").lower() == "high":
        score += 15
        reasons.append(f"{issue['id']} is high priority")
    if int(issue.get("story_points", 0)) >= 8:
        score += 12
        reasons.append(f"{issue['id']} has high story points")
    if int(issue.get("days_open", 0)) > 10:
        score += 10
        reasons.append(f"{issue['id']} has been open for more than 10 days")
    defects = int(issue.get("defects", 0))
    if defects > 0:
        score += defects * 8
        reasons.append(f"{issue['id']} has {defects} linked defects")
    if not issue.get("has_tests", False):
        score += 10
        reasons.append(f"{issue['id']} has no linked tests")

    return score, reasons


def calculate_sprint_risk(issues: list[dict[str, Any]], ci_failure_count: int) -> dict[str, Any]:
    total = 0
    reasons: list[str] = []
    for issue in issues:
        issue_score, issue_reasons = score_issue(issue)
        total += issue_score
        reasons.extend(issue_reasons)

    total += min(ci_failure_count * 8, 30)
    if ci_failure_count:
        reasons.append(f"CI/CD has {ci_failure_count} failure signals")

    normalized = min(100, int(total / max(len(issues), 1)))
    if normalized >= 70:
        level = "High"
    elif normalized >= 40:
        level = "Medium"
    else:
        level = "Low"

    recommendations = []
    if any(issue.get("blocked") for issue in issues):
        recommendations.append("Resolve blocked stories before release readiness review.")
    if any(not issue.get("has_tests", False) for issue in issues):
        recommendations.append("Add unit/regression tests for stories without linked tests.")
    if ci_failure_count:
        recommendations.append("Fix failing CI/CD jobs and rerun quality gates.")
    if normalized >= 70:
        recommendations.append("Do not release until high-risk blockers and CI failures are resolved.")
    else:
        recommendations.append("Continue monitoring risks and validate regression coverage.")

    metrics = {
        "total_issues": len(issues),
        "blocked_issues": sum(1 for issue in issues if issue.get("blocked")),
        "high_priority_issues": sum(1 for issue in issues if issue.get("priority", "").lower() == "high"),
        "issues_without_tests": sum(1 for issue in issues if not issue.get("has_tests", False)),
        "ci_failure_count": ci_failure_count,
    }

    return {
        "risk_score": normalized,
        "risk_level": level,
        "reasons": reasons[:12],
        "recommendations": recommendations,
        "metrics": metrics,
    }
