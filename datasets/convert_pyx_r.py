import json
import re
import os
import random
from datasets import load_dataset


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

def extract_fixed_code(response_text):
    """extract code from [Refined] section"""
    pattern = r"\[Refined\]\s*```python\s*(.*?)\s*```\s*\[/Refined\]"
    match = re.search(pattern, response_text, re.DOTALL)
    return match.group(1).strip() if match else None

def convert_dataset():
    dataset = load_dataset("semcoder/PyX-R")

    print("extracting and converting examples")
    converted = []
    total_examples = len(dataset['train'])

    for i, example in enumerate(dataset['train']):
        buggy = extract_buggy_code(example['fault'])
        fixed = extract_fixed_code(example['response'])

        if buggy and fixed:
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

    save_jsonl("pyx_r_train.jsonl", train_data, "train")
    save_jsonl("pyx_r_val.jsonl",   val_data,   "validation")
    save_jsonl("pyx_r_test.jsonl",  test_data,  "test")

    # with open('generated_datas/pyx_r_train.jsonl', 'w') as f:
    #     for item in train_data:
    #         f.write(json.dumps(item) + '\n')
    # print(f"Saved train set: pyx_r_train.jsonl")

    # with open('generated_datas/pyx_r_val.jsonl', 'w') as f:
    #     for item in val_data:
    #         f.write(json.dumps(item) + '\n')
    # print(f"Saved validation set: pyx_r_val.jsonl")

    # with open('generated_datas/pyx_r_test.jsonl', 'w') as f:
    #     for item in test_data:
    #         f.write(json.dumps(item) + '\n')
    # print(f"Saved test set: pyx_r_test.jsonl")

    # Print statistics
    print("\n" + "=" * 60)
    print("DATASET STATISTICS")
    print("=" * 60)
    print(f"Total examples: {total}")
    print(f"Train: {len(train_data)} ({len(train_data)/total*100:.1f}%)")
    print(f"Validation: {len(val_data)} ({len(val_data)/total*100:.1f}%)")
    print(f"Test: {len(test_data)} ({len(test_data)/total*100:.1f}%)")
    print("=" * 60)
    print("\nConversion complete!")
    print("\nYou can now use these files with the fine-tuning pipeline:")
    print("python fine_tuning/main.py \\")
    print("--mode full \\")
    print("--train-file datasets/pyx_r_train.jsonl \\")
    print("--val-file datasets/pyx_r_val.jsonl \\")
    print("--test-file datasets/pyx_r_test.jsonl")

if __name__ == "__main__":
    convert_dataset()
