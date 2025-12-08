"""
Extracts muenninghoff dataset and splits it to three data train/test/validation
"""
import argparse
import json
import random
from pathlib import Path

from datasets import load_dataset


def parse_args():
    parser = argparse.ArgumentParser(
        description="convert Muennighoff/python-bugs to JSONL bug-fix pairs"
    )
    parser.add_argument(
        "--dataset_name",
        type=str,
        default="Muennighoff/python-bugs",
        help="Hugging Face dataset name (default: Muennighoff/python-bugs)",
    )
    parser.add_argument(
        "--split",
        type=str,
        default="train",
        help="Split to load from the HF dataset (default: train)",
    )
    parser.add_argument(
        "-o",
        "--output_dir",
        type=str,
        default="datasets",
        help="Output directory for JSONL files (default: ./datasets)",
    )
    parser.add_argument(
        "--train_ratio",
        type=float,
        default=0.8,
        help="Proportion of data to use for training (default: 0.8)",
    )
    parser.add_argument(
        "--val_ratio",
        type=float,
        default=0.1,
        help="Proportion of data to use for validation (default: 0.1)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for shuffling (default: 42)",
    )
    return parser.parse_args()


def load_muennighoff(dataset_name: str, split: str):
    """
    Load Muennighoff/python-bugs and convert rows to a unified schema.

    HF fields (from dataset card):
      - prompt_code   : buggy code
      - correct_code  : fixed code
      - task          : bug pattern label
      - index         : numeric id
      - full          : diff / context
      - prompt        : natural language prompt / description
    """
    ds = load_dataset(dataset_name, split=split)
    examples = []

    for row in ds:
        buggy = row.get("prompt_code", "")
        fixed = row.get("correct_code", "")

        if not buggy or not fixed:
            continue

        examples.append(
            {
                "input": buggy,
                "target": fixed,
                "source": "muennighoff_python_bugs",
                "task": row.get("task"),
                "index": row.get("index"),
            }
        )

    return examples


def split_dataset(examples, train_ratio: float, val_ratio: float, seed: int):
    if train_ratio + val_ratio >= 1.0:
        raise ValueError("train_ratio + val_ratio must be < 1.0 so that test_ratio > 0.")

    random.Random(seed).shuffle(examples)

    n = len(examples)
    n_train = int(n * train_ratio)
    n_val = int(n * val_ratio)
    # rest goes to test
    n_test = n - n_train - n_val

    train = examples[:n_train]
    val = examples[n_train : n_train + n_val]
    test = examples[n_train + n_val :]

    print(f"Total examples: {n}")
    print(f"Train: {len(train)}")
    print(f"Validation: {len(val)}")
    print(f"Test: {len(test)}")

    return train, val, test


def save_jsonl(examples, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for ex in examples:
            f.write(json.dumps(ex, ensure_ascii=False) + "\n")
    print(f"Saved {len(examples)} examples to {path}")


def main():
    args = parse_args()

    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    all_examples = load_muennighoff(args.dataset_name, args.split)
    print(f"loaded {len(all_examples)} usable bug-fix pairs.")

    print("split into train/val/test")
    train, val, test = split_dataset(
        all_examples, args.train_ratio, args.val_ratio, args.seed
    )

    base_name = "muennighoff_python_bugs"

    train_path = output_dir / f"{base_name}_train.jsonl"
    val_path = output_dir / f"{base_name}_val.jsonl"
    test_path = output_dir / f"{base_name}_test.jsonl"

    save_jsonl(train, train_path)
    save_jsonl(val, val_path)
    save_jsonl(test, test_path)


if __name__ == "__main__":
    main()

