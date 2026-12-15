"""Streamlit interface for QueryMind."""

import os

import pandas as pd
import requests
import streamlit as st


API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
REQUEST_TIMEOUT = 60

st.set_page_config(
    page_title="QueryMind",
    page_icon="",
    layout="wide",
)

st.markdown(
    """
    <style>
    .stApp {
        background:
            radial-gradient(ellipse at top right, rgba(255, 207, 145, 0.26), transparent 34%),
            #fff9f1;
        color: #292333;
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #292234 0%, #1d1927 100%);
    }
    [data-testid="stSidebar"] * {
        color: #fffaf3;
    }
    .hero {
        padding: 1.6rem 1.8rem;
        border-radius: 20px;
        background: linear-gradient(115deg, #c84e35 0%, #ef793f 56%, #f5a64c 100%);
        color: white;
        margin: 0.2rem 0 1.6rem;
        box-shadow: 0 14px 34px rgba(180, 77, 47, 0.2);
        border: 1px solid rgba(255, 255, 255, 0.45);
    }
    .hero h1 {
        color: white;
        margin: 0;
        letter-spacing: -0.035em;
    }
    .hero p {
        margin: 0.35rem 0 0;
        color: #fff7ed;
        opacity: 0.96;
    }
    .status-card {
        padding: 1rem 1.2rem;
        border: 1px solid #f1c49f;
        border-left: 5px solid #df6740;
        border-radius: 12px;
        background: #fffdf9;
        color: #342b3b;
        box-shadow: 0 5px 16px rgba(73, 47, 38, 0.06);
    }
    div[data-testid="stTextInput"] input,
    div[data-testid="stTextArea"] textarea {
        border-radius: 11px;
        border-color: #e8cdb8;
        background: #fffdf9;
    }
    div[data-testid="stTextInput"] input:focus,
    div[data-testid="stTextArea"] textarea:focus {
        border-color: #d85e3b;
        box-shadow: 0 0 0 1px #d85e3b;
    }
    div[data-testid="stButton"] > button[kind="primary"] {
        background: linear-gradient(100deg, #c84e35, #e8733e);
        color: white;
        border: 0;
        border-radius: 10px;
        font-weight: 650;
        box-shadow: 0 5px 14px rgba(200, 78, 53, 0.19);
        transition: transform 120ms ease, box-shadow 120ms ease;
    }
    div[data-testid="stButton"] > button[kind="primary"]:hover {
        background: linear-gradient(100deg, #ae402c, #d76032);
        color: white;
        transform: translateY(-1px);
        box-shadow: 0 8px 18px rgba(200, 78, 53, 0.26);
    }
    [data-baseweb="tab-list"] {
        gap: 0.5rem;
        border-bottom: 1px solid #e5d3c3;
    }
    button[data-baseweb="tab"] {
        background: #f0e5da !important;
        border: 1px solid #dfcabb !important;
        border-radius: 10px 10px 0 0 !important;
        color: #342b3b !important;
        font-weight: 700 !important;
        opacity: 1 !important;
        padding: 0.65rem 1rem !important;
    }
    button[data-baseweb="tab"] * {
        color: inherit !important;
    }
    button[data-baseweb="tab"]:hover {
        background: #e8d4c2 !important;
        color: #292234 !important;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        background: #c84e35 !important;
        border-color: #c84e35 !important;
        color: #ffffff !important;
    }
    [data-baseweb="tab-highlight"] {
        background-color: #c84e35 !important;
        height: 3px !important;
    }
    h2, h3 {
        color: #342b3b;
    }
    [data-testid="stDataFrame"] {
        border: 1px solid #ead8c8;
        border-radius: 12px;
        overflow: hidden;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def api_get(path: str) -> dict:
    response = requests.get(f"{API_URL}{path}", timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    return response.json()


def api_post(path: str, payload: dict) -> dict:
    response = requests.post(
        f"{API_URL}{path}",
        json=payload,
        timeout=REQUEST_TIMEOUT,
    )
    if not response.ok:
        try:
            detail = response.json()
            message = detail.get("error") or detail.get("detail") or str(detail)
        except requests.JSONDecodeError:
            message = response.text
        raise RuntimeError(f"{message} (HTTP {response.status_code})")
    return response.json()


def show_api_error(exc: Exception) -> None:
    st.error(f"Unable to reach QueryMind: {exc}")


def show_results(columns: list[str], rows: list[list], truncated: bool = False) -> None:
    if rows:
        dataframe = pd.DataFrame(rows, columns=columns)
        st.dataframe(dataframe, use_container_width=True, hide_index=True)
        st.caption(f"{len(rows)} row(s) returned")
    else:
        st.info("No rows returned.")

    if truncated:
        st.warning("The result was truncated by the 100-row limit.")


@st.cache_data(ttl=300)
def get_schema() -> dict:
    return api_get("/schema")


with st.sidebar:
    st.markdown("## QueryMind")
    st.caption("Natural-language SQL assistant")

    st.divider()
    try:
        health = api_get("/health")
        if health.get("status") == "ok":
            st.success("API connected")
        else:
            st.warning("API responded unexpectedly")
    except Exception as exc:
        show_api_error(exc)

    st.divider()
    st.markdown("### Database schema")
    try:
        tables = get_schema().get("tables", {})
        if tables:
            for table, table_columns in sorted(tables.items()):
                with st.expander(table):
                    st.code("\n".join(table_columns), language="text")
        else:
            st.info("No tables returned.")
    except Exception as exc:
        show_api_error(exc)

    st.divider()
    st.markdown("### Example questions")
    st.caption("Use these in the Ask tab:")
    for example in (
        "How many customers are from Brazil?",
        "List all genre names alphabetically.",
        "Which 5 customers spent the most?",
    ):
        st.write(f"- {example}")


st.markdown(
    """
    <div class="hero">
        <h1>QueryMind</h1>
        <p>Explore the Chinook database using plain English or work with SQL directly.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

ask_tab, fix_tab, explain_tab = st.tabs(
    ["Ask the database", "Fix SQL", "Explain SQL"]
)

with ask_tab:
    question = st.text_input(
        "What would you like to know?",
        placeholder="Which 5 customers spent the most?",
        key="ask_question",
    )

    col1, col2 = st.columns([1, 5])
    ask_button = col1.button("Generate & run", type="primary", use_container_width=True)

    if ask_button:
        if not question.strip():
            st.warning("Enter a question first.")
        else:
            with st.spinner("Generating SQL and querying the database..."):
                try:
                    result = api_post("/generate", {"question": question.strip()})
                except Exception as exc:
                    show_api_error(exc)
                else:
                    st.subheader("Generated SQL")
                    st.code(result.get("sql", ""), language="sql")

                    if result.get("error"):
                        st.error(result["error"])
                    else:
                        show_results(
                            result.get("columns", []),
                            result.get("rows", []),
                            result.get("truncated", False),
                        )

                    if result.get("retries", 0):
                        st.info(f"SQL corrected automatically after {result['retries']} retry/retries.")

with fix_tab:
    broken_sql = st.text_area(
        "Broken SQL",
        height=170,
        placeholder="SELEC * FROM Customer",
        key="broken_sql",
    )
    sql_error = st.text_input(
        "Database error (optional)",
        placeholder="near 'SELEC': syntax error",
        key="fix_error",
    )

    fix_button = st.button("Fix SQL", type="primary", use_container_width=True)

    if fix_button:
        if not broken_sql.strip():
            st.warning("Enter a SQL query to fix.")
        else:
            with st.spinner("Asking the model to repair the SQL..."):
                try:
                    result = api_post(
                        "/fix",
                        {
                            "sql": broken_sql.strip(),
                            "error": sql_error.strip() or None,
                        },
                    )
                except Exception as exc:
                    show_api_error(exc)
                else:
                    st.subheader("Corrected SQL")
                    st.code(result.get("sql", ""), language="sql")

                    if result.get("error"):
                        st.error(result["error"])
                    else:
                        show_results(
                            result.get("columns", []),
                            result.get("rows", []),
                        )

with explain_tab:
    sql_to_explain = st.text_area(
        "SQL to explain",
        height=220,
        placeholder="SELECT Country, COUNT(*) FROM Customer GROUP BY Country;",
        key="explain_sql",
    )

    explain_button = st.button("Explain SQL", type="primary", use_container_width=True)

    if explain_button:
        if not sql_to_explain.strip():
            st.warning("Enter a SQL query to explain.")
        else:
            with st.spinner("Preparing the explanation..."):
                try:
                    result = api_post(
                        "/explain",
                        {"sql": sql_to_explain.strip()},
                    )
                except Exception as exc:
                    show_api_error(exc)
                else:
                    st.subheader("Explanation")
                    st.markdown(
                        f'<div class="status-card">{result.get("explanation", "")}</div>',
                        unsafe_allow_html=True,
                    )
