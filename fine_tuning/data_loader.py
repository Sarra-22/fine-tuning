"""This script handles loading datasets, formatting prompts, and preparing data for training."""

from typing import Dict, Tuple, Optional
from datasets import load_dataset, Dataset
from pathlib import Path
import argparse


def format_prompt(example: Dict, input_field: str = "instruction", output_field: str = "output") -> Dict:
    prompt = f"""### instruction:
{example[input_field]}

### output:
{example[output_field]}"""

    return {"text": prompt}


def load_single_dataset(file_path: str, split: str = 'train') -> Dataset:
    if not Path(file_path).exists():
        raise FileNotFoundError(f"Dataset file not found: {file_path}")

    dataset = load_dataset('json', data_files=file_path, split=split)
    print(f"Loaded {len(dataset)} examples")

    return dataset


def load_datasets(
    train_file: Optional[str] = None,
    val_file: Optional[str] = None,
    test_file: Optional[str] = None
) -> Tuple[Optional[Dataset], Optional[Dataset], Optional[Dataset]]:
    """load train, validation, and test datasets"""
    train_dataset = None
    val_dataset = None
    test_dataset = None

    if train_file:
        train_dataset = load_single_dataset(train_file, split='train')

    if val_file:
        val_dataset = load_single_dataset(val_file, split='train')

    if test_file:
        test_dataset = load_single_dataset(test_file, split='train')

    return train_dataset, val_dataset, test_dataset


def prepare_datasets(
    train_dataset: Dataset,
    val_dataset: Dataset,
    input_field: str = "instruction",
    output_field: str = "output"
) -> Tuple[Dataset, Dataset]:
    """prepare datasets by formatting prompts.
    returns:
        tuple of (formatted_train_dataset, formatted_val_dataset)
    """
    # prompt formatting
    train_formatted = train_dataset.map(
        lambda example: format_prompt(example, input_field, output_field)
    )
    val_formatted = val_dataset.map(
        lambda example: format_prompt(example, input_field, output_field)
    )

    print(f"formatted {len(train_formatted)} training examples")
    print(f"formatted {len(val_formatted)} validation examples")

    # sample
    print("\nSample formatted example:")
    print("-" * 80)
    sample_text = train_formatted[0]['text']
    # shorten if too long
    print(sample_text[:500] + ("..." if len(sample_text) > 500 else ""))
    print("-" * 80)

    return train_formatted, val_formatted


def get_dataset_info(dataset: Dataset) -> Dict:
    info = {
        "size": len(dataset),
        "features": list(dataset.features.keys()),
    }

    # average text length if 'text' field exists
    if 'text' in dataset.features:
        lengths = [len(example['text']) for example in dataset.select(range(min(100, len(dataset))))]
        info["avg_text_length"] = sum(lengths) / len(lengths)
        info["max_text_length"] = max(lengths)
        info["min_text_length"] = min(lengths)

    return info


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", type=str, required=True, help="Path to dataset file")
    args = parser.parse_args()

    dataset = load_single_dataset(args.file)
    info = get_dataset_info(dataset)

    print("\ndataset:")
    for key, value in info.items():
        print(f"{key}:{value}")

    if dataset:
        formatted = dataset.map(format_prompt)
        print("\nsample formatted example:")
        print(formatted[0]['text'][:500])

if __name__ == "__main__":
    main()