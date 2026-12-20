"""Execution accuracy on unseen Spider dev databases and on Chinook.

Run from the repository root. Compare the base model with the tuned adapter:

    python -m finetune.evaluate --adapter none --spider-dir data/spider
    python -m finetune.evaluate --adapter finetune/models/qwen-spider --spider-dir data/spider
"""
import argparse
import json
import random
from pathlib import Path

from finetune.common import (
    DEFAULT_BASE_MODEL,
    build_prompt,
    evaluate_cases,
    extract_sql,
    schema_text,
    spider_schema,
)


def spider_dev_cases(spider_dir: Path, limit: int) -> list[dict]:
    tables = json.loads((spider_dir / "tables.json").read_text(encoding="utf-8"))
    schemas = {entry["db_id"]: schema_text(spider_schema(entry)) for entry in tables}
    dev = json.loads((spider_dir / "dev.json").read_text(encoding="utf-8"))
    if limit > 0:
        random.Random(42).shuffle(dev)
        dev = dev[:limit]
    return [
        {
            "question": item["question"],
            "gold_sql": item["query"],
            "db_path": spider_dir / "database" / item["db_id"] / f"{item['db_id']}.sqlite",
            "group": "spider-dev",
            "prompt": build_prompt(schemas[item["db_id"]], item["question"]),
        }
        for item in dev
    ]


def chinook_cases() -> list[dict]:
    from app import config, db  # same schema text the app builds

    schema = schema_text(db.get_schema())
    eval_path = Path(__file__).resolve().parent.parent / "eval" / "eval_set.json"
    cases = json.loads(eval_path.read_text(encoding="utf-8"))
    return [
        {
            "question": case["question"],
            "gold_sql": case["gold_sql"],
            "db_path": config.DB_PATH,
            "group": case.get("difficulty", "unspecified"),
            "prompt": build_prompt(schema, case["question"]),
        }
        for case in cases
    ]


def resolve_prompt_format(adapter: str, requested: str) -> str:
    """auto = the base model gets the chat template it was built for; the tuned adapter gets its training format."""
    if requested != "auto":
        return requested
    return "chat" if adapter.lower() == "none" else "raw"


def format_prompts(tokenizer, prompts: list[str], prompt_format: str) -> list[str]:
    if prompt_format == "raw":
        return prompts
    return [
        tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True
        )
        for prompt in prompts
    ]


def load_model(base_model: str, adapter: str):
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(base_model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "left"
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = AutoModelForCausalLM.from_pretrained(
        base_model, torch_dtype=torch.float16 if device == "cuda" else torch.float32
    )
    if adapter.lower() != "none":
        model = PeftModel.from_pretrained(model, adapter)
    return tokenizer, model.to(device).eval(), device


def generate_sql(tokenizer, model, device, prompts: list[str], batch_size: int, max_new_tokens: int = 200) -> list[str]:
    import torch

    answers = []
    for start in range(0, len(prompts), batch_size):
        encoded = tokenizer(
            prompts[start : start + batch_size],
            return_tensors="pt",
            padding=True,
            add_special_tokens=False,
        ).to(device)
        with torch.inference_mode():
            output = model.generate(
                **encoded,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                pad_token_id=tokenizer.pad_token_id,
                eos_token_id=tokenizer.eos_token_id,
            )
        prompt_length = encoded["input_ids"].shape[1]
        for row in output:
            answers.append(
                extract_sql(tokenizer.decode(row[prompt_length:], skip_special_tokens=True))
            )
        print(f"  generated {len(answers)}/{len(prompts)}", flush=True)
    return answers


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", default="none", help='path to the LoRA adapter, or "none" for the base model')
    parser.add_argument("--base-model", default=DEFAULT_BASE_MODEL)
    parser.add_argument("--spider-dir", type=Path)
    parser.add_argument("--target", choices=["spider-dev", "chinook", "both"], default="both")
    parser.add_argument("--max-dev", type=int, default=0, help="0 = all dev questions")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument(
        "--prompt-format", choices=["auto", "raw", "chat"], default="auto",
        help="auto: chat template for the base model, training format for an adapter",
    )
    parser.add_argument("--save", type=Path, help="write the full results (with predictions) as JSON")
    args = parser.parse_args()
    if args.target in ("spider-dev", "both") and not args.spider_dir:
        parser.error("--spider-dir is required for the Spider dev evaluation")

    tokenizer, model, device = load_model(args.base_model, args.adapter)
    label = "base model" if args.adapter.lower() == "none" else f"adapter {args.adapter}"
    prompt_format = resolve_prompt_format(args.adapter, args.prompt_format)
    max_new_tokens = 400 if prompt_format == "chat" else 200
    print(f"Prompt format: {prompt_format}")
    results = {
        "_meta": {
            "adapter": args.adapter,
            "base_model": args.base_model,
            "prompt_format": prompt_format,
            "max_dev": args.max_dev,
        }
    }
    for name in ("spider-dev", "chinook"):
        if args.target not in (name, "both"):
            continue
        cases = spider_dev_cases(args.spider_dir, args.max_dev) if name == "spider-dev" else chinook_cases()
        print(f"[{name}] generating SQL for {len(cases)} questions ({label})")
        predictions = generate_sql(
            tokenizer, model, device,
            format_prompts(tokenizer, [case["prompt"] for case in cases], prompt_format),
            args.batch_size, max_new_tokens,
        )
        summary = evaluate_cases(cases, predictions)
        results[name] = summary
        print(
            f"[{name}] execution accuracy {summary['correct']}/{summary['total']} "
            f"({summary['execution_accuracy']:.1%}), valid SQL {summary['valid_sql_rate']:.1%}"
        )
        for group, (ok, total) in summary["by_group"].items():
            if len(summary["by_group"]) > 1:
                print(f"    {group}: {ok}/{total} ({ok / total:.1%})")

    if args.save:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        args.save.write_text(json.dumps(results, indent=2, default=list), encoding="utf-8")
        print(f"Saved results to {args.save}")


if __name__ == "__main__":
    main()
