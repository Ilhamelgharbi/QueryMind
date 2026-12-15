# QueryMind

SQL assistant on the Chinook demo database: **generate** SQL from a question, **fix** broken SQL, **explain** SQL in plain language.

## Problem / Architecture / Setup / Usage / Results / Limits
_TODO (Person C): fill each section. See DESIGN.md for the architecture._

## Quick start
1. Download Chinook SQLite and save it as `data/demo.db`
2. `cp .env.example .env` and add your free Groq/Gemini key
3. `pip install -r requirements.txt`
4. Start the API: `python -m uvicorn app.api:app --reload`
5. In a second terminal, start the UI: `streamlit run ui/streamlit_app.py`
6. Open `http://localhost:8501`. The Streamlit UI connects to the API at `http://127.0.0.1:8000` by default; set `API_URL` to override it.
