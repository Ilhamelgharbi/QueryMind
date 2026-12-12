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
LLM_BACKEND = os.getenv("LLM_BACKEND", "local").strip().lower()
BASE_MODEL_NAME = os.getenv("BASE_MODEL_NAME", "google/flan-t5-small")
_adapter_path = Path(
    os.getenv("MODEL_ADAPTER_PATH", "models/querymind-wikisql")
)
MODEL_ADAPTER_PATH = (
    _adapter_path if _adapter_path.is_absolute() else BASE_DIR / _adapter_path
)
MAX_INPUT_TOKENS = 512
MAX_OUTPUT_TOKENS = 128
