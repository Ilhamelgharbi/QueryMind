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

# Fine-tuned local model (optional). Chinook stays the database.
# GENERATE_PROVIDER decides who writes SQL in /generate: "local" = fine-tuned model,
# anything else = the API provider (LLM_PROVIDER). /fix and /explain always use the API.
GENERATE_PROVIDER = os.getenv("GENERATE_PROVIDER", LLM_PROVIDER)
_base_model = os.getenv("LOCAL_BASE_MODEL", "Qwen/Qwen2.5-Coder-0.5B-Instruct")
# A folder inside the project (offline copy of the base model) wins over the Hub id.
LOCAL_BASE_MODEL = str(BASE_DIR / _base_model) if (BASE_DIR / _base_model).is_dir() else _base_model
_adapter_path = Path(os.getenv("LOCAL_ADAPTER_PATH", "finetune/models/qwen-spider"))
LOCAL_ADAPTER_PATH = _adapter_path if _adapter_path.is_absolute() else BASE_DIR / _adapter_path
LOCAL_MAX_NEW_TOKENS = 200
