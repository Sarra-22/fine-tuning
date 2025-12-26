"""
Evaluation functions for bug-fixing model.
This module provides functions for generating predictions, computing metrics, and running evaluations on test datasets.
"""

import re
import json
import torch
from dataclasses import dataclass
from collections import defaultdict
from typing import List, Dict, Tuple
from datasets import Dataset
from transformers import AutoModelForCausalLM, AutoTokenizer
from codebleu import calc_codebleu

from config import EvaluationConfig


@dataclass
class EvaluationMetrics:
    """container for evaluation metrics."""
    total_examples: int = 0
    exact_match: float = 0.0
    jaccard_similarity: float = 0.0
    levenshtein_similarity: float = 0.0
    codebleu_score: float = 0.0
    avg_response_length: float = 0.0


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
    """generate response from the model for a given instruction"""
    
    prompt = f"""### instruction:
{instruction}

### output:
"""

    # Ensure pad token exists
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    # Detect context window
    context = getattr(model.config, "max_position_embeddings", None)
    if context is None:
        tmax = getattr(tokenizer, "model_max_length", 2048)
        context = tmax if (isinstance(tmax, int) and tmax < 100000) else 2048

    # Reserve space for generation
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
        # include sampling params when sampling
        gen_kwargs["top_p"] = top_p
        if temperature is not None:
            gen_kwargs["temperature"] = temperature

    with torch.no_grad():
        outputs = model.generate(**inputs, **gen_kwargs)

    decoded = tokenizer.decode(outputs[0], skip_special_tokens=True)

    # Keep only the part after the output header
    if "### output:" in decoded:
        decoded = decoded.split("### output:")[-1].strip()

    return decoded


def tokenize_code(text: str) -> List[str]:
    """Code-aware tokenization that splits on whitespace and punctuation"""
    tokens = re.findall(r'\w+|[^\w\s]', text)
    return [t.lower() for t in tokens if t.strip()]


def compute_jaccard_similarity(pred: str, ref: str) -> float:
    """ 
    compute Jaccard similarity between two code snippets.
    Jaccard = |intersection| / |union|
    """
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
    """compute the Levenshtein distance between two strings"""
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
    """
    Compute normalized Levenshtein similarity (1 - distance/max_length).
    Returns a value between 0 and 1, where 1 is identical.
    """
    distance = compute_levenshtein_distance(pred, ref)
    max_len = max(len(pred), len(ref))

    if max_len == 0:
        return 1.0

    return 1.0 - (distance / max_len)


def compute_codebleu(predictions: List[str], references: List[str]) -> float:
    """
    Compute CodeBLEU score for code similarity.
    This is a simplified implementation that combines:
    - n-gram matching (BLEU-like)
    - Weighted keyword matching
    - Token-level similarity
    """
    try:
        result = calc_codebleu(references, predictions, lang="python", weights=(0.25, 0.25, 0.25, 0.25))
        return result['codebleu']
    except ImportError:
        # Fallback to simplified version if codebleu package not available
        return compute_simplified_codebleu(predictions, references)


def compute_simplified_codebleu(predictions: List[str], references: List[str]) -> float:
    """
    Simplified CodeBLEU when the package is not available.
    Uses n-gram overlap with code-aware tokenization.
    """
    total_score = 0.0

    for pred, ref in zip(predictions, references):
        pred_tokens = tokenize_code(pred)
        ref_tokens = tokenize_code(ref)

        # Unigram precision
        pred_set = set(pred_tokens)
        ref_set = set(ref_tokens)
        if len(pred_set) > 0:
            unigram_precision = len(pred_set & ref_set) / len(pred_set)
        else:
            unigram_precision = 0.0

        # Bigram precision
        pred_bigrams = set(zip(pred_tokens[:-1], pred_tokens[1:])) if len(pred_tokens) > 1 else set()
        ref_bigrams = set(zip(ref_tokens[:-1], ref_tokens[1:])) if len(ref_tokens) > 1 else set()
        if len(pred_bigrams) > 0:
            bigram_precision = len(pred_bigrams & ref_bigrams) / len(pred_bigrams)
        else:
            bigram_precision = 0.0

        # Combine with weights
        score = 0.5 * unigram_precision + 0.5 * bigram_precision
        total_score += score

    return total_score / len(predictions) if predictions else 0.0


def compute_metrics(predictions: List[str], references: List[str]) -> EvaluationMetrics:
    """
    compute comprehensive evaluation metrics with code-focused similarity

    args:
        predictions: List of model predictions
        references: List of ground truth references

    returns:
        EvaluationMetrics object with all metrics
    """
    metrics = EvaluationMetrics()
    metrics.total_examples = len(predictions)

    exact_matches = 0
    total_jaccard = 0.0
    total_levenshtein = 0.0
    total_length = 0

    for pred, ref in zip(predictions, references):
        # Exact match
        if pred.strip() == ref.strip():
            exact_matches += 1

        # Jaccard similarity
        total_jaccard += compute_jaccard_similarity(pred, ref)

        # Normalized Levenshtein similarity
        total_levenshtein += compute_normalized_levenshtein(pred, ref)

        # Response length
        total_length += len(pred)

    metrics.exact_match = exact_matches / len(predictions) if predictions else 0
    metrics.jaccard_similarity = total_jaccard / len(predictions) if predictions else 0
    metrics.levenshtein_similarity = total_levenshtein / len(predictions) if predictions else 0
    metrics.avg_response_length = total_length / len(predictions) if predictions else 0

    # Compute CodeBLEU score for all predictions
    metrics.codebleu_score = compute_codebleu(predictions, references)

    return metrics


def run_evaluation(
    model: AutoModelForCausalLM,
    tokenizer: AutoTokenizer,
    test_dataset: Dataset,
    eval_config: EvaluationConfig,
    output_file: str = None,
    description: str = "Evaluation"
) -> Tuple[List[str], List[str], EvaluationMetrics]:
    """
    run evaluation on a test dataset.
    returns: Tuple of (predictions, references, metrics)
    """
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

    # Compute metrics
    metrics = compute_metrics(predictions, references)

    # Save results if output file specified
    if output_file:
        with open(output_file, 'w', encoding='utf-8') as f:
            for i, (pred, ref) in enumerate(zip(predictions, references)):
                f.write(json.dumps({
                    "example_id": i,
                    "prediction": pred,
                    "reference": ref
                }, ensure_ascii=False) + '\n')
        print(f"Saved results to {output_file}")

    print("=" * 80 + "\n")

    return predictions, references, metrics


def print_metrics(
    metrics: EvaluationMetrics,
    title: str = "Evaluation Results"
):
    print("=" * 80)
    print(title.upper())
    print("=" * 80)
    print(f"\nTotal Examples: {metrics.total_examples}")
    print(f"\nExact Match:")
    print(f"  Exact Match: {metrics.exact_match * 100:.2f}%")
    print(f"\nCode Similarity Metrics:")
    print(f"  Jaccard Similarity: {metrics.jaccard_similarity * 100:.2f}%")
    print(f"  Levenshtein Similarity: {metrics.levenshtein_similarity * 100:.2f}%")
    print(f"  CodeBLEU Score: {metrics.codebleu_score * 100:.2f}%")
    print(f"\nResponse Quality (Sanity Check):")
    print(f"  Average Response Length: {metrics.avg_response_length:.0f} characters")

    print("=" * 80 + "\n")


def compare_metrics(
    baseline_metrics: EvaluationMetrics,
    finetuned_metrics: EvaluationMetrics,
    title: str = "Baseline vs Fine-tuned Comparison"
):
    """comparison between baseline and fine-tuned metrics"""

    print("=" * 80)
    print(title.upper())
    print("=" * 80)
    print(f"\nTotal Examples: {baseline_metrics.total_examples}")

    print(f"\n{'Metric':<35} {'Baseline':<15} {'Fine-tuned':<15} {'Improvement':<15}")
    print("-" * 80)

    # Exact Match
    baseline_em = baseline_metrics.exact_match * 100
    finetuned_em = finetuned_metrics.exact_match * 100
    improvement_em = finetuned_em - baseline_em
    print(f"{'Exact Match':<35} {baseline_em:>6.2f}% {finetuned_em:>13.2f}% {improvement_em:>13.2f}%")

    # Jaccard Similarity
    baseline_js = baseline_metrics.jaccard_similarity * 100
    finetuned_js = finetuned_metrics.jaccard_similarity * 100
    improvement_js = finetuned_js - baseline_js
    print(f"{'Jaccard Similarity':<35} {baseline_js:>6.2f}% {finetuned_js:>13.2f}% {improvement_js:>13.2f}%")

    # Levenshtein Similarity
    baseline_ls = baseline_metrics.levenshtein_similarity * 100
    finetuned_ls = finetuned_metrics.levenshtein_similarity * 100
    improvement_ls = finetuned_ls - baseline_ls
    print(f"{'Levenshtein Similarity':<35} {baseline_ls:>6.2f}% {finetuned_ls:>13.2f}% {improvement_ls:>13.2f}%")

    # CodeBLEU Score
    baseline_cb = baseline_metrics.codebleu_score * 100
    finetuned_cb = finetuned_metrics.codebleu_score * 100
    improvement_cb = finetuned_cb - baseline_cb
    print(f"{'CodeBLEU Score':<35} {baseline_cb:>6.2f}% {finetuned_cb:>13.2f}% {improvement_cb:>13.2f}%")

    # Response Length
    baseline_rl = baseline_metrics.avg_response_length
    finetuned_rl = finetuned_metrics.avg_response_length
    improvement_rl = finetuned_rl - baseline_rl
    print(f"{'Avg Response Length (chars)':<35} {baseline_rl:>6.0f} {finetuned_rl:>17.0f} {improvement_rl:>13.0f}")

    print("\n" + "=" * 80)

    # Overall improvement assessment
    avg_improvement = (improvement_js + improvement_ls + improvement_cb) / 3
    if improvement_em > 0 or avg_improvement > 0:
        print("\nFine-tuned model shows improvement!")
    else:
        print("\nFine-tuned model may need more training or different hyperparameters")

    print("=" * 80 + "\n")


if __name__ == "__main__":
    print("Evaluate module - functions for model evaluation")
    print("\nAvailable functions:")
    print("  - generate_response(): Generate model predictions")
    print("  - compute_metrics(): Calculate code-focused evaluation metrics")
    print("  - run_evaluation(): Run full evaluation on dataset")
    print("  - print_metrics(): Print formatted metrics")
    print("  - compare_metrics(): Compare baseline vs fine-tuned")
    print("\nCode Similarity Metrics:")
    print("  - Jaccard Similarity: Token set overlap")
    print("  - Levenshtein Similarity: Normalized edit distance")
    print("  - CodeBLEU: Code-aware BLEU with AST analysis")
