"""QueryMind chat interface for generating, fixing, and explaining SQL."""

import inspect
import json
import os
import re
import time
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT = 90
ROW_CAP = 100
ROOT_DIR = Path(__file__).resolve().parents[1]
EXAMPLES = [
    "How many customers are from Brazil?",
    "Which 5 customers spent the most?",
    "Which genre has the most tracks?",
    "SELECT Country, COUNT(*) FROM Customer GROUP BY Country;",
]
SQL_START = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)


def stretch_args(widget) -> dict:
    if "width" in inspect.signature(widget).parameters:
        return {"width": "stretch"}
    return {"use_container_width": True}


BUTTON_STRETCH = stretch_args(st.button)
DATAFRAME_STRETCH = stretch_args(st.dataframe)

st.set_page_config(page_title="QueryMind", page_icon="🧠", layout="wide")
st.markdown(
    """
    <style>
    .stApp {
        background:
            radial-gradient(ellipse at top right, rgba(75, 120, 195, 0.22), transparent 34%),
            #e4ebf4;
        color: #1e2d42;
    }
    .block-container {
        max-width: 1240px;
        padding: 1.5rem 1.5rem 4rem;
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #172b46 0%, #203958 100%);
        border-right: 1px solid #284462;
    }
    [data-testid="stSidebar"] > div:first-child { padding-top: 1.6rem; }
    [data-testid="stSidebar"] * { color: #f3f6fb; }
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 {
        color: #ffffff !important;
        font-weight: 700;
    }
    [data-testid="stSidebar"] [data-testid="stExpander"] {
        margin-bottom: 0.55rem;
        border: 1px solid #cbd8e8;
        border-radius: 12px;
        background: #f4f7fb;
    }
    [data-testid="stSidebar"] [data-testid="stExpander"] summary {
        min-height: 2.8rem;
        color: #183451 !important;
        font-weight: 750;
    }
    [data-testid="stSidebar"] [data-testid="stExpander"] summary * {
        color: #183451 !important;
    }
    [data-testid="stSidebar"] [data-testid="stExpander"] [data-testid="stExpanderDetails"] {
        border-top: 1px solid #dce5ef;
        background: #ffffff;
        color: #26364d !important;
    }
    [data-testid="stSidebar"] [data-testid="stExpander"] [data-testid="stExpanderDetails"] * {
        color: #26364d !important;
    }
    [data-testid="stSidebar"] [data-testid="stMetric"] {
        border: 1px solid #d7e1ed;
        border-radius: 10px;
        background: #ffffff;
    }
    [data-testid="stSidebar"] [data-testid="stMetric"] * {
        color: #183451 !important;
    }
    [data-testid="stSidebar"] [data-testid="stAlert"] {
        border-radius: 10px;
        background: #eef4fb;
        color: #183451 !important;
    }
    [data-testid="stSidebar"] [data-testid="stAlert"] * {
        color: #183451 !important;
    }
    [data-testid="stSidebar"] [data-testid="stSelectbox"] label,
    [data-testid="stSidebar"] [data-testid="stSelectbox"] label * {
        color: #f3f6fb !important;
        font-weight: 650;
    }
    .qm-model-label {
        margin: 0.75rem 0 0.35rem;
        color: #f3f6fb;
        font-size: 0.9rem;
        font-weight: 700;
    }
    [data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] > div {
        min-height: 2.8rem;
        border: 2px solid #a9bfd9;
        border-radius: 9px;
        background: #f8fafc;
    }
    [data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] * {
        color: #183451 !important;
    }
    h1 { color: #172b4d; font-weight: 720; letter-spacing: -0.035em; }
    [data-testid="stCaptionContainer"] { color: #52637a; }
    [data-testid="stChatMessage"] {
        background: #ffffff;
        border: 2px solid #9aacc3 !important;
        border-left: 6px solid #315f96 !important;
        border-radius: 15px;
        padding: 0.9rem 1.1rem;
        margin: 0.65rem 0;
        box-shadow: 0 6px 18px rgba(23, 43, 77, 0.1);
    }
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
        background: #dce8f7 !important;
        border-color: #8099b8 !important;
        border-left-color: #1e4f89 !important;
    }
    [data-testid="stChatInput"] {
        background: #ffffff;
        border: 2px solid #8da3bf;
        border-radius: 15px;
        box-shadow: 0 8px 26px rgba(23, 43, 77, 0.13);
    }
    [data-testid="stChatInput"] textarea {
        color: #172b4d;
    }
    [data-testid="stChatInput"]:focus-within {
        border-color: #2457a6;
        box-shadow: 0 0 0 2px rgba(71, 121, 199, 0.2);
    }
    [data-testid="stExpander"] {
        background: #ffffff;
        border: 1px solid #dfe6ef;
        border-radius: 12px;
        margin-bottom: 0.45rem;
    }
    [data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #e1e8f0;
        border-radius: 12px;
        padding: 0.65rem 0.8rem;
    }
    [data-testid="stDataFrame"] {
        border: 1px solid #e1e8f0;
        border-radius: 12px;
        overflow: hidden;
    }
    div[data-testid="stSelectbox"] [data-baseweb="select"] > div {
        background: #ffffff;
        border-color: #d3deeb;
        border-radius: 10px;
    }
    div[data-testid="stButton"] > button {
        background: #ffffff;
        border: 1px solid #d7e0eb;
        border-radius: 10px;
        color: #26364d;
        min-height: 2.65rem;
        text-align: left;
        white-space: normal;
        transition: background 150ms ease, border-color 150ms ease, color 150ms ease;
    }
    [data-testid="stSidebar"] div[data-testid="stButton"] > button {
        background: #f4f7fb;
        border-color: #c5d5e8;
        color: #183451 !important;
        font-weight: 700;
    }
    [data-testid="stSidebar"] div[data-testid="stButton"] > button * {
        color: #183451 !important;
    }
    [data-testid="stSidebar"] div[data-testid="stButton"] > button:hover {
        background: #dce8f6;
        border-color: #9fb8d6;
        color: #172b46 !important;
    }
    div[data-testid="stButton"] > button:hover {
        background: #f8faff;
        border-color: #9fb3cc;
        color: #172b4d;
    }
    div[data-testid="stButton"] > button:focus-visible {
        outline: 3px solid #76a9fa;
        outline-offset: 2px;
    }
    div[data-testid="stButton"] > button[kind="primary"] {
        background: #2457a6;
        border-color: #2457a6;
        color: #ffffff;
        font-weight: 650;
    }
    div[data-testid="stButton"] > button[kind="primary"]:hover {
        background: #1e4585;
        border-color: #1e4585;
        color: #ffffff;
    }
    @media (max-width: 640px) {
        .block-container { padding: 1.25rem 0.8rem 5rem; }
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
            message = body.get("detail") or body.get("error") or str(body)
        except requests.JSONDecodeError:
            message = response.text
        raise RuntimeError(f"{message} (HTTP {response.status_code})")
    return response.json()


def get_info() -> dict:
    try:
        return api_get("/info")
    except requests.RequestException as exc:
        return {
            "generate_default": "api",
            "local_available": False,
            "api_key_configured": False,
            "api_provider": "",
            "api_model": "",
            "local_model": "",
            "error": str(exc),
        }


@st.cache_data(ttl=300)
def get_schema() -> dict:
    return api_get("/schema").get("tables", {})


@st.cache_data(ttl=300)
def get_finetune_results() -> dict:
    results = {}
    for name in ("base", "tuned"):
        path = ROOT_DIR / "finetune" / "results" / f"{name}.json"
        if path.is_file():
            results[name] = json.loads(path.read_text(encoding="utf-8"))
    return results


@st.cache_data(ttl=300)
def get_adapter_config() -> dict:
    path = ROOT_DIR / "finetune" / "models" / "qwen-spider" / "adapter_config.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def queue(text: str, intent: str | None = None, sql: str = "", error: str | None = None) -> None:
    st.session_state.queued = {"text": text, "intent": intent, "sql": sql, "error": error}


def parse(text: str) -> dict:
    """Choose an action from a chat message."""
    value = text.strip()
    lowered = value.lower()
    if lowered.startswith("/fix"):
        return {"text": value, "intent": "fix", "sql": value[4:].strip(), "error": None}
    if lowered.startswith("/explain"):
        return {"text": value, "intent": "explain", "sql": value[8:].strip(), "error": None}
    if SQL_START.match(value):
        return {"text": value, "intent": "explain", "sql": value, "error": None}
    return {"text": value, "intent": "generate", "sql": "", "error": None}


def run(job: dict, provider: str) -> dict:
    """Run one chat request and return the assistant reply."""
    started = time.perf_counter()
    try:
        if job["intent"] == "generate":
            data = api_post(
                "/generate",
                {"question": job["text"], "provider": provider},
            )
        elif job["intent"] == "fix":
            if not job["sql"]:
                data = {"text": "Usage: `/fix SELEC * FROM Customer`"}
                return {"intent": "text", "data": data}
            data = api_post("/fix", {"sql": job["sql"], "error": job.get("error")})
        else:
            if not job["sql"]:
                data = {"text": "Usage: `/explain SELECT ...`"}
                return {"intent": "text", "data": data}
            data = api_post("/explain", {"sql": job["sql"]})
    except Exception as exc:
        return {
            "intent": "failure",
            "data": {"text": str(exc)},
            "elapsed": time.perf_counter() - started,
        }
    return {
        "intent": job["intent"],
        "data": data,
        "elapsed": time.perf_counter() - started,
    }


def render_finetune_info(info: dict) -> None:
    adapter = get_adapter_config()
    results = get_finetune_results()
    base = results.get("base", {})
    tuned = results.get("tuned", {})

    st.markdown("**Fine-tuning**")
    st.caption(
        f"{info.get('local_model') or 'Qwen2.5-Coder-0.5B'} · Spider dataset · "
        f"LoRA rank {adapter.get('r', 16)}, alpha {adapter.get('lora_alpha', 32)}"
    )
    st.caption(
        f"Adapter: {'available' if info.get('local_available') else 'not found'} · "
        "training script default: 2 epochs"
    )
    if not tuned:
        st.info("Fine-tuning evaluation results are not available.")
        return

    for key, label in (("spider-dev", "Spider dev"), ("chinook", "Chinook")):
        if key not in tuned:
            continue
        current = tuned[key]
        previous = base.get(key, {})
        accuracy = float(current.get("execution_accuracy", 0))
        baseline = float(previous.get("execution_accuracy", 0))
        delta = (accuracy - baseline) * 100
        delta_text = f"{delta:+.1f} pp vs base" if key in base else None
        st.metric(label, f"{accuracy:.1%}", delta_text)
        st.caption(
            f"Execution: {current.get('correct', 0)}/{current.get('total', 0)} · "
            f"valid SQL: {float(current.get('valid_sql_rate', 0)):.1%} "
            f"(base {float(previous.get('valid_sql_rate', 0)):.1%})"
        )

    groups = tuned.get("chinook", {}).get("by_group", {})
    if groups:
        group_scores = [
            f"{name.title()} {values[0]}/{values[1]} ({values[0] / values[1]:.0%})"
            for name, values in groups.items()
            if len(values) == 2 and values[1]
        ]
        if group_scores:
            st.caption("Chinook difficulty: " + " · ".join(group_scores))


def render_assistant(message: dict, index: int) -> None:
    intent, data = message["intent"], message["data"]
    if intent == "text":
        st.markdown(data["text"])
        return
    if intent == "failure":
        st.error(f"Could not complete the request: {data['text']}")
        st.caption("The API may still be loading the local model. Try again in a moment.")
        return
    if intent == "explain":
        st.markdown(data.get("explanation", "No explanation returned."))
        st.caption(f"Completed in {message.get('elapsed', 0):.1f}s")
        return

    sql = data.get("sql", "")
    st.caption("Corrected SQL" if intent == "fix" else "Generated SQL")
    st.code(sql, language="sql")
    if data.get("error"):
        st.error(data["error"])
        if intent == "generate":
            st.button(
                "Fix this SQL",
                key=f"fix_{index}",
                on_click=queue,
                args=(f"/fix {sql}", "fix", sql, data["error"]),
            )
        return

    rows, columns = data.get("rows", []), data.get("columns", [])
    if rows:
        frame = pd.DataFrame(rows, columns=columns)
        st.dataframe(frame, **DATAFRAME_STRETCH, hide_index=True)
        count = f"{len(rows)} row(s)"
        if len(rows) >= ROW_CAP:
            count += f" · limited to {ROW_CAP}"
        st.caption(f"{count} · completed in {message.get('elapsed', 0):.1f}s")
        st.download_button(
            "Download CSV",
            frame.to_csv(index=False),
            "querymind-results.csv",
            "text/csv",
            key=f"csv_{index}",
        )
    else:
        st.info("No rows returned.")
        st.caption(f"Completed in {message.get('elapsed', 0):.1f}s")
    st.button(
        "Explain this SQL",
        key=f"explain_{index}",
        on_click=queue,
        args=(f"/explain {sql}", "explain", sql),
    )


def render_message(message: dict, index: int) -> None:
    if message["role"] == "user":
        with st.chat_message("user"):
            text = message["text"]
            if message.get("intent") == "explain" and SQL_START.match(text):
                st.code(text, language="sql")
            else:
                st.markdown(text)
        return
    with st.chat_message("assistant", avatar="🧠"):
        render_assistant(message, index)


INFO = get_info()
if "messages" not in st.session_state:
    st.session_state.messages = []
if "queued" not in st.session_state:
    st.session_state.queued = None

with st.sidebar:
    st.markdown("## QueryMind")
    if INFO.get("error"):
        st.error("API not reachable")
        st.caption(INFO["error"])
    else:
        st.success("API connected")

    provider_options = {}
    if INFO.get("local_available"):
        provider_options["Fine-tuned local"] = "local"
    if INFO.get("api_key_configured"):
        provider_options[f"API · {INFO.get('api_provider', '')}"] = "api"
    if not provider_options:
        provider_options["API model"] = "api"
    labels = list(provider_options)
    default_provider = INFO.get("generate_default", "api")
    default_index = next(
        (index for index, label in enumerate(labels) if provider_options[label] == default_provider),
        0,
    )
    st.markdown(
        '<div class="qm-model-label">SQL generation model</div>',
        unsafe_allow_html=True,
    )
    selected = st.selectbox(
        "SQL generation model",
        labels,
        index=default_index,
        label_visibility="collapsed",
    )
    PROVIDER = provider_options[selected]
    if not INFO.get("api_key_configured"):
        st.caption("Fix and Explain need an API key in `.env`.")

    with st.expander("Fine-tuning & evaluation"):
        render_finetune_info(INFO)

    with st.expander("Database schema"):
        try:
            for table, columns in sorted(get_schema().items()):
                st.markdown(f"**{table}**")
                st.caption(", ".join(columns))
        except requests.RequestException as exc:
            st.caption(f"Schema unavailable: {exc}")

    if st.button("Clear conversation", **BUTTON_STRETCH):
        st.session_state.messages = []
        st.session_state.queued = None
        st.rerun()

st.title("QueryMind")
st.caption("Ask a question, paste SQL to explain, or use `/fix <sql>`.")

if not st.session_state.messages:
    with st.chat_message("assistant", avatar="🧠"):
        st.markdown(
            "Hi! I can turn questions into SQL, explain a query, or help fix one. "
            "Your conversation stays visible here while this session is open."
        )
    columns = st.columns(2)
    for index, example in enumerate(EXAMPLES):
        columns[index % 2].button(
            example,
            key=f"starter_{index}",
            **BUTTON_STRETCH,
            on_click=queue,
            args=(example,),
        )

for index, message in enumerate(st.session_state.messages):
    render_message(message, index)

typed = st.chat_input("Ask a question, paste SQL, or type /fix ...")
job = None
if typed:
    job = parse(typed)
elif st.session_state.queued:
    queued = st.session_state.queued
    job = queued if queued["intent"] else parse(queued["text"])
st.session_state.queued = None

if job:
    user_message = {"role": "user", "text": job["text"], "intent": job["intent"]}
    st.session_state.messages.append(user_message)
    render_message(user_message, len(st.session_state.messages) - 1)
    with st.chat_message("assistant", avatar="🧠"):
        with st.spinner("Working on your request..."):
            reply = run(job, PROVIDER)
        render_assistant(reply, len(st.session_state.messages))
    st.session_state.messages.append({"role": "assistant", **reply})
    st.rerun()