from app.agents.risk_engine import calculate_sprint_risk


def test_high_risk_when_blocked_and_ci_failures():
    issues = [
        {
            "id": "A-1",
            "priority": "High",
            "story_points": 8,
            "blocked": True,
            "defects": 2,
            "days_open": 12,
            "has_tests": False,
        }
    ]
    result = calculate_sprint_risk(issues, ci_failure_count=2)
    assert result["risk_level"] == "High"
    assert result["risk_score"] >= 70


def test_low_risk_when_clean():
    issues = [
        {
            "id": "A-2",
            "priority": "Low",
            "story_points": 2,
            "blocked": False,
            "defects": 0,
            "days_open": 2,
            "has_tests": True,
        }
    ]
    result = calculate_sprint_risk(issues, ci_failure_count=0)
    assert result["risk_level"] == "Low"
