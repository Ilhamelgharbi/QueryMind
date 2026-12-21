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

# --------------------------------------------------------------------------
# Style : thème bleu, contraste élevé.
# Règle d'or : chaque fond a une couleur de texte explicite (jamais héritée).
# --------------------------------------------------------------------------
st.markdown(
    """
    <style>
    :root {
        --navy-900: #0f2038;
        --navy-800: #16304f;
        --navy-700: #1e3f66;
        --blue-600: #1d4ed8;
        --blue-700: #1e40af;
        --blue-100: #dbeafe;
        --blue-50:  #eff6ff;
        --page-bg:  #f3f6fb;
        --card-bg:  #ffffff;
        --border:   #c9d6e8;
        --text:     #1b2a41;
        --text-soft:#475569;
        --on-dark:  #f1f5f9;
    }

    /* ---------- Page ---------- */
    .stApp { background: var(--page-bg); color: var(--text); }
    .block-container { max-width: 1200px; padding: 2rem 1.5rem 5rem; }
    header[data-testid="stHeader"] { background: transparent; }

    .stApp h1, .stApp h2, .stApp h3, .stApp h4 { color: var(--navy-900); }
    .stApp h1 { font-weight: 750; letter-spacing: -0.02em; }
    .main p, .main li, .main span, .main label { color: var(--text); }
    [data-testid="stCaptionContainer"],
    [data-testid="stCaptionContainer"] * { color: var(--text-soft) !important; }

    /* ---------- Messages du chat ---------- */
    [data-testid="stChatMessage"] {
        background: var(--card-bg);
        border: 1px solid var(--border);
        border-left: 5px solid var(--blue-600);
        border-radius: 12px;
        padding: 1rem 1.2rem;
        margin: 0.6rem 0;
        box-shadow: 0 2px 8px rgba(15, 32, 56, 0.06);
    }
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
        background: var(--blue-50);
        border-left-color: var(--navy-700);
    }
    [data-testid="stChatMessage"] p,
    [data-testid="stChatMessage"] li,
    [data-testid="stChatMessage"] strong,
    [data-testid="stChatMessage"] span { color: var(--text); }

    /* ---------- Blocs de code SQL ---------- */
    [data-testid="stCode"], [data-testid="stCode"] pre, .stCodeBlock pre {
        background: #0f2038 !important;
        border-radius: 10px;
    }
    [data-testid="stCode"] code, .stCodeBlock code,
    [data-testid="stCode"] code span, .stCodeBlock code span {
        color: #e2e8f0 !important;
        font-size: 0.92rem;
    }

    /* ---------- Zone de saisie ---------- */
    [data-testid="stBottom"] > div { background: var(--page-bg); }
    [data-testid="stChatInput"] {
        background: #ffffff;
        border: 2px solid #94a9c6;
        border-radius: 12px;
    }
    [data-testid="stChatInput"]:focus-within {
        border-color: var(--blue-600);
        box-shadow: 0 0 0 3px rgba(29, 78, 216, 0.18);
    }
    [data-testid="stChatInput"] textarea {
        background: #ffffff !important;
        color: var(--text) !important;
        -webkit-text-fill-color: var(--text) !important;
    }
    [data-testid="stChatInput"] textarea::placeholder {
        color: #64748b !important;
        -webkit-text-fill-color: #64748b !important;
        opacity: 1;
    }

    /* ---------- Boutons ---------- */
    div[data-testid="stButton"] > button,
    div[data-testid="stDownloadButton"] > button {
        background: #ffffff;
        border: 1px solid #94a9c6;
        border-radius: 10px;
        color: var(--navy-900) !important;
        font-weight: 600;
        min-height: 2.7rem;
        text-align: left;
        white-space: normal;
    }
    div[data-testid="stButton"] > button p,
    div[data-testid="stDownloadButton"] > button p { color: var(--navy-900) !important; }
    div[data-testid="stButton"] > button:hover,
    div[data-testid="stDownloadButton"] > button:hover {
        background: var(--blue-100);
        border-color: var(--blue-600);
    }
    div[data-testid="stButton"] > button:focus-visible {
        outline: 3px solid #60a5fa;
        outline-offset: 2px;
    }

    /* ---------- Tableaux, métriques, alertes (zone principale) ---------- */
    [data-testid="stDataFrame"] {
        border: 1px solid var(--border);
        border-radius: 10px;
        overflow: hidden;
        background: #ffffff;
    }
    [data-testid="stAlert"] { border-radius: 10px; }
    [data-testid="stAlert"] p, [data-testid="stAlert"] span,
    [data-testid="stAlert"] div { color: var(--text) !important; }

    /* ---------- Sidebar (fond bleu marine) ---------- */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, var(--navy-900) 0%, var(--navy-800) 100%);
        border-right: 1px solid #0b1728;
    }
    [data-testid="stSidebar"] > div:first-child { padding-top: 1.5rem; }
    [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3, [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] li, [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] strong { color: var(--on-dark) !important; }
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"],
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] * {
        color: #cbd5e1 !important;
    }

    /* Expanders */
    [data-testid="stSidebar"] [data-testid="stExpander"] {
        background: rgba(255, 255, 255, 0.06);
        border: 1px solid rgba(255, 255, 255, 0.18);
        border-radius: 10px;
    }
    [data-testid="stSidebar"] [data-testid="stExpander"] summary,
    [data-testid="stSidebar"] [data-testid="stExpander"] summary * {
        color: var(--on-dark) !important;
        font-weight: 650;
    }

    /* Métriques */
    [data-testid="stSidebar"] [data-testid="stMetric"] {
        background: rgba(255, 255, 255, 0.08);
        border: 1px solid rgba(255, 255, 255, 0.2);
        border-radius: 10px;
        padding: 0.6rem 0.8rem;
    }
    [data-testid="stSidebar"] [data-testid="stMetricLabel"] *,
    [data-testid="stSidebar"] [data-testid="stMetricValue"] * { color: #ffffff !important; }

    /* Alertes (succès / erreur / info) : fond clair + texte foncé */
    [data-testid="stSidebar"] [data-testid="stAlert"] { background: #eaf1fb; }
    [data-testid="stSidebar"] [data-testid="stAlert"] *,
    [data-testid="stSidebar"] [data-testid="stAlert"] p { color: #0f2038 !important; }

    /* Selectbox : champ blanc, texte foncé */
    [data-testid="stSidebar"] [data-baseweb="select"] > div {
        background: #ffffff;
        border: 2px solid #94a9c6;
        border-radius: 10px;
        min-height: 2.7rem;
    }
    [data-testid="stSidebar"] [data-baseweb="select"] *,
    [data-testid="stSidebar"] [data-baseweb="select"] svg {
        color: var(--navy-900) !important;
        fill: var(--navy-900) !important;
    }
    /* Liste déroulante (rendue hors de la sidebar) */
    [data-baseweb="popover"] ul, [data-baseweb="popover"] li,
    [data-baseweb="menu"], [data-baseweb="menu"] li {
        background: #ffffff !important;
        color: var(--navy-900) !important;
    }
    [data-baseweb="popover"] li:hover { background: var(--blue-100) !important; }

    /* Boutons dans la sidebar */
    [data-testid="stSidebar"] div[data-testid="stButton"] > button {
        background: #ffffff;
        border-color: #94a9c6;
    }
    [data-testid="stSidebar"] div[data-testid="stButton"] > button:hover {
        background: var(--blue-100);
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
    st.markdown("## 🧠 QueryMind")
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
        (i for i, label in enumerate(labels) if provider_options[label] == default_provider),
        0,
    )
    st.markdown("**SQL generation model**")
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