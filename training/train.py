"""Fine-tune a small text-to-SQL model with LoRA."""
import argparse
import json
import re
from pathlib import Path

from app import prompts
from app.config import BASE_MODEL_NAME, MODEL_ADAPTER_PATH


def read_jsonl(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8") as source:
        examples = [json.loads(line) for line in source if line.strip()]
    for index, example in enumerate(examples):
        for field in ("question", "schema", "sql"):
            if not isinstance(example.get(field), str) or not example[field].strip():
                raise ValueError(f"{path}: example {index} has no valid {field!r}")
    return examples


def _tokenize_dataset(dataset, tokenizer):
    def tokenize(batch):
        inputs = [
            prompts.GENERATE_TEMPLATE.format(schema=schema, question=question)
            for schema, question in zip(batch["schema"], batch["question"])
        ]
        encoded = tokenizer(
            inputs,
            max_length=512,
            truncation=True,
        )
        targets = tokenizer(
            text_target=batch["sql"],
            max_length=128,
            truncation=True,
        )
        encoded["labels"] = targets["input_ids"]
        return encoded

    return dataset.map(
        tokenize,
        batched=True,
        remove_columns=dataset.column_names,
    )


def _normalized_sql(sql: str) -> str:
    parts = re.split(r"('(?:''|[^'])*'|\"(?:\"\"|[^\"])*\")", sql.strip().rstrip(";"))
    return " ".join(
        part if part.startswith(("'", '"')) else " ".join(part.casefold().split())
        for part in parts
    ).strip()


def _validation_exact_match(model, tokenizer, examples, batch_size: int = 8) -> float:
    import torch

    device = next(model.parameters()).device
    correct = 0
    model.eval()
    with torch.inference_mode():
        for start in range(0, len(examples), batch_size):
            batch = examples[start : start + batch_size]
            prompts_batch = [
                prompts.GENERATE_TEMPLATE.format(
                    schema=example["schema"], question=example["question"]
                )
                for example in batch
            ]
            encoded = tokenizer(
                prompts_batch,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=512,
            )
            encoded = {name: value.to(device) for name, value in encoded.items()}
            predictions = model.generate(
                **encoded, max_new_tokens=128, do_sample=False
            )
            decoded = tokenizer.batch_decode(predictions, skip_special_tokens=True)
            correct += sum(
                _normalized_sql(prediction) == _normalized_sql(example["sql"])
                for prediction, example in zip(decoded, batch)
            )
    return correct / len(examples)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-file", type=Path, default=Path("data/wikisql/train.jsonl"))
    parser.add_argument(
        "--validation-file", type=Path, default=Path("data/wikisql/validation.jsonl")
    )
    parser.add_argument("--output-dir", type=Path, default=MODEL_ADAPTER_PATH)
    parser.add_argument("--base-model", default=BASE_MODEL_NAME)
    parser.add_argument("--epochs", type=float, default=1)
    parser.add_argument("--batch-size", type=int, default=4)
    args = parser.parse_args()
    if args.epochs <= 0 or args.batch_size <= 0:
        parser.error("--epochs and --batch-size must be positive")

    train_examples = read_jsonl(args.train_file)
    validation_examples = read_jsonl(args.validation_file)
    if not train_examples or not validation_examples:
        parser.error("training and validation files must both contain examples")

    try:
        from datasets import Dataset
        from peft import LoraConfig, TaskType, get_peft_model
        from transformers import (
            AutoModelForSeq2SeqLM,
            AutoTokenizer,
            DataCollatorForSeq2Seq,
            Trainer,
            TrainingArguments,
        )
    except ImportError as exc:
        raise RuntimeError(
            "Install the ML dependencies with "
            "`python -m pip install -r requirements-ml.txt`."
        ) from exc

    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    base_model = AutoModelForSeq2SeqLM.from_pretrained(args.base_model)
    model = get_peft_model(
        base_model,
        LoraConfig(
            task_type=TaskType.SEQ_2_SEQ_LM,
            r=8,
            lora_alpha=16,
            lora_dropout=0.1,
            target_modules=["q", "v"],
        ),
    )

    train_dataset = _tokenize_dataset(
        Dataset.from_list(train_examples), tokenizer
    )
    validation_dataset = _tokenize_dataset(
        Dataset.from_list(validation_examples), tokenizer
    )
    training_args = TrainingArguments(
        output_dir=str(args.output_dir),
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size,
        learning_rate=5e-4,
        eval_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        greater_is_better=False,
        save_total_limit=2,
        report_to="none",
    )
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        eval_dataset=validation_dataset,
        data_collator=DataCollatorForSeq2Seq(tokenizer, model=model),
    )
    trainer.train()
    trainer.save_model(str(args.output_dir))
    tokenizer.save_pretrained(args.output_dir)
    exact_match = _validation_exact_match(
        trainer.model, tokenizer, validation_examples
    )
    print(f"Validation exact match: {exact_match:.1%}")
    print(f"Fine-tuned LoRA adapter saved to {args.output_dir}")


if __name__ == "__main__":
    main()
