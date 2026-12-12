"""LLM client behind one function so the provider can be swapped. (Owner: B)"""
from typing import Any

import httpx

from app import config

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GEMINI_API_URL_TEMPLATE = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)
REQUEST_TIMEOUT_SECONDS = 30.0


def complete(prompt: str) -> str:
    """Send the prompt to the free LLM API and return the text."""
    provider = config.LLM_PROVIDER.strip().lower()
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
