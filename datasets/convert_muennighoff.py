"""
Enhanced conversion script for Muennighoff/python-bugs dataset with validation and commit message extraction
"""
import argparse
import json
import random
import re
from pathlib import Path
from datasets import load_dataset


def parse_args():
    parser = argparse.ArgumentParser(
        description="Convert Muennighoff/python-bugs to JSONL bug-fix pairs with validation"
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


def extract_commit_message(prompt_text: str) -> str:
    """extract the commit message from the <MSG> tag in the prompt field"""

    match = re.search(r'<MSG>\s*(.+?)\s*<DFF>', prompt_text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return ""


def is_valid_example(buggy: str, fixed: str) -> tuple[bool, str]:
    """validate a bug-fix pair"""
    
    # check both are non-empty
    if not buggy or not fixed:
        return (False, "Empty code")
    
    # check they are actually different
    if buggy == fixed:
        return (False, "Identical code")
    
    # check buggy code is syntactically valid (it should be, even with bugs)
    try:
        compile(buggy, '<string>', 'exec')
    except SyntaxError as e:
        return (False, f"Buggy code syntax error: {e}")
    
    # check fixed code is syntactically valid
    try:
        compile(fixed, '<string>', 'exec')
    except SyntaxError as e:
        return (False, f"Fixed code syntax error: {e}")
    
    return (True, "")


def load_muennighoff(dataset_name: str, split: str):
    """load Muennighoff/python-bugs and convert rows to a unified schema"""
    
    print(f"load {dataset_name} (split={split})")
    ds = load_dataset(dataset_name, split=split)
    print(f"loaded {len(ds)} raw examples")
    examples = []
    skipped = {"empty": 0, "identical": 0, "syntax_error": 0, "other": 0}

    for row in ds:
        buggy = row.get("prompt_code", "")
        fixed = row.get("correct_code", "")
        
        # validate
        is_valid, reason = is_valid_example(buggy, fixed)
        
        if not is_valid:
            # categorize skip reason
            if "Empty" in reason:
                skipped["empty"] += 1
            elif "Identical" in reason:
                skipped["identical"] += 1
            elif "syntax error" in reason:
                skipped["syntax_error"] += 1
            else:
                skipped["other"] += 1
            continue
        
        # build example dict
        example = {
            "instruction": f"Fix the following buggy Python code:\n\n```python\n{buggy}\n```",
            "output": fixed,
        }
    
        # get description
        prompt_text = row.get("prompt", "")
        description = extract_commit_message(prompt_text)
        if description:
            example["description"] = description
        
        
        # get bug type
        bug_type = row.get("task", "")
        if bug_type:
            example["bug_type"] = bug_type
        
        examples.append(example)
    
    print(f"kept {len(examples)} valid examples")
    
    if sum(skipped.values()) > 0:
        print(f"\nskipped {sum(skipped.values())} examples:")
        for reason, count in skipped.items():
            if count > 0:
                print(f" - {reason}: {count}")
    
    return examples


def split_dataset(examples, train_ratio: float, val_ratio: float, seed: int):
    """split examples into train/val/test sets."""
    if train_ratio + val_ratio >= 1.0:
        raise ValueError("train_ratio + val_ratio must be < 1.0 so that test_ratio > 0.")

    random.Random(seed).shuffle(examples)

    n = len(examples)
    n_train = int(n * train_ratio)
    n_val = int(n * val_ratio)

    train = examples[:n_train]
    val = examples[n_train : n_train + n_val]
    test = examples[n_train + n_val :]

    print(f"\nDataset split:")
    print(f"- Total: {n}")
    print(f"- Train: {len(train)} ({len(train)/n*100:.1f}%)")
    print(f"- Val: {len(val)} ({len(val)/n*100:.1f}%)")
    print(f"- Test: {len(test)} ({len(test)/n*100:.1f}%)")

    return train, val, test


def save_jsonl(examples, path: Path):
    """save examples to JSONL format."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for ex in examples:
            f.write(json.dumps(ex, ensure_ascii=False) + "\n")
    print(f"saved {len(examples)} examples to {path}")


def preview_examples(examples, n=3):
    """print a few examples for inspection."""
    print(f"\n{'='*80}")
    print(f"PREVIEW: First {n} examples")
    print(f"{'='*80}")
    
    for i, ex in enumerate(examples[:n]):
        print(f"\nExample {i+1}:")
        print(f"{'─'*80}")
        
        for key, value in ex.items():
            if key in ["instruction", "output"]:
                display_value = value[:150] + "..." if len(value) > 150 else value
                print(f"{key}:\n{display_value}")
            else:
                print(f"{key}: {value}")
        print()


def main():
    args = parse_args()

    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    # load
    all_examples = load_muennighoff(
        "Muennighoff/python-bugs",
        args.split
    )
    print(f"Loaded {len(all_examples)} usable bug-fix pairs.")
    if len(all_examples) == 0:
        print("ERROR: No valid examples found!")
        return

    preview_examples(all_examples, n=2)

    train, val, test = split_dataset(
        all_examples, args.train_ratio, args.val_ratio, args.seed
    )

    base_name = "muennighoff_python_bugs"
    train_path = output_dir / f"{base_name}_train1.jsonl"
    val_path = output_dir / f"{base_name}_val1.jsonl"
    test_path = output_dir / f"{base_name}_test1.jsonl"

    save_jsonl(train, train_path)
    save_jsonl(val, val_path)
    save_jsonl(test, test_path)
    
if __name__ == "__main__":
    main()
