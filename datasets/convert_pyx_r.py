import json
import re
import os
import random
from datasets import load_dataset
import argparse


out_dir = "generated_datas"
os.makedirs(out_dir, exist_ok=True)

def save_jsonl(filename, data, label):
    path = os.path.join(out_dir, filename)
    with open(path, "w", encoding="utf-8") as f:
        for item in data:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"Saved {label} set: {path}")

def extract_buggy_code(fault_text):
    """extract code from ### Buggy Solution section"""
    pattern = r"### Buggy Solution\s*```python\s*(.*?)\s*```"
    match = re.search(pattern, fault_text, re.DOTALL)
    return match.group(1).strip() if match else None

def extract_root_cause(response_text):
    """extract the root cause analysis from response"""
    pattern = r"### Root Cause Analysis\s*(.*?)\s*###"
    match = re.search(pattern, response_text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return None

def extract_bug_fix_explanation(response_text):
    """extract the bug fixing explanation from response"""
    pattern = r"### Bug Fixing\s*(.*?)\s*\[/MONOLOGUE\]"
    match = re.search(pattern, response_text, re.DOTALL)
    if match:
        explanation = match.group(1).strip()
        explanation = re.sub(r"```python.*?```", "", explanation, flags=re.DOTALL)
        return explanation.strip()
    return None

def extract_fixed_code(response_text):
    """extract code from [Refined] section"""
    pattern = r"\[Refined\]\s*```python\s*(.*?)\s*```\s*\[/Refined\]"
    match = re.search(pattern, response_text, re.DOTALL)
    return match.group(1).strip() if match else None

def convert_dataset(include_explanations=True):
    dataset = load_dataset("semcoder/PyX-R")

    print("extracting and converting examples")
    converted = []
    total_examples = len(dataset['train'])
    skipped = 0

    for i, example in enumerate(dataset['train']):
        buggy = extract_buggy_code(example['fault'])
        fixed = extract_fixed_code(example['response'])

        if not buggy or not fixed:
            skipped += 1
            continue

        if include_explanations:
            root_cause = extract_root_cause(example['response'])
            bug_fix_explanation = extract_bug_fix_explanation(example['response'])
            
            instruction = f"Analyze and fix the following buggy Python code:\n\n```python\n{buggy}\n```"
            
            output_parts = []
            
            if root_cause:
                output_parts.append(f"Bug Analysis:\n{root_cause}")
            
            if bug_fix_explanation:
                output_parts.append(f"\nSolution:\n{bug_fix_explanation}")
            
            output_parts.append(f"\nFixed Code:\n```python\n{fixed}\n```")
            
            output = "\n".join(output_parts)
            
            converted.append({
                "instruction": instruction,
                "output": output
            })
        else:
            converted.append({
                "input": buggy,
                "target": fixed
            })

        if (i + 1) % 1000 == 0:
            print(f"Processed {i + 1}/{total_examples} examples")

    if not converted:
        print("Error: No examples were successfully converted!")
        return

    print(f"\n converted: {len(converted)}/{total_examples} examples ({len(converted)/total_examples*100:.1f}%)")
    print(f"skipped: {skipped} examples (missing buggy or fixed code)")

    # shuffle data for random distribution
    random.seed(42)  # set seed for reproducibility
    random.shuffle(converted)

    # split sizes (80-10-10)
    total = len(converted)
    train_size = int(total * 0.8)
    val_size = int(total * 0.1)

    # split data
    train_data = converted[:train_size]
    val_data = converted[train_size:train_size + val_size]
    test_data = converted[train_size + val_size:]

    # save with different filenames based on format
    prefix = "pyx_r_explained" if include_explanations else "pyx_r_code_only"

    save_jsonl("pyx_r_train.jsonl", train_data, "train")
    save_jsonl("pyx_r_val.jsonl",   val_data,   "validation")
    save_jsonl("pyx_r_test.jsonl",  test_data,  "test")

    # Print statistics
    print("\n" + "=" * 60)
    print("DATASET STATISTICS")
    print("=" * 60)
    print(f"Total examples: {total}")
    print(f"Train: {len(train_data)} ({len(train_data)/total*100:.1f}%)")
    print(f"Validation: {len(val_data)} ({len(val_data)/total*100:.1f}%)")
    print(f"Test: {len(test_data)} ({len(test_data)/total*100:.1f}%)")
    print("=" * 60)

    print("\nEXAMPLE OUTPUT:")
    print("=" * 60)
    if include_explanations:
        print(f"INSTRUCTION:\n{train_data[0]['instruction'][:200]}\n")
        print(f"OUTPUT:\n{train_data[0]['output'][:300]}")
    else:
        print(f"INPUT:\n{train_data[0]['input'][:200]}\n")
        print(f"TARGET:\n{train_data[0]['target'][:200]}")
    print("=" * 60)

    print("\nConversion complete!")
    print("\nYou can now use these files with the fine-tuning pipeline:")
    print("python fine_tuning/main.py \\")
    print("--mode full \\")
    print("--train-file datasets/pyx_r_train.jsonl \\")
    print("--val-file datasets/pyx_r_val.jsonl \\")
    print("--test-file datasets/pyx_r_test.jsonl")

if __name__ == "__main__":

    parser = argparse.ArgumentParser(description="Convert PyX-R dataset")
    parser.add_argument(
        "--include-explanations",
        action="store_true",
        default=False,
        help="Include bug explanations in the output"
    )
    parser.add_argument(
        "--code-only",
        action="store_true", 
        default=False,
        help="Only include code without explanations"
    )
    
    args = parser.parse_args()

    if args.code_only:
        include_explanations = False
    elif args.include_explanations:
        include_explanations = True
    
    convert_dataset()
