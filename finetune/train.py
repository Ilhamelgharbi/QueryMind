"""Fine-tune a small coder model on Spider with LoRA (loss on the SQL only).

    python -m finetune.train --epochs 3

Good practice built in. Every option is optional and the defaults keep the old behaviour:
  * validation on held-out databases (finetune/data/val.jsonl, created by
    `prepare_spider --val-dbs N`), early stopping, best checkpoint loaded at the end
  * fixed seed, a checkpoint every --save-steps, and --resume after a Colab disconnect
  * run_info.json and training_log.json are saved next to the adapter

A GPU (for example a free Colab one) is strongly recommended.
Quick smoke test on CPU: --max-examples 200 --epochs 1
"""
import argparse
import json
import random
from datetime import datetime, timezone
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


def encode_rows(rows: list[dict], tokenizer, max_length: int):
    """Tokenize rows; examples longer than max_length are skipped, never cut."""
    examples, too_long = [], 0
    for row in rows:
        encoded = build_example_ids(
            tokenizer(row["prompt"], add_special_tokens=False)["input_ids"],
            tokenizer(" " + row["completion"], add_special_tokens=False)["input_ids"],
            tokenizer.eos_token_id,
            max_length,
        )
        if encoded is None:
            too_long += 1
        else:
            examples.append(encoded)
    return examples, too_long


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-file", type=Path, default=Path("finetune/data/train.jsonl"))
    parser.add_argument("--val-file", type=Path, help="default: val.jsonl next to --train-file, if it exists")
    parser.add_argument("--output-dir", type=Path, default=Path("finetune/models/qwen-spider"))
    parser.add_argument("--checkpoint-dir", type=Path, help="default: <output-dir>/checkpoints (use a Drive folder on Colab)")
    parser.add_argument("--base-model", default=DEFAULT_BASE_MODEL)
    parser.add_argument("--epochs", type=float, default=2)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--grad-accum", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=2e-4)
    parser.add_argument("--max-length", type=int, default=1024)
    parser.add_argument("--max-examples", type=int, default=0, help="0 = use all")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--save-steps", type=int, default=200, help="evaluate and checkpoint every N steps")
    parser.add_argument("--patience", type=int, default=3, help="early stopping: evaluations without improvement")
    parser.add_argument("--resume", action="store_true", help="continue from the last checkpoint if there is one")
    args = parser.parse_args()
    if args.epochs <= 0 or args.batch_size <= 0 or args.grad_accum <= 0 or args.save_steps <= 0:
        parser.error("--epochs, --batch-size, --grad-accum and --save-steps must be positive")

    import peft
    import torch
    import transformers
    from peft import LoraConfig, TaskType, get_peft_model
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        EarlyStoppingCallback,
        Trainer,
        TrainingArguments,
        set_seed,
    )
    from transformers.trainer_utils import get_last_checkpoint

    set_seed(args.seed)  # before the model exists, so the LoRA start weights are seeded too

    rows = read_jsonl(args.train_file)
    random.Random(args.seed).shuffle(rows)
    if args.max_examples > 0:
        rows = rows[: args.max_examples]
    val_file = args.val_file or args.train_file.parent / "val.jsonl"
    val_rows = read_jsonl(val_file) if val_file.exists() else []

    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    examples, too_long = encode_rows(rows, tokenizer, args.max_length)
    val_examples, _ = encode_rows(val_rows, tokenizer, args.max_length)
    print(f"{len(examples)} training examples ({too_long} skipped: longer than {args.max_length} tokens)")
    if val_examples:
        print(f"{len(val_examples)} validation examples from held-out databases ({val_file})")
    else:
        print("No validation file: training without validation or early stopping.")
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

    checkpoint_dir = args.checkpoint_dir or args.output_dir / "checkpoints"
    settings = dict(
        output_dir=str(checkpoint_dir),
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch_size,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.learning_rate,
        lr_scheduler_type="cosine",
        logging_steps=20,
        save_total_limit=2,
        bf16=use_bf16,
        fp16=use_cuda and not use_bf16,
        remove_unused_columns=False,
        report_to="none",
        seed=args.seed,
        data_seed=args.seed,
    )
    if val_examples:
        settings.update(
            eval_strategy="steps",
            eval_steps=args.save_steps,
            save_strategy="steps",
            save_steps=args.save_steps,
            per_device_eval_batch_size=4,
            load_best_model_at_end=True,
            metric_for_best_model="eval_loss",
            greater_is_better=False,
        )
    else:
        settings.update(save_strategy="epoch")

    trainer = Trainer(
        model=model,
        args=TrainingArguments(**settings),
        train_dataset=examples,
        eval_dataset=val_examples or None,
        data_collator=collate,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=args.patience)] if val_examples else None,
    )

    resume_from = None
    if args.resume:
        resume_from = get_last_checkpoint(str(checkpoint_dir)) if checkpoint_dir.is_dir() else None
        print(f"Resuming from {resume_from}" if resume_from else "No checkpoint found: starting from scratch.")
    result = trainer.train(resume_from_checkpoint=resume_from)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(args.output_dir))  # the best checkpoint when validation is on
    tokenizer.save_pretrained(str(args.output_dir))
    (args.output_dir / "training_log.json").write_text(
        json.dumps(trainer.state.log_history, indent=1), encoding="utf-8"
    )
    run_info = {
        "base_model": args.base_model,
        "seed": args.seed,
        "epochs_planned": args.epochs,
        "epochs_trained": trainer.state.epoch,
        "batch_size": args.batch_size,
        "grad_accum": args.grad_accum,
        "learning_rate": args.learning_rate,
        "max_length": args.max_length,
        "train_examples": len(examples),
        "val_examples": len(val_examples),
        "skipped_too_long": too_long,
        "best_checkpoint": trainer.state.best_model_checkpoint,
        "best_eval_loss": trainer.state.best_metric,
        "final_train_loss": result.metrics.get("train_loss"),
        "train_runtime_seconds": result.metrics.get("train_runtime"),
        "gpu": torch.cuda.get_device_name(0) if use_cuda else "cpu",
        "versions": {"torch": torch.__version__, "transformers": transformers.__version__, "peft": peft.__version__},
        "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (args.output_dir / "run_info.json").write_text(json.dumps(run_info, indent=2), encoding="utf-8")
    print(f"LoRA adapter saved to {args.output_dir}")
    if trainer.state.best_metric is not None:
        print(f"Best validation loss {trainer.state.best_metric:.4f} at {trainer.state.best_model_checkpoint}")


if __name__ == "__main__":
    main()
