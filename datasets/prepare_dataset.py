"""
Dataset preparation script for fine-tuning phi-2 on bug detection/fixing.
Converts extracted datasets of BugsInPy to JSONL format.
"""

import json
from pathlib import Path
from typing import List, Dict


class DatasetPreparer:

    def __init__(self, output_dir: str = "datasets"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def create_instruction_format(
        self,
        buggy_code: str,
        bug_description: str = None,
        fixed_code: str = None,
        task_type: str = "detect_and_fix"
    ) -> Dict:
        """
        create instruction-output pair for fine-tuning.

        Args:
            buggy_code: The code containing bugs
            bug_description: Description of the bug
            fixed_code: The corrected code
            task_type: "detect", "fix", or "detect_and_fix"
        """

        if task_type == "detect":
            instruction = f"Analyze the following Python code and identify any bugs:\n\n```python\n{buggy_code}\n```"
            output = bug_description if bug_description else "No bugs found."

        elif task_type == "fix":
            instruction = f"Fix the bugs in the following Python code:\n\n```python\n{buggy_code}\n```"
            output = f"```python\n{fixed_code}\n```" if fixed_code else buggy_code

        else:  # detect_and_fix
            instruction = f"Review the following Python code, identify any bugs, and provide the corrected version:\n\n```python\n{buggy_code}\n```"

            output_parts = []
            if bug_description:
                output_parts.append(f"Bug Description: {bug_description}\n")
            if fixed_code:
                output_parts.append(f"Fixed Code:\n```python\n{fixed_code}\n```")

            output = "\n".join(output_parts) if output_parts else "No bugs found."

        return {
            "instruction": instruction,
            "output": output
        }

    def save_to_jsonl(self, data: List[Dict], filename: str):
        """save data to JSONL file."""
        output_path = self.output_dir / filename

        with open(output_path, 'w', encoding='utf-8') as f:
            for item in data:
                f.write(json.dumps(item, ensure_ascii=False) + '\n')

        print(f"saved {len(data)} examples to {output_path}")
        return output_path

    def create_sample_dataset(self, num_samples: int = 10) -> List[Dict]:

        sample_bugs = [
            {
                "buggy": "def divide(a, b):\n    return a / b\n\nresult = divide(10, 0)",
                "description": "Division by zero error - no check for b == 0",
                "fixed": "def divide(a, b):\n    if b == 0:\n        raise ValueError('Cannot divide by zero')\n    return a / b\n\nresult = divide(10, 0)"
            },
            {
                "buggy": "numbers = [1, 2, 3]\nprint(numbers[5])",
                "description": "IndexError - accessing index 5 in a list of length 3",
                "fixed": "numbers = [1, 2, 3]\nif len(numbers) > 5:\n    print(numbers[5])\nelse:\n    print('Index out of range')"
            },
            {
                "buggy": "name = input('Enter name: ')\nprint(name.upper())\nage = input('Enter age: ')\nif age > 18:\n    print('Adult')",
                "description": "TypeError - comparing string with integer. Need to convert age to int.",
                "fixed": "name = input('Enter name: ')\nprint(name.upper())\nage = int(input('Enter age: '))\nif age > 18:\n    print('Adult')"
            },
            {
                "buggy": "def factorial(n):\n    if n == 0:\n        return 1\n    return n * factorial(n)",
                "description": "Infinite recursion - should be factorial(n-1)",
                "fixed": "def factorial(n):\n    if n == 0:\n        return 1\n    return n * factorial(n - 1)"
            },
            {
                "buggy": "my_dict = {'a': 1, 'b': 2}\nprint(my_dict['c'])",
                "description": "KeyError - key 'c' doesn't exist in dictionary",
                "fixed": "my_dict = {'a': 1, 'b': 2}\nprint(my_dict.get('c', 'Key not found'))"
            },
            {
                "buggy": "file = open('data.txt', 'r')\ncontent = file.read()\nprint(content)",
                "description": "File not closed properly - should use context manager or explicit close()",
                "fixed": "with open('data.txt', 'r') as file:\n    content = file.read()\n    print(content)"
            },
            {
                "buggy": "def sum_list(items):\n    total = 0\n    for i in range(len(items) + 1):\n        total += items[i]\n    return total",
                "description": "IndexError - range includes len(items) which is out of bounds",
                "fixed": "def sum_list(items):\n    total = 0\n    for i in range(len(items)):\n        total += items[i]\n    return total"
            },
            {
                "buggy": "import time\n\ndef wait():\n    time.sleep(5)\n    return 'Done'\n\nresult = wait\nprint(result)",
                "description": "Missing function call parentheses - returns function object instead of calling it",
                "fixed": "import time\n\ndef wait():\n    time.sleep(5)\n    return 'Done'\n\nresult = wait()\nprint(result)"
            },
            {
                "buggy": "class Person:\n    def __init__(self, name):\n        name = name\n    \n    def get_name(self):\n        return self.name",
                "description": "Missing self prefix - should be self.name = name",
                "fixed": "class Person:\n    def __init__(self, name):\n        self.name = name\n    \n    def get_name(self):\n        return self.name"
            },
            {
                "buggy": "numbers = [1, 2, 3, 4, 5]\nfor num in numbers:\n    if num % 2 == 0:\n        numbers.remove(num)\nprint(numbers)",
                "description": "Modifying list while iterating - causes skipped elements",
                "fixed": "numbers = [1, 2, 3, 4, 5]\nnumbers = [num for num in numbers if num % 2 != 0]\nprint(numbers)"
            }
        ]

        dataset = []
        for bug in sample_bugs[:num_samples]:
            example = self.create_instruction_format(
                buggy_code=bug["buggy"],
                bug_description=bug["description"],
                fixed_code=bug["fixed"],
                task_type="detect_and_fix"
            )
            dataset.append(example)

        return dataset

    def load_bugsinpy_format(self, buggy_file: str, fixed_file: str, description: str = None) -> Dict:

        with open(buggy_file, 'r') as f:
            buggy_code = f.read()

        with open(fixed_file, 'r') as f:
            fixed_code = f.read()

        return self.create_instruction_format(
            buggy_code=buggy_code,
            bug_description=description,
            fixed_code=fixed_code,
            task_type="detect_and_fix"
        )

    def split_dataset(self, data: List[Dict], train_ratio: float = 0.8):
        """split dataset to train and validation sets randomly"""

        import random
        random.shuffle(data)

        split_idx = int(len(data) * train_ratio)
        train_data = data[:split_idx]
        val_data = data[split_idx:]

        return train_data, val_data

    def preview_samples(self, jsonl_file: str, num_samples: int = 3):
        print(f"\n{'='*80}")
        print(f"preview of {jsonl_file}")
        print(f"{'='*80}\n")

        with open(jsonl_file, 'r') as f:
            for i, line in enumerate(f):
                if i >= num_samples:
                    break

                data = json.loads(line)
                print(f"Example {i+1}:")
                print(f"\nInstruction:\n{data['instruction']}\n")
                print(f"Output:\n{data['output']}\n")
                print(f"{'-'*80}\n")


def main():
    
    preparer = DatasetPreparer(output_dir="datasets")

    print("\ncreate sample dataset")
    sample_data = preparer.create_sample_dataset(num_samples=10)

    print("\nsplit dataset in train-validation sets")
    train_data, val_data = preparer.split_dataset(sample_data, train_ratio=0.8)
    print(f"Train: {len(train_data)} examples")
    print(f"Validation: {len(val_data)} examples")

    print("\nsave to JSONL files")
    train_file = preparer.save_to_jsonl(train_data, "train.jsonl")
    val_file = preparer.save_to_jsonl(val_data, "val.jsonl")

    preparer.preview_samples(train_file, num_samples=2)

    print("\dataset is ready.")
    
if __name__ == "__main__":
    main()
