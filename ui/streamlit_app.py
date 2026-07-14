from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import logging
import time

import requests
import pandas as pd
import streamlit as st

from app.logging_config import configure_logging

configure_logging()
logger = logging.getLogger("ui")

API_BASE = "http://127.0.0.1:8000"
DEFAULT_OWNER = "chetan-kumar-08"

st.set_page_config(page_title="AI SDLC Command Center", layout="wide")
st.title("AI SDLC Command Center")
st.caption("Pure GitHub MCP for RAG Q&A and PR Review + Test Generator + Sprint Risk + Release Dashboard")


def get(path: str, params: dict | None = None, timeout: int = 180):
    started = time.perf_counter()
    logger.info("UI GET | path=%s | params=%s", path, params)
    try:
        response = requests.get(f"{API_BASE}{path}", params=params, timeout=timeout)
        response.raise_for_status()
        logger.info("UI GET SUCCESS | path=%s | status=%s | elapsed_ms=%s", path, response.status_code, round((time.perf_counter() - started) * 1000, 2))
        return response.json()
    except Exception as exc:
        logger.exception("UI GET ERROR | path=%s | elapsed_ms=%s | error=%s", path, round((time.perf_counter() - started) * 1000, 2), exc)
        raise


def post(path: str, payload: dict, timeout: int = 240):
    started = time.perf_counter()
    safe_payload = dict(payload)
    if "question" in safe_payload:
        safe_payload["question"] = f"<chars={len(str(safe_payload['question']))}>"
    if "story_text" in safe_payload and safe_payload["story_text"]:
        safe_payload["story_text"] = f"<chars={len(str(safe_payload['story_text']))}>"
    logger.info("UI POST | path=%s | payload=%s", path, safe_payload)
    try:
        response = requests.post(f"{API_BASE}{path}", json=payload, timeout=timeout)
        response.raise_for_status()
        logger.info("UI POST SUCCESS | path=%s | status=%s | elapsed_ms=%s", path, response.status_code, round((time.perf_counter() - started) * 1000, 2))
        return response.json()
    except Exception as exc:
        logger.exception("UI POST ERROR | path=%s | elapsed_ms=%s | error=%s", path, round((time.perf_counter() - started) * 1000, 2), exc)
        raise


def load_repos(owner: str):
    logger.info("UI | load_repos | owner=%s", owner)
    repos = get("/mcp/github/repos", params={"owner": owner}).get("repos", [])
    logger.info("UI | load_repos | owner=%s | repo_count=%s", owner, len(repos))
    return repos


with st.sidebar:
    st.header("Runtime")
    st.write("Backend")
    st.code("uvicorn app.api.main:app --reload --port 8000")
    st.write("Frontend")
    st.code("streamlit run ui/streamlit_app.py")
    st.write("MCP logs")
    st.code("logs/github_mcp_calls.log")
    st.divider()
    st.write("Default GitHub owner")
    owner = st.text_input("Owner", value=DEFAULT_OWNER, key="global_owner")
    if st.button("Reload repositories", key="reload_repos"):
        st.cache_data.clear()
        st.session_state.pop("repos", None)
        st.rerun()


@st.cache_data(show_spinner="Loading repositories from GitHub MCP Server...")
def cached_repos(owner: str):
    return load_repos(owner)


try:
    if "repos" not in st.session_state:
        st.session_state["repos"] = cached_repos(owner)
except Exception as exc:
    st.error(f"Could not load repositories through GitHub MCP. Start FastAPI/Docker and check .env. Error: {exc}")
    st.session_state["repos"] = []

repos = st.session_state.get("repos", [])
repo_options = [repo["name"] for repo in repos]
repo_by_name = {repo["name"]: repo for repo in repos}

page = st.tabs([
    "GitHub MCP RAG Q&A",
    "GitHub MCP PR Review",
    "Test Generator",
    "Sprint Risk",
    "Release Dashboard",
])

with page[0]:
    st.subheader("GitHub MCP RAG Q&A")
    st.caption("No local ingest. Code retrieval happens at runtime using GitHub MCP Docker server.")
    if not repo_options:
        st.warning("No repositories loaded. Check token permissions and click Reload repositories in sidebar.")
    else:
        selected_repo_name = st.selectbox("Select repository", repo_options, key="qa_repo")
        selected_repo = repo_by_name[selected_repo_name]
        branch = st.text_input("Branch/ref", value=selected_repo.get("default_branch") or "main", key="qa_branch")
        question = st.text_area(
            "Ask a repository question",
            value="Where is authentication handled?",
            height=130,
            key="qa_question",
        )
        if st.button("Ask via GitHub MCP", key="ask_mcp"):
            try:
                with st.spinner("Calling GitHub MCP search_code/get_file_contents and local LLM..."):
                    result = post(
                        "/mcp/github/rag-qa",
                        {
                            "owner": owner,
                            "repo": selected_repo_name,
                            "branch": branch or None,
                            "question": question,
                        },
                    )
                st.success("Answered using pure GitHub MCP runtime retrieval")
                st.markdown(result["answer"])
                col1, col2 = st.columns(2)
                col1.write("MCP tools used")
                col1.write(result.get("mcp_tools_used", []))
                col2.write("Sources")
                col2.write(result.get("sources", []))
            except Exception as exc:
                st.error(str(exc))

    with st.expander("Debug: list GitHub MCP tools"):
        if st.button("List MCP Tools", key="list_mcp_tools"):
            try:
                tools = get("/mcp/github/tools")["tools"]
                st.dataframe(pd.DataFrame(tools), use_container_width=True)
            except Exception as exc:
                st.error(str(exc))

with page[1]:
    st.subheader("GitHub MCP PR Review")
    st.caption("Open pull requests are loaded through GitHub MCP. Review uses GitHub MCP pull_request_read + local guardrails + Ollama.")
    if not repo_options:
        st.warning("No repositories loaded. Check token permissions and click Reload repositories in sidebar.")
    else:
        selected_pr_repo_name = st.selectbox("Select repository", repo_options, key="pr_repo")
        if st.button("Load open PRs", key="load_prs"):
            try:
                with st.spinner("Loading open PRs through GitHub MCP..."):
                    pr_result = get("/mcp/github/pull-requests", params={"owner": owner, "repo": selected_pr_repo_name})
                st.session_state["open_prs"] = pr_result.get("pull_requests", [])
                st.session_state["open_prs_repo"] = selected_pr_repo_name
                st.success(f"Loaded {len(st.session_state['open_prs'])} open PR(s)")
            except Exception as exc:
                st.error(str(exc))

        prs = st.session_state.get("open_prs", []) if st.session_state.get("open_prs_repo") == selected_pr_repo_name else []
        if prs:
            pr_labels = [f"#{pr['number']} - {pr['title']}" for pr in prs]
            selected_pr_label = st.selectbox("Select open PR", pr_labels, key="selected_pr")
            selected_pr = prs[pr_labels.index(selected_pr_label)]
            if st.button("Review selected PR via GitHub MCP", key="review_selected_pr"):
                try:
                    with st.spinner("Reviewing PR through GitHub MCP + guardrails + local LLM..."):
                        result = post(
                            "/mcp/github/pr-review",
                            {"owner": owner, "repo": selected_pr_repo_name, "pr_number": int(selected_pr["number"])},
                        )
                    st.metric("Risk Level", result["risk_level"])
                    st.markdown(result["summary"])
                    if result.get("findings"):
                        st.write("Findings")
                        st.dataframe(pd.DataFrame(result["findings"]), use_container_width=True)
                    st.write("Suggested tests")
                    st.write(result.get("suggested_tests", []))
                    st.caption(result.get("guardrail_status", ""))
                except Exception as exc:
                    st.error(str(exc))
        else:
            st.info("Click Load open PRs. If no PRs are shown, create a test PR in GitHub first.")

with page[2]:
    st.subheader("Test Case Generator")
    jira_id = st.text_input("Jira ID", value="PROJ-101")
    story_text = st.text_area("Or paste story text", value="", height=120)
    if st.button("Generate Tests", key="tests"):
        try:
            payload = {"jira_id": jira_id if jira_id else None, "story_text": story_text if story_text else None}
            result = post("/tests", payload)
            st.write("Story")
            st.code(result["story"][:3000])
            cols = st.columns(4)
            cols[0].write("Unit")
            cols[0].write(result["unit_tests"])
            cols[1].write("Integration")
            cols[1].write(result["integration_tests"])
            cols[2].write("Negative")
            cols[2].write(result["negative_tests"])
            cols[3].write("Regression")
            cols[3].write(result["regression_tests"])
            st.write("Sample test code")
            st.code(result["sample_test_code"], language="python")
        except Exception as exc:
            st.error(str(exc))

with page[3]:
    st.subheader("Sprint Risk")
    if st.button("Analyze Sprint Risk", key="risk"):
        try:
            result = get("/risk")
            st.metric("Risk Score", result["risk_score"])
            st.metric("Risk Level", result["risk_level"])
            st.write("Reasons")
            st.write(result["reasons"])
            st.write("Recommendations")
            st.write(result["recommendations"])
            st.write("Metrics")
            st.json(result["metrics"])
        except Exception as exc:
            st.error(str(exc))

with page[4]:
    st.subheader("Release Readiness Dashboard")
    st.caption("Click the button to run release readiness. This avoids calling Ollama on every Streamlit page refresh.")
    if st.button("Check Release Readiness", key="release_readiness"):
        try:
            with st.spinner("Analyzing release readiness with sprint data, CI logs, and Ollama..."):
                result = get("/release", timeout=300)
            col1, col2, col3 = st.columns(3)
            col1.metric("Release Status", result["release_status"])
            col2.metric("Risk Score", result["risk_score"])
            col3.metric("Blockers", len(result["blockers"]))
            st.write("Quality gates")
            st.json(result["quality_gates"])
            st.write("Blockers")
            st.write(result["blockers"])
            st.info(result["recommendation"])
        except Exception as exc:
            st.error("Start FastAPI first or check logs: " + str(exc))
