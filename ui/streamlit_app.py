from __future__ import annotations

import requests
import pandas as pd
import streamlit as st

API_BASE = "http://127.0.0.1:8000"

st.set_page_config(page_title="AI SDLC Command Center", layout="wide")
st.title("AI SDLC Command Center")
st.caption("Local, free capstone demo: RAG + Agentic workflow + MCP-style tools + Guardrails + Evaluation")


def post(path: str, payload: dict):
    response = requests.post(f"{API_BASE}{path}", json=payload, timeout=120)
    response.raise_for_status()
    return response.json()


def get(path: str):
    response = requests.get(f"{API_BASE}{path}", timeout=120)
    response.raise_for_status()
    return response.json()

with st.sidebar:
    st.header("Setup")
    st.write("1. Start FastAPI")
    st.code("uvicorn app.api.main:app --reload --port 8000")
    st.write("2. Ingest sample project")
    if st.button("Run Ingest"):
        try:
            result = post("/ingest", {"source_path": "sample_project", "reset": True})
            st.success(f"Indexed {result['indexed_chunks']} chunks")
        except Exception as exc:
            st.error(str(exc))

page = st.tabs(["Code Q&A", "PR Review", "Test Generator", "Sprint Risk", "Release Dashboard"])

with page[0]:
    st.subheader("Codebase RAG Q&A")
    question = st.text_area("Ask a codebase question", value="Where is authentication handled?", height=120)
    if st.button("Ask AI", key="ask"):
        try:
            result = post("/ask", {"question": question})
            st.markdown(result["answer"])
            if result.get("sources"):
                st.write("Sources")
                st.dataframe(pd.DataFrame(result["sources"]), use_container_width=True)
        except Exception as exc:
            st.error(str(exc))

with page[1]:
    st.subheader("AI PR Review")
    default_diff = """diff --git a/payment.py b/payment.py
+def process_payment(user_id, amount):
+    password = "admin123"
+    if amount > 0:
+        return db.execute("select * from payments where user_id=" + user_id)
+    return None
"""
    diff = st.text_area("Paste git diff", value=default_diff, height=220)
    if st.button("Review Diff", key="review"):
        try:
            result = post("/review", {"diff_text": diff})
            st.metric("Risk Level", result["risk_level"])
            st.markdown(result["summary"])
            if result.get("findings"):
                st.write("Findings")
                st.dataframe(pd.DataFrame(result["findings"]), use_container_width=True)
            st.write("Suggested tests")
            st.write(result["suggested_tests"])
        except Exception as exc:
            st.error(str(exc))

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
    try:
        result = get("/release")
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
        st.error("Start FastAPI first: " + str(exc))
