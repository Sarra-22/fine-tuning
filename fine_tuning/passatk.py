"""
Pass@k evaluation metric for code generation models.
This module provides functionality to compute pass@k metrics independently.
"""

import argparse
import json
from typing import List, Callable
from pathlib import Path
from datasets import load_dataset
from transformers import AutoModelForCausalLM, AutoTokenizer

from evaluate import (
    generate_response,
    extract_code_from_response,
    is_syntactically_valid,
    compute_codebleu
)

def generate_k_responses(
    model: AutoModelForCausalLM,
    tokenizer: AutoTokenizer,
    instruction: str,
    k: int = 1,
    max_input_length: int = 512,
    max_new_tokens: int = 200,
    temperature: float = 0.8,
    top_p: float = 0.9,
) -> List[str]:
    """Generate k different responses for the same instruction"""
    responses = []

    for _ in range(k):
        response = generate_response(
            model=model,
            tokenizer=tokenizer,
            instruction=instruction,
            max_input_length=max_input_length,
            max_new_tokens=max_new_tokens,
            temperature=temperature,
            top_p=top_p,
            do_sample=True
        )
        responses.append(response)

    return responses


def compute_pass_at_k_reference(
    model,
    tokenizer,
    test_dataset,
    k_values=[1, 5, 10],
    max_new_tokens=256,
    use_exact_match=False
):
    results = {k: 0 for k in k_values}
    max_k = max(k_values)

    print(f"Generating up to {max_k} solutions per example")
    print(f"Match strategy: {'Exact match' if use_exact_match else 'Syntax valid + CodeBLEU > 0.5'}")

    for i, example in enumerate(test_dataset):
        instruction = example['instruction']
        reference = example['output']

        responses = generate_k_responses(
            model,
            tokenizer,
            instruction,
            k=max_k,
            temperature=0.8,
            max_new_tokens=max_new_tokens
        )

        for k in k_values:
            task_passed = False

            for response in responses[:k]:
                cleaned = extract_code_from_response(response)

                if not is_syntactically_valid(cleaned):
                    continue

                if use_exact_match:
                    if cleaned.strip() == reference.strip():
                        task_passed = True
                        break
                else:
                    codebleu = compute_codebleu([cleaned], [reference])
                    if codebleu > 0.5:
                        task_passed = True
                        break

            if task_passed:
                results[k] += 1

        if (i + 1) % 10 == 0:
            print(f"  Processed {i + 1}/{len(test_dataset)}")

    for k in k_values:
        results[k] = results[k] / len(test_dataset) if len(test_dataset) > 0 else 0.0

    return results



def compute_pass_at_k(
    k_responses_per_example: List[List[str]],
    test_functions: List[Callable],
    k: int = 1
) -> float:
    """Compute pass@k metric: percentage of examples where at least one of k generated solutions passes the test."""
    total_examples = len(k_responses_per_example)
    passed_examples = 0

    for responses, test_func in zip(k_responses_per_example, test_functions):
        for response in responses[:k]:
            cleaned_code = extract_code_from_response(response)

            if not is_syntactically_valid(cleaned_code):
                continue

            try:
                if test_func(cleaned_code):
                    passed_examples += 1
                    break
            except Exception:
                continue

    return passed_examples / total_examples if total_examples > 0 else 0.0


def print_pass_at_k_results(pass_at_k_dict: dict, title: str = "Pass@k Results"):
    """Print pass@k results in a formatted table."""
    print(f"\n{title}")
    print("=" * 80)
    print(f"\n{'k':<10} {'Pass@k':<15}")
    print("-" * 80)
    for k, value in sorted(pass_at_k_dict.items()):
        print(f"{k:<10} {value * 100:>6.2f}%")
    print("=" * 80)


def compare_pass_at_k(
    baseline_results: dict,
    finetuned_results: dict,
    title: str = "Pass@k Comparison"
):
    """Compare pass@k results between baseline and fine-tuned models."""
    print(f"\n{title}")
    print("=" * 80)
    print(f"\n{'Metric':<20} {'Baseline':<15} {'Fine-tuned':<15} {'Improvement':<15}")
    print("-" * 80)

    for k in sorted(baseline_results.keys()):
        baseline_val = baseline_results[k] * 100
        finetuned_val = finetuned_results[k] * 100
        improvement = finetuned_val - baseline_val
        print(f"Pass@{k:<17} {baseline_val:>6.2f}% {finetuned_val:>13.2f}% {improvement:>13.2f}%")

    print("=" * 80)


def evaluate_pass_at_k(
    model_path: str,
    test_file: str,
    baseline_model: str = "microsoft/phi-2",
    k_values: List[int] = None,
    max_new_tokens: int = 256,
    use_exact_match: bool = False,
    output_dir: str = "./passatk_results"
):
    """Evaluate pass@k metric for both baseline and fine-tuned models """
    
    if k_values is None:
        k_values = [1, 5, 10]

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("PASS@K EVALUATION")
    print("=" * 80)

    # Load test dataset
    print(f"\nLoading test dataset from {test_file}")
    test_dataset = load_dataset('json', data_files=test_file, split='train')
    print(f"Test dataset size: {len(test_dataset)}")

    # Evaluate baseline model
    print("\n" + "=" * 80)
    print("BASELINE MODEL PASS@K")
    print(f"Loading baseline model: {baseline_model}")

    baseline_model_obj = AutoModelForCausalLM.from_pretrained(
        baseline_model,
        device_map="auto",
        trust_remote_code=True
    )
    baseline_tokenizer = AutoTokenizer.from_pretrained(
        baseline_model,
        trust_remote_code=True
    )
    baseline_tokenizer.pad_token = baseline_tokenizer.eos_token

    baseline_passatk = compute_pass_at_k_reference(
        baseline_model_obj,
        baseline_tokenizer,
        test_dataset,
        k_values=k_values,
        max_new_tokens=max_new_tokens,
        use_exact_match=use_exact_match
    )

    print_pass_at_k_results(baseline_passatk, "Baseline Pass@k Results")

    # Evaluate fine-tuned model
    print("\n" + "=" * 80)
    print("FINE-TUNED MODEL PASS@K")
    print(f"Loading fine-tuned model from {model_path}")

    finetuned_model = AutoModelForCausalLM.from_pretrained(
        model_path,
        device_map="auto",
        trust_remote_code=True
    )
    finetuned_tokenizer = AutoTokenizer.from_pretrained(
        model_path,
        trust_remote_code=True
    )
    finetuned_tokenizer.pad_token = finetuned_tokenizer.eos_token

    finetuned_passatk = compute_pass_at_k_reference(
        finetuned_model,
        finetuned_tokenizer,
        test_dataset,
        k_values=k_values,
        max_new_tokens=max_new_tokens,
        use_exact_match=use_exact_match
    )

    print_pass_at_k_results(finetuned_passatk, "Fine-tuned Pass@k Results")

    compare_pass_at_k(baseline_passatk, finetuned_passatk)

    results = {
        "test_dataset": test_file,
        "test_size": len(test_dataset),
        "baseline_model": baseline_model,
        "finetuned_model": model_path,
        "k_values": k_values,
        "use_exact_match": use_exact_match,
        "baseline_pass_at_k": baseline_passatk,
        "finetuned_pass_at_k": finetuned_passatk,
        "improvements": {
            f"pass@{k}": finetuned_passatk[k] - baseline_passatk[k]
            for k in k_values
        }
    }

    output_file = output_dir / "passatk_results.json"
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)

    print(f"\nResults saved to {output_file}")
    print("PASS@K EVALUATION COMPLETE!")

    return baseline_passatk, finetuned_passatk


def main():
    """Main entry point for pass@k evaluation."""
    parser = argparse.ArgumentParser(
        description="Evaluate pass@k metric for code generation models"
    )
    parser.add_argument(
        "--model_path",
        type=str,
        required=True,
        help="Path to fine-tuned model directory"
    )
    parser.add_argument(
        "--test_file",
        type=str,
        required=True,
        help="Path to test dataset (JSONL file)"
    )
    parser.add_argument(
        "--baseline_model",
        type=str,
        default="microsoft/phi-2",
        help="Baseline model for comparison (default: microsoft/phi-2)"
    )
    parser.add_argument(
        "--use_exact_match",
        action="store_true",
        help="Use exact match instead of CodeBLEU threshold"
    )
    parser.add_argument(
        "--output_dir",
        type=str,
        default="./passatk_results",
        help="Directory to save results (default: ./passatk_results)"
    )

    args = parser.parse_args()

    evaluate_pass_at_k(
        model_path=args.model_path,
        test_file=args.test_file,
        baseline_model=args.baseline_model,
        k_values=[1, 5, 10],
        max_new_tokens=256,
        use_exact_match=args.use_exact_match,
        output_dir=args.output_dir
    )


if __name__ == "__main__":
    main()