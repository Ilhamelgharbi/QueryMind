"""LLM client behind one function so the provider can be swapped. (Owner: B)"""
import threading
from typing import Any

import httpx

from app import config

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GEMINI_API_URL_TEMPLATE = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)
REQUEST_TIMEOUT_SECONDS = 30.0


def complete(prompt: str, provider: str | None = None) -> str:
    """Send the prompt to the free LLM API (or the local tuned model) and return the text."""
    provider = (provider or config.LLM_PROVIDER).strip().lower()
    if provider == "local":
        return _complete_local(prompt)
    model = config.MODEL_NAME.strip()
    api_key = config.LLM_API_KEY.strip()

    if not api_key or api_key == "your_key_here":
        raise ValueError(
            "LLM_API_KEY is missing. Set a valid Groq or Gemini API key in .env."
        )

    if provider == "groq":
        return _complete_groq(prompt, model=model, api_key=api_key)
    if provider == "gemini":
        return _complete_gemini(prompt, model=model, api_key=api_key)

    raise ValueError(
        f"Unsupported LLM_PROVIDER: {config.LLM_PROVIDER!r}. Expected 'groq' or 'gemini'."
    )


def _post_json(
    url: str, headers: dict[str, str], payload: dict[str, Any], provider_label: str
) -> dict[str, Any]:
    """POST JSON payload and return decoded response dict."""
    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(
            f"{provider_label} API error ({exc.response.status_code}): {exc.response.text}"
        ) from exc
    except httpx.HTTPError as exc:
        raise RuntimeError(f"{provider_label} API request failed: {exc}") from exc


def _complete_groq(prompt: str, model: str, api_key: str) -> str:
    data = _post_json(
        url=GROQ_API_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        payload={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.0,
        },
        provider_label="Groq",
    )
    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"Unexpected Groq API response format: {data}") from exc


def _complete_gemini(prompt: str, model: str, api_key: str) -> str:
    data = _post_json(
        url=GEMINI_API_URL_TEMPLATE.format(model=model),
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        },
        payload={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.0},
        },
        provider_label="Gemini",
    )
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"Unexpected Gemini API response format: {data}") from exc


_local_state = None
_local_lock = threading.Lock()


def _load_local_model():
    """Load the base model + fine-tuned LoRA adapter once (merged for faster inference)."""
    if not config.LOCAL_ADAPTER_PATH.is_dir():
        raise FileNotFoundError(
            f"Fine-tuned adapter not found at {config.LOCAL_ADAPTER_PATH}. "
            "            "Train it with the Colab notebook in finetune/ and unzip it there.""
        )
    try:
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as exc:
        raise RuntimeError(
            "Local model dependencies are missing. Run `pip install -r finetune/requirements.txt`."
        ) from exc

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(config.LOCAL_ADAPTER_PATH)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(
        config.LOCAL_BASE_MODEL,
        torch_dtype=torch.float16 if device == "cuda" else torch.float32,
    )
    model = PeftModel.from_pretrained(model, config.LOCAL_ADAPTER_PATH).merge_and_unload()
    return torch, tokenizer, model.to(device).eval(), device


def _complete_local(prompt: str) -> str:
    """Generate one SQL statement with the fine-tuned model (prompt must be the training format)."""
    global _local_state
    if _local_state is None:
        with _local_lock:
            if _local_state is None:
                _local_state = _load_local_model()
    torch, tokenizer, model, device = _local_state

    from finetune.common import extract_sql  # same cleanup used when the model was evaluated

    encoded = tokenizer(prompt, return_tensors="pt", add_special_tokens=False).to(device)
    with torch.inference_mode():
        output = model.generate(
            **encoded,
            max_new_tokens=config.LOCAL_MAX_NEW_TOKENS,
            do_sample=False,
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
        )
    text = tokenizer.decode(output[0][encoded["input_ids"].shape[1]:], skip_special_tokens=True)
    return extract_sql(text)
