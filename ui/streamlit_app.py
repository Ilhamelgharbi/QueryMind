"""QueryMind's enterprise-style Streamlit interface."""

import html
import inspect
import os
import re

import pandas as pd
import requests
import streamlit as st


API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT = 90
ROW_CAP = 100
EXAMPLES = [
    "How many customers are from Brazil?",
    "Which 5 customers spent the most?",
    "Which genre has the most tracks?",
    "SELECT Country, COUNT(*) FROM Customer GROUP BY Country;",
]
BUTTON_WIDTH = (
    {"width": "stretch"}
    if "width" in inspect.signature(st.button).parameters
    else {"use_container_width": True}
)
SQL_START = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)

st.set_page_config(page_title="QueryMind", page_icon="🧠", layout="wide")

st.markdown(
    """
    <style>
    .stApp {
        background:
            radial-gradient(ellipse at top right, rgba(75, 120, 195, 0.16), transparent 34%),
            #edf2f8;
        color: #1e2d42;
    }
    .block-container {
        max-width: 1240px;
        padding-top: 1.5rem;
        padding-bottom: 4rem;
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #172b46 0%, #203958 100%);
        border-right: 1px solid #284462;
    }
    [data-testid="stSidebar"] * {
        color: #f3f6fb;
    }
    [data-testid="stSidebar"] [data-testid="stAlert"] {
        border: 1px solid #c5d5e8;
        border-left: 4px solid #5b82b7;
        border-radius: 10px;
        background: #f1f5fa;
    }
    [data-testid="stSidebar"] [data-testid="stAlert"] * {
        color: #203b5d;
    }
    .qm-sidebar-model {
        padding: 0.75rem 0.85rem;
        border: 1px solid #c5d5e8;
        border-left: 4px solid #5b82b7;
        border-radius: 10px;
        background: #f1f5fa;
        color: #203b5d;
    }
    .qm-sidebar-model-label {
        color: #52657e;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.06em;
        text-transform: uppercase;
    }
    .qm-sidebar-model-value {
        overflow-wrap: anywhere;
        margin-top: 0.25rem;
        color: #203b5d;
        font-size: 0.95rem;
        font-weight: 700;
    }
    .qm-hero {
        padding: 1.55rem 1.8rem;
        border: 1px solid #31547b;
        border-radius: 18px;
        background: linear-gradient(115deg, #172f50 0%, #244b7b 58%, #3566a4 100%);
        box-shadow: 0 12px 30px rgba(27, 55, 91, 0.2);
    }
    .qm-hero h1 {
        margin: 0;
        color: #ffffff;
        font-size: 2rem;
        letter-spacing: -0.035em;
    }
    .qm-hero p {
        margin: 0.4rem 0 0;
        color: #dce8f8;
    }
    .qm-status {
        min-height: 88px;
        padding: 0.95rem 1.05rem;
        border: 1px solid #d3deeb;
        border-top: 3px solid #4d79b5;
        border-radius: 12px;
        background: #ffffff;
        box-shadow: 0 6px 18px rgba(35, 57, 86, 0.08);
    }
    .qm-status-label {
        color: #52657e;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.07em;
        text-transform: uppercase;
    }
    .qm-status-value {
        overflow-wrap: anywhere;
        margin-top: 0.38rem;
        color: #172f50;
        font-size: 0.98rem;
        font-weight: 700;
    }
    [data-testid="stChatMessage"] {
        border: 1px solid #d6e0ed;
        border-left: 4px solid #5b82b7;
        border-radius: 14px;
        background: #ffffff;
        box-shadow: 0 4px 14px rgba(35, 57, 86, 0.05);
    }
    [data-testid="stChatInput"] {
        border: 1px solid #aebfd4;
        border-radius: 14px;
        background: #ffffff;
        box-shadow: 0 5px 18px rgba(35, 57, 86, 0.09);
    }
    [data-baseweb="tab-list"] {
        gap: 0.55rem;
        padding: 0.45rem;
        border: 1px solid #c6d3e2;
        border-radius: 13px;
        background: #dce5f0;
    }
    button[data-baseweb="tab"] {
        min-height: 2.8rem;
        padding: 0.55rem 1.1rem !important;
        border: 1px solid #c1cede !important;
        border-radius: 9px !important;
        background: #cbd7e6 !important;
        color: #263b56 !important;
        font-size: 0.96rem !important;
        font-weight: 750 !important;
        opacity: 1 !important;
    }
    button[data-baseweb="tab"] * {
        color: inherit !important;
    }
    button[data-baseweb="tab"]:hover {
        border-color: #6a88ad !important;
        background: #b9c9dd !important;
        color: #172f50 !important;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        border-color: #244b7b !important;
        background: #244b7b !important;
        color: #ffffff !important;
        box-shadow: 0 3px 9px rgba(25, 55, 91, 0.2);
    }
    [data-baseweb="tab-highlight"] {
        display: none !important;
    }
    div[role="tabpanel"] {
        margin-top: 0.7rem;
        padding: 1rem 1.1rem;
        border: 1px solid #dbe3ee;
        border-radius: 14px;
        background: rgba(255, 255, 255, 0.78);
    }
    div[data-testid="stButton"] > button {
        border-color: #c5d2e1;
        border-radius: 9px;
        color: #263b56;
        font-weight: 650;
    }
    div[data-testid="stButton"] > button:hover {
        border-color: #4779c7;
        color: #244b7b;
    }
    div[data-testid="stButton"] > button[kind="primary"] {
        border: 0;
        background: linear-gradient(100deg, #244b7b, #4779c7);
        color: white;
        box-shadow: 0 5px 14px rgba(36, 75, 123, 0.22);
    }
    div[data-testid="stButton"] > button[kind="primary"]:hover {
        background: linear-gradient(100deg, #18385f, #3869ad);
        color: white;
    }
    div[data-testid="stTextInput"] input,
    div[data-testid="stTextArea"] textarea {
        border-color: #bdcadd;
        border-radius: 10px;
        background: #ffffff;
    }
    [data-testid="stDataFrame"] {
        overflow: hidden;
        border: 1px solid #d5dfeb;
        border-radius: 11px;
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
            body = response.json()
            message = body.get("error") or body.get("detail") or str(body)
        except ValueError:
            message = response.text
        raise RuntimeError(f"{message} (HTTP {response.status_code})")
    return response.json()


@st.cache_data(ttl=300)
def get_schema() -> dict:
    return api_get("/schema").get("tables", {})


def queue(
    text: str,
    intent: str | None = None,
    sql: str = "",
    error: str | None = None,
) -> None:
    st.session_state.queued = {
        "text": text,
        "intent": intent,
        "sql": sql,
        "error": error,
    }


def parse_message(text: str) -> dict:
    """Route natural-language requests and SQL slash commands."""
    value = text.strip()
    lowered = value.lower()
    if lowered.startswith("/fix"):
        return {
            "text": value,
            "intent": "fix",
            "sql": value[4:].strip(),
            "error": None,
        }
    if lowered.startswith("/explain"):
        return {
            "text": value,
            "intent": "explain",
            "sql": value[8:].strip(),
            "error": None,
        }
    if SQL_START.match(value):
        return {"text": value, "intent": "explain", "sql": value, "error": None}
    return {"text": value, "intent": "generate", "sql": "", "error": None}


def run_chat_action(job: dict) -> dict:
    """Send a chat action to the corresponding API route."""
    intent = job["intent"]
    try:
        if intent == "generate":
            result = api_post("/generate", {"question": job["text"]})
        elif intent == "fix":
            if not job["sql"]:
                return {
                    "role": "assistant",
                    "intent": "text",
                    "data": {"text": "Usage: `/fix SELEC * FROM Customer`"},
                }
            result = api_post(
                "/fix",
                {"sql": job["sql"], "error": job.get("error")},
            )
        else:
            if not job["sql"]:
                return {
                    "role": "assistant",
                    "intent": "text",
                    "data": {"text": "Usage: `/explain SELECT ...`"},
                }
            result = api_post("/explain", {"sql": job["sql"]})
    except (requests.RequestException, RuntimeError) as exc:
        return {
            "role": "assistant",
            "intent": "failure",
            "data": {"text": str(exc)},
        }
    return {"role": "assistant", "intent": intent, "data": result}


def show_results(columns: list[str], rows: list[list], key_prefix: str) -> None:
    if not rows:
        st.info("The query completed successfully but returned no rows.")
        return

    dataframe = pd.DataFrame(rows, columns=columns)
    st.dataframe(dataframe, **BUTTON_WIDTH, hide_index=True)
    st.caption(f"{len(rows)} row(s) returned" + (" · capped at 100 rows" if len(rows) >= ROW_CAP else ""))
    st.download_button(
        "Download CSV",
        dataframe.to_csv(index=False),
        "querymind-results.csv",
        "text/csv",
        key=f"download_{key_prefix}",
        use_container_width=True,
    )


def render_chat_result(message: dict, index: int) -> None:
    intent, data = message["intent"], message["data"]
    if intent == "text":
        st.markdown(data["text"])
        return
    if intent == "failure":
        st.error(f"Request failed: {data['text']}")
        return
    if intent == "explain":
        st.markdown(data.get("explanation", "No explanation returned."))
        return

    sql = data.get("sql", "")
    st.caption("Corrected SQL" if intent == "fix" else "Generated SQL")
    st.code(sql, language="sql")
    if data.get("retries"):
        st.caption(f"Automatically corrected after {data['retries']} retry/retries.")

    if data.get("error"):
        st.error(data["error"])
        st.button(
            "Fix this query",
            key=f"chat_fix_{index}",
            on_click=queue,
            args=(f"/fix {sql}", "fix", sql, data["error"]),
            **BUTTON_WIDTH,
        )
        return

    show_results(data.get("columns", []), data.get("rows", []), f"chat_{index}")
    if intent == "generate":
        st.button(
            "Explain this SQL",
            key=f"chat_explain_{index}",
            on_click=queue,
            args=(f"/explain {sql}", "explain", sql),
            **BUTTON_WIDTH,
        )


def render_message(message: dict, index: int) -> None:
    if message["role"] == "user":
        with st.chat_message("user"):
            if message.get("intent") == "generate":
                st.markdown(message["text"])
            elif SQL_START.match(message["text"]):
                st.code(message["text"], language="sql")
            else:
                st.markdown(message["text"])
    else:
        with st.chat_message("assistant", avatar="🧠"):
            render_chat_result(message, index)


def submit_direct_action(endpoint: str, payload: dict) -> dict | None:
    try:
        return api_post(endpoint, payload)
    except (requests.RequestException, RuntimeError) as exc:
        st.error(f"Request failed: {exc}")
        return None


if "messages" not in st.session_state:
    st.session_state.messages = []
if "queued" not in st.session_state:
    st.session_state.queued = None

try:
    health = api_get("/health")
    api_connected = health.get("status") == "ok"
    health_error = None
except requests.RequestException as exc:
    health = {}
    api_connected = False
    health_error = str(exc)

provider = health.get("provider", "Unavailable")
model = health.get("model", "Unavailable")

with st.sidebar:
    st.markdown("## QueryMind")
    st.caption("Natural-language SQL workspace")
    st.divider()

    st.markdown("### System status")
    if api_connected:
        st.success("API connected · healthy")
    else:
        st.error("API connection unavailable")
        if health_error:
            st.caption(health_error)

    st.markdown("**Active model**")
    st.markdown(
        f'<div class="qm-sidebar-model">'
        f'<div class="qm-sidebar-model-label">Provider</div>'
        f'<div class="qm-sidebar-model-value">{html.escape(str(provider))}</div>'
        f'<div class="qm-sidebar-model-label" style="margin-top:0.65rem">Model</div>'
        f'<div class="qm-sidebar-model-value">{html.escape(str(model))}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )
    st.caption("Model availability is confirmed when a request succeeds.")
    st.caption(f"API endpoint: `{API_URL}`")

    st.divider()
    st.markdown("### 🗂️ Codebase")
    try:
        for table, columns in sorted(get_schema().items()):
            with st.expander(table):
                st.code("\n".join(columns), language="text")
    except requests.RequestException:
        st.caption("Schema unavailable while the API is disconnected.")

    st.divider()
    st.markdown("### 💡 Example questions")
    for example_index, example in enumerate(EXAMPLES):
        st.button(
            example if len(example) < 43 else example[:40] + "...",
            key=f"example_{example_index}",
            on_click=queue,
            args=(example,),
            **BUTTON_WIDTH,
        )

    if st.button("Clear conversation", **BUTTON_WIDTH):
        st.session_state.messages = []
        st.session_state.queued = None
        st.rerun()

    st.caption("Chat commands: `/fix <sql>` · `/explain <sql>`")

st.markdown(
    f"""
    <div class="qm-hero">
        <h1>🧠 QueryMind</h1>
        <p>Ask, analyze, and repair SQL against your Chinook database.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

status_columns = st.columns(3)
status_values = [
    ("API connection", "Connected" if api_connected else "Unavailable"),
    ("Service health", "Healthy" if api_connected else "Offline"),
    ("Model", f"{provider} · {model}"),
]
for column, (label, value) in zip(status_columns, status_values):
    with column:
        st.markdown(
            f'<div class="qm-status"><div class="qm-status-label">{html.escape(label)}</div>'
            f'<div class="qm-status-value">{html.escape(str(value))}</div></div>',
            unsafe_allow_html=True,
        )
st.write("")

if not api_connected:
    st.warning("The API is not reachable. Start FastAPI, then refresh this page.")

ask_tab, fix_tab, explain_tab = st.tabs(
    ["💬 Ask", "🛠️ Fix SQL", "📘 Explain SQL"]
)

with ask_tab:
    st.caption("Ask in plain English, paste a SELECT query to explain it, or use `/fix <sql>`.")
    if not st.session_state.messages:
        with st.chat_message("assistant", avatar="🧠"):
            st.markdown(
                "Welcome! I can generate SQL from a question, explain a query, "
                "or help repair broken SQL. Choose an example or ask below."
            )
            example_columns = st.columns(2)
            for example_index, example in enumerate(EXAMPLES):
                example_columns[example_index % 2].button(
                    example if len(example) < 52 else example[:49] + "...",
                    key=f"welcome_example_{example_index}",
                    on_click=queue,
                    args=(example,),
                    **BUTTON_WIDTH,
                )

    for message_index, message in enumerate(st.session_state.messages):
        render_message(message, message_index)

    typed_message = st.chat_input("Ask a question, paste SQL, or type /fix ...")
    job = None
    if typed_message:
        job = parse_message(typed_message)
    elif st.session_state.queued:
        queued = st.session_state.queued
        job = queued if queued["intent"] else parse_message(queued["text"])
    st.session_state.queued = None

    if job:
        user_message = {
            "role": "user",
            "text": job["text"],
            "intent": job["intent"],
        }
        st.session_state.messages.append(user_message)
        render_message(user_message, len(st.session_state.messages) - 1)
        with st.chat_message("assistant", avatar="🧠"):
            with st.spinner("QueryMind is working..."):
                assistant_message = run_chat_action(job)
            render_chat_result(assistant_message, len(st.session_state.messages))
        st.session_state.messages.append(assistant_message)
        st.rerun()

with fix_tab:
    st.caption("Provide a broken query and, if available, its database error.")
    broken_sql = st.text_area(
        "Broken SQL",
        height=170,
        placeholder="SELEC * FROM Customer",
        key="direct_broken_sql",
    )
    sql_error = st.text_input(
        "Database error (optional)",
        placeholder="near 'SELEC': syntax error",
        key="direct_fix_error",
    )
    if st.button("Fix SQL", type="primary", **BUTTON_WIDTH):
        if not broken_sql.strip():
            st.warning("Enter a SQL query to fix.")
        else:
            with st.spinner("Repairing the query..."):
                result = submit_direct_action(
                    "/fix",
                    {"sql": broken_sql.strip(), "error": sql_error.strip() or None},
                )
            if result is not None:
                st.subheader("Corrected SQL")
                st.code(result.get("sql", ""), language="sql")
                if result.get("error"):
                    st.error(result["error"])
                else:
                    show_results(result.get("columns", []), result.get("rows", []), "direct_fix")

with explain_tab:
    st.caption("Get a concise plain-language explanation of a SQL query.")
    sql_to_explain = st.text_area(
        "SQL to explain",
        height=220,
        placeholder="SELECT Country, COUNT(*) FROM Customer GROUP BY Country;",
        key="direct_explain_sql",
    )
    if st.button("Explain SQL", type="primary", **BUTTON_WIDTH):
        if not sql_to_explain.strip():
            st.warning("Enter a SQL query to explain.")
        else:
            with st.spinner("Preparing the explanation..."):
                result = submit_direct_action(
                    "/explain",
                    {"sql": sql_to_explain.strip()},
                )
            if result is not None:
                st.subheader("Explanation")
                st.info(result.get("explanation", "No explanation returned."))
