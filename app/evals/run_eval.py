from __future__ import annotations

import json
from pathlib import Path

from app.agents.sdlc_agent import SDLCAgent
from app.config import get_settings


def run_evaluation() -> dict:
    settings = get_settings()
    eval_file = settings.root_dir / "app" / "evals" / "eval_questions.json"
    questions = json.loads(eval_file.read_text(encoding="utf-8"))
    agent = SDLCAgent()
    results = []

    for item in questions:
        response = agent.answer_code_question(item["question"])
        returned_sources = [src.file_path for src in response.sources]
        expected = item["expected_sources"]
        hit = any(any(exp in source for source in returned_sources) for exp in expected)
        results.append(
            {
                "id": item["id"],
                "question": item["question"],
                "expected_sources": expected,
                "returned_sources": returned_sources,
                "hit": hit,
            }
        )

    score = sum(1 for r in results if r["hit"]) / max(len(results), 1)
    report = {"retrieval_hit_rate": round(score, 2), "results": results}
    out = settings.root_dir / "eval_report.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(run_evaluation(), indent=2))
