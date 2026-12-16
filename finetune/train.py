"""Fine-tune a small coder model on Spider with LoRA (loss on the SQL only).

    python -m finetune.train --epochs 2

A GPU (for example a free Colab one) is strongly recommended.
For a quick smoke test on CPU: --max-examples 200 --epochs 1
"""
import argparse
import json
import random
from pathlib import Path

from finetune.common import DEFAULT_BASE_MODEL


def build_example_ids(prompt_ids, completion_ids, eos_id, max_length):
    """Return input_ids + labels with the prompt masked, or None if too long."""
    ids = prompt_ids + completion_ids + [eos_id]
    if len(ids) > max_length:
        return None
    labels = [-100] * len(prompt_ids) + completion_ids + [eos_id]
    return {"input_ids": ids, "labels": labels}


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as source:
        rows = [json.loads(line) for line in source if line.strip()]
    for index, row in enumerate(rows):
        for field in ("prompt", "completion"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise ValueError(f"{path}: row {index} has no valid {field!r}")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-file", type=Path, default=Path("finetune/data/train.jsonl"))
    parser.add_argument("--output-dir", type=Path, default=Path("finetune/models/qwen-spider"))
    parser.add_argument("--base-model", default=DEFAULT_BASE_MODEL)
    parser.add_argument("--epochs", type=float, default=2)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--grad-accum", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=2e-4)
    parser.add_argument("--max-length", type=int, default=1024)
    parser.add_argument("--max-examples", type=int, default=0, help="0 = use all")
    args = parser.parse_args()
    if args.epochs <= 0 or args.batch_size <= 0 or args.grad_accum <= 0:
        parser.error("--epochs, --batch-size and --grad-accum must be positive")

    import torch
    from peft import LoraConfig, TaskType, get_peft_model
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        Trainer,
        TrainingArguments,
    )

    rows = read_jsonl(args.train_file)
    random.Random(42).shuffle(rows)
    if args.max_examples > 0:
        rows = rows[: args.max_examples]

    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    examples, too_long = [], 0
    for row in rows:
        encoded = build_example_ids(
            tokenizer(row["prompt"], add_special_tokens=False)["input_ids"],
            tokenizer(" " + row["completion"], add_special_tokens=False)["input_ids"],
            tokenizer.eos_token_id,
            args.max_length,
        )
        if encoded is None:
            too_long += 1
        else:
            examples.append(encoded)
    print(f"{len(examples)} training examples ({too_long} skipped: longer than {args.max_length} tokens)")
    if not examples:
        raise ValueError("No training examples left after length filtering.")

    def collate(batch):
        longest = max(len(item["input_ids"]) for item in batch)
        pad = tokenizer.pad_token_id
        return {
            "input_ids": torch.tensor(
                [item["input_ids"] + [pad] * (longest - len(item["input_ids"])) for item in batch]
            ),
            "attention_mask": torch.tensor(
                [[1] * len(item["input_ids"]) + [0] * (longest - len(item["input_ids"])) for item in batch]
            ),
            "labels": torch.tensor(
                [item["labels"] + [-100] * (longest - len(item["labels"])) for item in batch]
            ),
        }

    use_cuda = torch.cuda.is_available()
    use_bf16 = use_cuda and torch.cuda.is_bf16_supported()
    model = AutoModelForCausalLM.from_pretrained(
        args.base_model, torch_dtype=torch.bfloat16 if use_bf16 else torch.float32
    )
    model = get_peft_model(
        model,
        LoraConfig(
            task_type=TaskType.CAUSAL_LM,
            r=16,
            lora_alpha=32,
            lora_dropout=0.05,
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        ),
    )
    model.print_trainable_parameters()

    trainer = Trainer(
        model=model,
        args=TrainingArguments(
            output_dir=str(args.output_dir / "checkpoints"),
            num_train_epochs=args.epochs,
            per_device_train_batch_size=args.batch_size,
            gradient_accumulation_steps=args.grad_accum,
            learning_rate=args.learning_rate,
            # # warmup_ratio=0.03,
            lr_scheduler_type="cosine",
            logging_steps=20,
            save_strategy="epoch",
            save_total_limit=1,
            bf16=use_bf16,
            fp16=use_cuda and not use_bf16,
            remove_unused_columns=False,
            report_to="none",
        ),
        train_dataset=examples,
        data_collator=collate,
    )
    trainer.train()
    model.save_pretrained(str(args.output_dir))
    tokenizer.save_pretrained(str(args.output_dir))
    print(f"LoRA adapter saved to {args.output_dir}")


if __name__ == "__main__":
    main()
