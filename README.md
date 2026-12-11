# QueryMind

SQL assistant on the Chinook demo database: **generate** SQL from a question, **fix** broken SQL, **explain** SQL in plain language.

## Problem / Architecture / Setup / Usage / Results / Limits
_TODO (Person C): fill each section. See DESIGN.md for the architecture._

## Quick start
1. Download Chinook SQLite and save it as `data/demo.db`
2. `cp .env.example .env` and add your free Groq/Gemini key
3. `pip install -r requirements.txt`
4. `uvicorn app.api:app --reload` and `streamlit run ui/streamlit_app.py`
