"""
Evaluation functions for bug-fixing model
contains comprehensive evaluation metrics including syntax validation, code extraction, and pass@k.
"""

import re
import ast
import json
import argparse
import torch
from dataclasses import dataclass
from pathlib import Path
from collections import defaultdict
from typing import List, Dict, Tuple, Optional, Callable
from datasets import Dataset, load_dataset
from transformers import AutoModelForCausalLM, AutoTokenizer
from codebleu import calc_codebleu

from config import Config, EvaluationConfig


@dataclass
class EvaluationMetrics:
    """container for evaluation metrics with syntax validation."""
    total_examples: int = 0
    exact_match: float = 0.0
    jaccard_similarity: float = 0.0
    levenshtein_similarity: float = 0.0
    codebleu_score: float = 0.0
    avg_response_length: float = 0.0
    syntax_valid: float = 0.0
    code_extraction_success: float = 0.0
    pass_at_k: Optional[float] = None


def extract_code_from_response(response: str) -> str:
    """extract code from response, removing markdown and contamination."""
    code_block_pattern = r'```(?:python)?\s*(.*?)```'
    matches = re.findall(code_block_pattern, response, re.DOTALL)

    if matches:
        return matches[0].strip()

    cleaned = response
    contamination_markers = [
        '### Explanation:',
        '### Exercise',
        '### Solution:',
        '### Note:',
        '### Example:',
    ]

    for marker in contamination_markers:
        if marker in cleaned:
            cleaned = cleaned.split(marker)[0].strip()

    return cleaned.strip()


def is_syntactically_valid(code: str) -> bool:
    try:
        ast.parse(code)
        return True
    except SyntaxError:
        return False
    except Exception:
        return False


def generate_response(
    model: AutoModelForCausalLM,
    tokenizer: AutoTokenizer,
    instruction: str,
    max_input_length: int = 512,
    max_new_tokens: int = 200,
    temperature: float = None,
    top_p: float = 0.9,
    do_sample: bool = False
) -> str:
    """generate response from the model for a given instruction."""

    prompt = f"""### instruction:
{instruction}

### output:
"""

    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    context = getattr(model.config, "max_position_embeddings", None)
    if context is None:
        tmax = getattr(tokenizer, "model_max_length", 2048)
        context = tmax if (isinstance(tmax, int) and tmax < 100000) else 2048

    max_prompt_tokens = min(max_input_length, context - max_new_tokens)
    max_prompt_tokens = max(64, max_prompt_tokens)

    inputs = tokenizer(
        prompt,
        return_tensors="pt",
        truncation=True,
        max_length=max_prompt_tokens,
        padding=False
    ).to(model.device)

    gen_kwargs = dict(
        max_new_tokens=max_new_tokens,
        pad_token_id=tokenizer.eos_token_id,
        eos_token_id=tokenizer.eos_token_id,
        do_sample=do_sample,
    )

    if do_sample:
        gen_kwargs["top_p"] = top_p
        if temperature is not None:
            gen_kwargs["temperature"] = temperature

    with torch.no_grad():
        outputs = model.generate(**inputs, **gen_kwargs)

    decoded = tokenizer.decode(outputs[0], skip_special_tokens=True)

    if "### output:" in decoded:
        decoded = decoded.split("### output:")[-1].strip()

    return decoded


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
    """Generate k different responses for the same instruction (for pass@k metric)."""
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


def tokenize_code(text: str) -> List[str]:
    """Code-aware tokenization that splits on whitespace and punctuation."""
    tokens = re.findall(r'\w+|[^\w\s]', text)
    return [t.lower() for t in tokens if t.strip()]


def compute_jaccard_similarity(pred: str, ref: str) -> float:
    """Compute Jaccard similarity between two code snippets."""
    pred_tokens = set(tokenize_code(pred))
    ref_tokens = set(tokenize_code(ref))

    if len(pred_tokens) == 0 and len(ref_tokens) == 0:
        return 1.0
    if len(pred_tokens) == 0 or len(ref_tokens) == 0:
        return 0.0

    intersection = len(pred_tokens & ref_tokens)
    union = len(pred_tokens | ref_tokens)

    return intersection / union if union > 0 else 0.0


def compute_levenshtein_distance(s1: str, s2: str) -> int:
    """Compute the Levenshtein distance between two strings."""
    if len(s1) < len(s2):
        return compute_levenshtein_distance(s2, s1)

    if len(s2) == 0:
        return len(s1)

    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row

    return previous_row[-1]


def compute_normalized_levenshtein(pred: str, ref: str) -> float:
    """Compute normalized Levenshtein similarity (1 - distance/max_length)."""
    distance = compute_levenshtein_distance(pred, ref)
    max_len = max(len(pred), len(ref))

    if max_len == 0:
        return 1.0

    return 1.0 - (distance / max_len)


def compute_codebleu(predictions: List[str], references: List[str]) -> float:
    """Compute CodeBLEU score for code similarity."""
    try:
        result = calc_codebleu(references, predictions, lang="python", weights=(0.25, 0.25, 0.25, 0.25))
        return result['codebleu']
    except ImportError:
        return compute_simplified_codebleu(predictions, references)


def compute_simplified_codebleu(predictions: List[str], references: List[str]) -> float:
    """Simplified CodeBLEU when the package is not available."""
    total_score = 0.0

    for pred, ref in zip(predictions, references):
        pred_tokens = tokenize_code(pred)
        ref_tokens = tokenize_code(ref)

        pred_set = set(pred_tokens)
        ref_set = set(ref_tokens)
        if len(pred_set) > 0:
            unigram_precision = len(pred_set & ref_set) / len(pred_set)
        else:
            unigram_precision = 0.0

        pred_bigrams = set(zip(pred_tokens[:-1], pred_tokens[1:])) if len(pred_tokens) > 1 else set()
        ref_bigrams = set(zip(ref_tokens[:-1], ref_tokens[1:])) if len(ref_tokens) > 1 else set()
        if len(pred_bigrams) > 0:
            bigram_precision = len(pred_bigrams & ref_bigrams) / len(pred_bigrams)
        else:
            bigram_precision = 0.0

        score = 0.5 * unigram_precision + 0.5 * bigram_precision
        total_score += score

    return total_score / len(predictions) if predictions else 0.0


def compute_metrics(
    predictions: List[str],
    references: List[str],
    clean_predictions: bool = True
) -> EvaluationMetrics:
    """Compute comprehensive evaluation metrics with syntax validation."""
    metrics = EvaluationMetrics()
    metrics.total_examples = len(predictions)

    exact_matches = 0
    total_jaccard = 0.0
    total_levenshtein = 0.0
    total_length = 0
    syntax_valid_count = 0
    extraction_success_count = 0

    cleaned_predictions = []

    for pred, ref in zip(predictions, references):
        if clean_predictions:
            cleaned_pred = extract_code_from_response(pred)
            if cleaned_pred != pred:
                extraction_success_count += 1
        else:
            cleaned_pred = pred

        cleaned_predictions.append(cleaned_pred)

        if is_syntactically_valid(cleaned_pred):
            syntax_valid_count += 1

        if cleaned_pred.strip() == ref.strip():
            exact_matches += 1

        total_jaccard += compute_jaccard_similarity(cleaned_pred, ref)
        total_levenshtein += compute_normalized_levenshtein(cleaned_pred, ref)
        total_length += len(cleaned_pred)

    metrics.exact_match = exact_matches / len(predictions) if predictions else 0
    metrics.jaccard_similarity = total_jaccard / len(predictions) if predictions else 0
    metrics.levenshtein_similarity = total_levenshtein / len(predictions) if predictions else 0
    metrics.avg_response_length = total_length / len(predictions) if predictions else 0
    metrics.syntax_valid = syntax_valid_count / len(predictions) if predictions else 0
    metrics.code_extraction_success = extraction_success_count / len(predictions) if predictions else 0
    metrics.codebleu_score = compute_codebleu(cleaned_predictions, references)

    return metrics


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

    print(f"\nComputing pass@k on {len(test_dataset)} examples")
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


def run_evaluation(
    model: AutoModelForCausalLM,
    tokenizer: AutoTokenizer,
    test_dataset: Dataset,
    eval_config: EvaluationConfig,
    output_file: str = None,
    description: str = "Evaluation",
    clean_predictions: bool = True
) -> Tuple[List[str], List[str], EvaluationMetrics]:
    """Run evaluation on a test dataset with enhanced metrics."""
    print("=" * 80)
    print(f"{description.upper()}")
    print("=" * 80)
    print(f"Evaluating on {len(test_dataset)} examples\n")

    predictions = []
    references = []

    model.eval()
    for i, example in enumerate(test_dataset):
        instruction = example['instruction']
        ground_truth = example['output']

        prediction = generate_response(
            model,
            tokenizer,
            instruction,
            max_new_tokens=eval_config.max_new_tokens,
            max_input_length=eval_config.max_input_length,
            temperature=eval_config.temperature,
            top_p=eval_config.top_p,
            do_sample=eval_config.do_sample
        )

        predictions.append(prediction)
        references.append(ground_truth)

        if (i + 1) % 10 == 0:
            print(f"Processed {i + 1}/{len(test_dataset)} examples")

    print(f"\n{description} evaluation complete: {len(predictions)} predictions generated")

    metrics = compute_metrics(predictions, references, clean_predictions=clean_predictions)

    if output_file:
        with open(output_file, 'w', encoding='utf-8') as f:
            for i, (pred, ref) in enumerate(zip(predictions, references)):
                cleaned = extract_code_from_response(pred) if clean_predictions else pred
                syntax_valid = is_syntactically_valid(cleaned)

                f.write(json.dumps({
                    "example_id": i,
                    "prediction": pred,
                    "prediction_cleaned": cleaned,
                    "reference": ref,
                    "syntax_valid": syntax_valid
                }, ensure_ascii=False) + '\n')
        print(f"Saved results to {output_file}")

    print("=" * 80 + "\n")

    return predictions, references, metrics


def print_metrics(
    metrics: EvaluationMetrics,
    title: str = "Evaluation Results"
):
    print(title.upper())
    print("=" * 80)
    print(f"\nTotal Examples: {metrics.total_examples}")

    print(f"\n{'='*30}")
    print("CODE QUALITY METRICS")
    print(f"{'='*30}")
    print(f"-Syntax Valid: {metrics.syntax_valid * 100:.2f}%")
    if metrics.code_extraction_success > 0:
        print(f"-Code Extraction Success: {metrics.code_extraction_success * 100:.2f}%")

    print(f"\n{'='*30}")
    print("CORRECTNESS METRICS")
    print(f"{'='*30}")
    print(f"-Exact Match: {metrics.exact_match * 100:.2f}%")
    if metrics.pass_at_k is not None:
        print(f"-Pass@k: {metrics.pass_at_k * 100:.2f}%")

    print(f"\n{'='*30}")
    print("SIMILARITY METRICS")
    print(f"{'='*30}")
    print(f"-Jaccard Similarity: {metrics.jaccard_similarity * 100:.2f}%")
    print(f"-Levenshtein Similarity: {metrics.levenshtein_similarity * 100:.2f}%")
    print(f"-CodeBLEU Score: {metrics.codebleu_score * 100:.2f}%")

    print(f"\n{'='*30}")
    print("RESPONSE STATISTICS")
    print(f"{'='*30}")
    print(f"-Average Response Length: {metrics.avg_response_length:.0f} characters")

    print("=" * 80 + "\n")


def compare_metrics(
    baseline_metrics: EvaluationMetrics,
    finetuned_metrics: EvaluationMetrics,
    title: str = "Baseline vs Fine-tuned Comparison"
):
    
    print(title.upper())
    print("=" * 80)
    print(f"\nTotal Examples: {baseline_metrics.total_examples}")

    print(f"\n{'Metric':<35} {'Baseline':<15} {'Fine-tuned':<15} {'Improvement':<15}")

    baseline_sv = baseline_metrics.syntax_valid * 100
    finetuned_sv = finetuned_metrics.syntax_valid * 100
    improvement_sv = finetuned_sv - baseline_sv
    print(f"{'Syntax Valid':<35} {baseline_sv:>6.2f}% {finetuned_sv:>13.2f}% {improvement_sv:>13.2f}%")

    baseline_em = baseline_metrics.exact_match * 100
    finetuned_em = finetuned_metrics.exact_match * 100
    improvement_em = finetuned_em - baseline_em
    print(f"{'Exact Match':<35} {baseline_em:>6.2f}% {finetuned_em:>13.2f}% {improvement_em:>13.2f}%")

    if baseline_metrics.pass_at_k is not None and finetuned_metrics.pass_at_k is not None:
        baseline_pk = baseline_metrics.pass_at_k * 100
        finetuned_pk = finetuned_metrics.pass_at_k * 100
        improvement_pk = finetuned_pk - baseline_pk
        print(f"{'Pass@k':<35} {baseline_pk:>6.2f}% {finetuned_pk:>13.2f}% {improvement_pk:>13.2f}%")

    baseline_js = baseline_metrics.jaccard_similarity * 100
    finetuned_js = finetuned_metrics.jaccard_similarity * 100
    improvement_js = finetuned_js - baseline_js
    print(f"{'Jaccard Similarity':<35} {baseline_js:>6.2f}% {finetuned_js:>13.2f}% {improvement_js:>13.2f}%")

    baseline_ls = baseline_metrics.levenshtein_similarity * 100
    finetuned_ls = finetuned_metrics.levenshtein_similarity * 100
    improvement_ls = finetuned_ls - baseline_ls
    print(f"{'Levenshtein Similarity':<35} {baseline_ls:>6.2f}% {finetuned_ls:>13.2f}% {improvement_ls:>13.2f}%")

    baseline_cb = baseline_metrics.codebleu_score * 100
    finetuned_cb = finetuned_metrics.codebleu_score * 100
    improvement_cb = finetuned_cb - baseline_cb
    print(f"{'CodeBLEU Score':<35} {baseline_cb:>6.2f}% {finetuned_cb:>13.2f}% {improvement_cb:>13.2f}%")

    baseline_rl = baseline_metrics.avg_response_length
    finetuned_rl = finetuned_metrics.avg_response_length
    improvement_rl = finetuned_rl - baseline_rl
    print(f"{'Avg Response Length (chars)':<35} {baseline_rl:>6.0f} {finetuned_rl:>17.0f} {improvement_rl:>13.0f}")

    print("\n" + "=" * 80)

    critical_improvement = improvement_sv > 0 and (improvement_em > 0 or improvement_cb > 10)
    if critical_improvement:
        print(f"Syntax validity improved by {improvement_sv:.1f}%")
        print(f"CodeBLEU improved by {improvement_cb:.1f}%")
    else:
        print("\nFine-tuning results:")
        if improvement_sv < 0:
            print(f"  Syntax validity DECREASED by {abs(improvement_sv):.1f}%")
        if improvement_cb < 5:
            print(f"  Limited CodeBLEU improvement ({improvement_cb:.1f}%)")
        print("\n  Consider: Better data cleaning, different hyperparameters, or larger model")

    print("=" * 80 + "\n")


def evaluate_on_test_set(
    model_path: str,
    test_file: str,
    baseline_model: str = "microsoft/phi-2",
    compute_passatk: bool = True,
    output_dir: str = "./evaluation_results"
):
    print("TEST SET EVALUATION")
    print("="*80)

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    config = Config()

    print(f"\nLoad test dataset from {test_file}")
    test_dataset = load_dataset('json', data_files=test_file, split='train')
    print(f"Test dataset size: {len(test_dataset)}")

    print("\n" + "="*80)
    print("BASELINE MODEL EVALUATION")
    print("="*80)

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

    baseline_preds, baseline_refs, baseline_metrics = run_evaluation(
        model=baseline_model_obj,
        tokenizer=baseline_tokenizer,
        test_dataset=test_dataset,
        eval_config=config.evaluation,
        output_file=str(output_dir / "baseline_results.jsonl"),
        description="Baseline Model",
        clean_predictions=True
    )

    print_metrics(baseline_metrics, title="Baseline Results")

    print("FINE-TUNED MODEL EVALUATION")
    print("="*80)

    print(f"Load fine-tuned model from {model_path}")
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

    finetuned_preds, finetuned_refs, finetuned_metrics = run_evaluation(
        model=finetuned_model,
        tokenizer=finetuned_tokenizer,
        test_dataset=test_dataset,
        eval_config=config.evaluation,
        output_file=str(output_dir / "finetuned_results.jsonl"),
        description="Fine-tuned Model",
        clean_predictions=True
    )

    print_metrics(finetuned_metrics, title="Fine-tuned Results")

    if compute_passatk:
        print("PASS@K EVALUATION")
        print("="*80)

        print("\nBaseline pass@k:")
        baseline_passatk = compute_pass_at_k_reference(
            baseline_model_obj,
            baseline_tokenizer,
            test_dataset,
            k_values=[1, 5, 10],
            max_new_tokens=config.evaluation.max_new_tokens,
            use_exact_match=False
        )

        print("\nFine-tuned pass@k:")
        finetuned_passatk = compute_pass_at_k_reference(
            finetuned_model,
            finetuned_tokenizer,
            test_dataset,
            k_values=[1, 5, 10],
            max_new_tokens=config.evaluation.max_new_tokens,
            use_exact_match=False
        )

        baseline_metrics.pass_at_k = baseline_passatk.get(5, 0)
        finetuned_metrics.pass_at_k = finetuned_passatk.get(5, 0)

        print("PASS@K COMPARISON")
        print("="*80)
        print(f"\n{'Metric':<20} {'Baseline':<15} {'Fine-tuned':<15} {'Improvement':<15}")
        print("-"*80)
        for k in [1, 5, 10]:
            baseline_val = baseline_passatk[k] * 100
            finetuned_val = finetuned_passatk[k] * 100
            improvement = finetuned_val - baseline_val
            print(f"Pass@{k:<17} {baseline_val:>6.2f}% {finetuned_val:>13.2f}% {improvement:>13.2f}%")

        passatk_results = {
            "baseline": baseline_passatk,
            "finetuned": finetuned_passatk
        }
        with open(output_dir / "passatk_results.json", 'w') as f:
            json.dump(passatk_results, f, indent=2)

    print("DETAILED COMPARISON")
    print("="*80)

    compare_metrics(baseline_metrics, finetuned_metrics)

    summary = {
        "test_dataset": test_file,
        "test_size": len(test_dataset),
        "baseline_model": baseline_model,
        "finetuned_model": model_path,
        "baseline_metrics": {
            "syntax_valid": baseline_metrics.syntax_valid,
            "exact_match": baseline_metrics.exact_match,
            "jaccard_similarity": baseline_metrics.jaccard_similarity,
            "codebleu": baseline_metrics.codebleu_score,
        },
        "finetuned_metrics": {
            "syntax_valid": finetuned_metrics.syntax_valid,
            "exact_match": finetuned_metrics.exact_match,
            "jaccard_similarity": finetuned_metrics.jaccard_similarity,
            "codebleu": finetuned_metrics.codebleu_score,
        },
        "improvements": {
            "syntax_valid": finetuned_metrics.syntax_valid - baseline_metrics.syntax_valid,
            "exact_match": finetuned_metrics.exact_match - baseline_metrics.exact_match,
            "codebleu": finetuned_metrics.codebleu_score - baseline_metrics.codebleu_score,
        }
    }

    if compute_passatk:
        summary["baseline_metrics"]["pass_at_k"] = baseline_passatk
        summary["finetuned_metrics"]["pass_at_k"] = finetuned_passatk

    with open(output_dir / "evaluation_summary.json", 'w') as f:
        json.dump(summary, f, indent=2)

    print(f"\nAll results saved to {output_dir}/")
    print("  - baseline_results.jsonl")
    print("  - finetuned_results.jsonl")
    if compute_passatk:
        print("  - passatk_results.json")
    print("  - evaluation_summary.json")

    print("\n" + "="*80)
    print("EVALUATION COMPLETE!")
    print("="*80)

    return baseline_metrics, finetuned_metrics


def main():
    parser = argparse.ArgumentParser(description="Evaluate fine-tuned model on test set")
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
        "--skip_passatk",
        action="store_true",
        help="Skip pass@k computation"
    )
    parser.add_argument(
        "--output_dir",
        type=str,
        default="./evaluation_results",
        help="Directory to save evaluation results"
    )

    args = parser.parse_args()

    evaluate_on_test_set(
        model_path=args.model_path,
        test_file=args.test_file,
        baseline_model=args.baseline_model,
        compute_passatk=not args.skip_passatk,
        output_dir=args.output_dir
    )


if __name__ == "__main__":
    main()
