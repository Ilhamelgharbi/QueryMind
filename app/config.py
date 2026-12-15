"""All settings in one place. No magic numbers elsewhere. (Owner: A)"""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "demo.db"
ROW_CAP = 100
QUERY_TIMEOUT_SECONDS = 5
MAX_RETRIES = 2
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini")  # groq | gemini
MODEL_NAME = os.getenv("MODEL_NAME", "gemini-3.5-flash-lite")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
