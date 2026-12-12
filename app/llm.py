"""Local inference using the fine-tuned LoRA adapter."""
import threading

from app import config

_model_state = None
_model_lock = threading.Lock()


def _load_model():
    if not config.MODEL_ADAPTER_PATH.is_dir():
        raise FileNotFoundError(
            f"Fine-tuned model not found at {config.MODEL_ADAPTER_PATH}. "
            "Run `python -m training.prepare_wikisql` and "
            "`python -m training.train` first."
        )

    try:
        import torch
        from peft import PeftModel
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    except ImportError as exc:
        raise RuntimeError(
            "Local model dependencies are missing. Install them with "
            "`python -m pip install -r requirements-ml.txt`."
        ) from exc

    tokenizer = AutoTokenizer.from_pretrained(
        config.BASE_MODEL_NAME, local_files_only=True
    )
    base_model = AutoModelForSeq2SeqLM.from_pretrained(
        config.BASE_MODEL_NAME, local_files_only=True
    )
    model = PeftModel.from_pretrained(
        base_model, config.MODEL_ADAPTER_PATH, local_files_only=True
    )
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)
    model.eval()
    return torch, tokenizer, model, device


def _get_model():
    global _model_state
    if _model_state is None:
        with _model_lock:
            if _model_state is None:
                _model_state = _load_model()
    return _model_state


def complete(prompt: str) -> str:
    """Generate text with the locally cached base model and trained adapter."""
    if config.LLM_BACKEND != "local":
        raise ValueError(f"Unsupported LLM_BACKEND: {config.LLM_BACKEND!r}")

    torch, tokenizer, model, device = _get_model()
    encoded = tokenizer(
        prompt,
        return_tensors="pt",
        truncation=True,
        max_length=config.MAX_INPUT_TOKENS,
    )
    encoded = {name: value.to(device) for name, value in encoded.items()}
    with torch.inference_mode():
        generated = model.generate(
            **encoded,
            max_new_tokens=config.MAX_OUTPUT_TOKENS,
            do_sample=False,
        )
    return tokenizer.decode(generated[0], skip_special_tokens=True).strip()
