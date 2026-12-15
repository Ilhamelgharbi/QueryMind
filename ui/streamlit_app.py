"""Streamlit interface for the QueryMind API."""
import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT_SECONDS = 120


def api_request(method: str, path: str, payload: dict | None = None) -> dict:
    """Call the API and raise a readable error for transport or response failures."""
    try:
        response = requests.request(
            method,
            f"{API_URL}{path}",
            json=payload,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        raise RuntimeError(
            f"Could not reach the QueryMind API at {API_URL}: {exc}"
        ) from exc

    try:
        body = response.json()
    except ValueError as exc:
        response.raise_for_status()
        raise RuntimeError("The QueryMind API returned an invalid JSON response.") from exc

    if not response.ok:
        detail = body.get("detail") or body.get("error") or response.reason
        raise RuntimeError(f"API request failed ({response.status_code}): {detail}")
    return body


def show_query_result(result: dict) -> None:
    if "sql" in result:
        st.subheader("SQL")
        st.code(result["sql"], language="sql")

    if result.get("error"):
        st.error(result["error"])

    columns = result.get("columns", [])
    rows = result.get("rows", [])
    if rows and columns:
        st.subheader("Results")
        st.dataframe(
            [dict(zip(columns, row)) for row in rows],
            use_container_width=True,
        )
    elif "rows" in result and not result.get("error"):
        st.info("The query returned no rows.")


st.set_page_config(page_title="QueryMind", layout="wide")
st.title("QueryMind")
st.caption("Ask questions about the Chinook database, fix SQL, or get an explanation.")

with st.sidebar:
    st.subheader("Database schema")
    try:
        schema_result = api_request("GET", "/schema")
        for table, columns in schema_result["tables"].items():
            with st.expander(table):
                st.write(", ".join(columns))
    except (RuntimeError, KeyError) as exc:
        st.error(str(exc))
        st.caption("Start the API and refresh this page to load the schema.")

ask_tab, fix_tab, explain_tab = st.tabs(["Ask", "Fix SQL", "Explain SQL"])

with ask_tab:
    with st.form("generate_form"):
        question = st.text_input("What would you like to know?")
        generate_clicked = st.form_submit_button("Generate SQL")
    if generate_clicked:
        if not question.strip():
            st.warning("Enter a question first.")
        else:
            try:
                show_query_result(
                    api_request("POST", "/generate", {"question": question.strip()})
                )
            except RuntimeError as exc:
                st.error(str(exc))

with fix_tab:
    with st.form("fix_form"):
        broken_sql = st.text_area("Broken SQL", height=140)
        error_message = st.text_input("Error message (optional)")
        fix_clicked = st.form_submit_button("Fix SQL")
    if fix_clicked:
        if not broken_sql.strip():
            st.warning("Enter a SQL query first.")
        else:
            try:
                show_query_result(
                    api_request(
                        "POST",
                        "/fix",
                        {"sql": broken_sql.strip(), "error": error_message.strip() or None},
                    )
                )
            except RuntimeError as exc:
                st.error(str(exc))

with explain_tab:
    with st.form("explain_form"):
        sql_to_explain = st.text_area("SQL query", height=140)
        explain_clicked = st.form_submit_button("Explain SQL")
    if explain_clicked:
        if not sql_to_explain.strip():
            st.warning("Enter a SQL query first.")
        else:
            try:
                explanation = api_request(
                    "POST", "/explain", {"sql": sql_to_explain.strip()}
                )
                st.write(explanation["explanation"])
            except (RuntimeError, KeyError) as exc:
                st.error(str(exc))
