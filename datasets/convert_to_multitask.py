"""
Convert storage format to multi-task training format.

Storage format: {code, bug, fix, desc}
Training format: 3 instruction-output pairs per bug (analyze, fix, explain)
"""

import sys
import json
import random
from pathlib import Path
from typing import List, Dict


class MultiTaskDatasetGenerator:
    """generate task-specific training data from unified storage format."""

    def __init__(self, output_dir: str = "datasets"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.analyze_templates = [
            "Analyze the following Python code and identify any bugs:",
            "Review this code for bugs:",
            "Find bugs in this code:",
            "Identify any issues in the following code:",
            "Check this code for potential bugs:"
        ]

        self.fix_templates = [
            "Fix the bugs in the following code:",
            "Correct this buggy code:",
            "Provide the corrected version of this code:",
            "Repair the bugs in this code:",
            "Fix the following buggy code:"
        ]

        self.explain_templates = [
            "Explain the bug in this code:",
            "Provide a detailed explanation of what's wrong with this code:",
            "Describe the bug and why it's problematic:",
            "Explain in detail what's wrong with the following code:",
            "Give a comprehensive explanation of the bug in this code:"
        ]

    def create_analyze_example(self, record: Dict) -> Dict:
        """creatae bug analysis/detection example."""
        template = random.choice(self.analyze_templates)
        code = record['code']
        bug = record['bug']

        instruction = f"""{template}

```python
{code}
```"""

        return {
            "instruction": instruction,
            "output": bug,
            "task": "analyze"
        }

    def create_fix_example(self, record: Dict) -> Dict:
        """create bug fixing example."""
        template = random.choice(self.fix_templates)
        code = record['code']
        fix = record['fix']

        instruction = f"""{template}

```python
{code}
```"""

        output = f"""```python
{fix}
```"""

        return {
            "instruction": instruction,
            "output": output,
            "task": "fix"
        }

    def create_explain_example(self, record: Dict) -> Dict:
        """create bug explanation example."""
        template = random.choice(self.explain_templates)
        code = record['code']
        desc = record['desc']

        instruction = f"""{template}

```python
{code}
```"""

        return {
            "instruction": instruction,
            "output": desc,
            "task": "explain"
        }

    def convert_record(self, record: Dict) -> List[Dict]:
        """convert one storage record to 3 training examples."""
        examples = []
        examples.append(self.create_analyze_example(record))
        examples.append(self.create_fix_example(record))
        examples.append(self.create_explain_example(record))

        return examples

    def load_storage_format(self, file_path: str) -> List[Dict]:
        """load data from storage format (JSONL with code, bug, fix, desc)."""
        records = []

        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                record = json.loads(line)
                # check required fields exist
                if all(k in record for k in ['code', 'bug', 'fix', 'desc']):
                    records.append(record)
                else:
                    print(f"skipping record missing required fields: {record.keys()}")

        return records

    def convert_existing_bugsinpy_format(self, file_path: str) -> List[Dict]:
        """
        convert existing BugsInPy format to storage format.
        current format:
        {
          "instruction": "Review code from project 'X'...",
          "output": "Bug Description: ...\n\nFixed Code:\n```python\n...\n```"
        }
        target format:
        {
          "code": "...",
          "bug": "...",
          "fix": "...",
          "desc": "..."
        }
        """
        records = []

        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                data = json.loads(line)

                # code from instruction
                instruction = data['instruction']
                code_start = instruction.find('```python\n') + len('```python\n')
                code_end = instruction.find('```', code_start)
                code = instruction[code_start:code_end].strip()

                # bug and fix from output
                output = data['output']

                # bug description (short)
                if 'Bug Description: ' in output:
                    bug_start = output.find('Bug Description: ') + len('Bug Description: ')
                    bug_end = output.find('\n', bug_start)
                    bug = output[bug_start:bug_end].strip()
                else:
                    bug = "Bug detected"

                # fixed code
                if '```python\n' in output:
                    fix_start = output.find('```python\n') + len('```python\n')
                    fix_end = output.find('```', fix_start)
                    fix = output[fix_start:fix_end].strip()
                else:
                    fix = code  # fallback

                # Create detailed description (combine bug + context)
                desc = f"{bug}. Review the changes in the fixed code to understand the correction."

                records.append({
                    "code": code,
                    "bug": bug,
                    "fix": fix,
                    "desc": desc
                })

        return records

    def save_to_jsonl(self, data: List[Dict], filename: str, include_task_label: bool = False):
        output_path = self.output_dir / filename

        with open(output_path, 'w', encoding='utf-8') as f:
            for item in data:
                # check for correct format (has instruction) or storage format
                if "instruction" in item:
                    if not include_task_label:
                        # remove task label for training (only keep instruction/output)
                        training_item = {
                            "instruction": item["instruction"],
                            "output": item["output"]
                        }
                    else:
                        training_item = item
                else:
                    # storage format (as is)
                    training_item = item

                f.write(json.dumps(training_item, ensure_ascii=False) + '\n')

        print(f"saved {len(data)} examples to {output_path}")
        return output_path

    def convert_and_split(
        self,
        storage_file: str,
        train_ratio: float = 0.8,
        val_ratio: float = 0.1,
        shuffle: bool = True
    ):
        """convert storage format to multi-task training format and split."""
        # load storage format
        print(f" Loading storage format from {storage_file}...")
        records = self.load_storage_format(storage_file)
        print(f" Loaded {len(records)} bug records")

        # convert each record to 3 training examples
        all_examples = []
        for record in records:
            examples = self.convert_record(record)
            all_examples.extend(examples)

        print(f"{len(all_examples)} training examples")
        print(f"{len(records)} bugs * 3 tasks)")

        task_counts = {}
        for ex in all_examples:
            task = ex['task']
            task_counts[task] = task_counts.get(task, 0) + 1

        print(f"\n Task distribution:")
        for task, count in sorted(task_counts.items()):
            print(f"      {task}: {count} examples")

        if shuffle:
            print("\n Shuffling examples...")
            random.shuffle(all_examples)

        # split dataset
        total = len(all_examples)
        train_end = int(total * train_ratio)
        val_end = train_end + int(total * val_ratio)

        train_data = all_examples[:train_end]
        val_data = all_examples[train_end:val_end]
        test_data = all_examples[val_end:]

        print(f" Train: {len(train_data)} examples ({len(train_data)/3:.0f} bugs)")
        print(f" Val: {len(val_data)} examples ({len(val_data)/3:.0f} bugs)")
        print(f" Test: {len(test_data)} examples ({len(test_data)/3:.0f} bugs)")

        # dump to JSONL
        self.save_to_jsonl(train_data, "multitask_train.jsonl")
        self.save_to_jsonl(val_data, "multitask_val.jsonl")
        self.save_to_jsonl(test_data, "multitask_test.jsonl")

        # save with task labels for analysis
        self.save_to_jsonl(train_data, "multitask_train_labeled.jsonl", include_task_label=True)
        
        print("conversion completed.")
        return train_data, val_data, test_data

    def preview_examples(self, data: List[Dict], num_samples: int = 3):
        print(f"preview of multi-task example")
        tasks_shown = set()
        count = 0

        for example in data:
            task = example.get('task', 'unknown')

            if task not in tasks_shown and count < num_samples:
                print(f"Example {count + 1} - Task: [{task.upper()}]")
                print(f"{'-'*80}\n")
                print(f"INSTRUCTION:")
                print(example['instruction'][:200] + "..." if len(example['instruction']) > 200 else example['instruction'])
                print(f"\nOUTPUT:")
                print(example['output'][:200] + "..." if len(example['output']) > 200 else example['output'])
                print(f"{'-'*80}\n")

                tasks_shown.add(task)
                count += 1

            if len(tasks_shown) >= 3:
                break


def convert_existing_bugsinpy_dataset():
    """convert existing BugsInPy dataset to multi-task format."""
    generator = MultiTaskDatasetGenerator(output_dir="datasets")

    # convert existing bugsinpy data to storage format first
    train_records = generator.convert_existing_bugsinpy_format("datasets/bugsinpy_train.jsonl")
    val_records = generator.convert_existing_bugsinpy_format("datasets/bugsinpy_val.jsonl")
    test_records = generator.convert_existing_bugsinpy_format("datasets/bugsinpy_test.jsonl")

    print(f"Train: {len(train_records)} bugs")
    print(f"Val: {len(val_records)} bugs")
    print(f"Test: {len(test_records)} bugs")

    # save storage format
    generator.save_to_jsonl(train_records, "storage_train.jsonl")
    generator.save_to_jsonl(val_records, "storage_val.jsonl")
    generator.save_to_jsonl(test_records, "storage_test.jsonl")

    # convert to multi-task training format
    all_records = train_records + val_records + test_records

    all_examples = []
    for record in all_records:
        examples = generator.convert_record(record)
        all_examples.extend(examples)

    # shuffle and split
    random.shuffle(all_examples)
    total = len(all_examples)
    train_end = int(total * 0.8)
    val_end = train_end + int(total * 0.1)

    train_data = all_examples[:train_end]
    val_data = all_examples[train_end:val_end]
    test_data = all_examples[val_end:]

    print(f"\nMulti-task train: {len(train_data)} examples")
    print(f"Multi-task val: {len(val_data)} examples")
    print(f"Multi-task test: {len(test_data)} examples")

    # dump
    generator.save_to_jsonl(train_data, "multitask_train.jsonl")
    generator.save_to_jsonl(val_data, "multitask_val.jsonl")
    generator.save_to_jsonl(test_data, "multitask_test.jsonl")

    generator.preview_examples(train_data, num_samples=3)

    print("conversion completed.")
    
def main():
    
    if len(sys.argv) > 1 and sys.argv[1] == "--convert-bugsinpy":
        convert_existing_bugsinpy_dataset()
    else:
        print("Usage:")
        print("  python convert_to_multitask.py --convert-bugsinpy")

if __name__ == "__main__":
    main()
