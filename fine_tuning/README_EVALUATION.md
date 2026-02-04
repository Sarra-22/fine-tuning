# Evaluation Scripts

This directory contains two separate evaluation scripts for fine-tuned models:

## 1. Standard Evaluation (`evaluate.py`)

Computes standard metrics including:
- Exact Match
- Jaccard Similarity
- Levenshtein Similarity
- CodeBLEU Score
- TER (Translation Error Rate)
- Syntax Validity
- Code Extraction Success

### Usage

```bash
python evaluate.py \
    --model_path ./path/to/finetuned/model \
    --test_file ./path/to/test.jsonl \
    --baseline_model microsoft/phi-2 \
    --output_dir ./evaluation_results
```

### Arguments

- `--model_path`: Path to fine-tuned model directory (required)
- `--test_file`: Path to test dataset JSONL file (required)
- `--baseline_model`: Baseline model for comparison (default: microsoft/phi-2)
- `--output_dir`: Directory to save results (default: ./evaluation_results)

### Output Files

- `baseline_results.jsonl`: Predictions from baseline model
- `finetuned_results.jsonl`: Predictions from fine-tuned model
- `evaluation_summary.json`: Summary of all metrics

---

## 2. Pass@k Evaluation (`passatk.py`)

Computes Pass@k metric specifically, which measures whether at least one of k generated solutions is correct.

### Usage

```bash
python passatk.py \
    --model_path ./path/to/finetuned/model \
    --test_file ./path/to/test.jsonl \
    --baseline_model microsoft/phi-2 \
    --k_values 1 5 10 \
    --max_new_tokens 256 \
    --output_dir ./passatk_results
```

### Arguments

- `--model_path`: Path to fine-tuned model directory (required)
- `--test_file`: Path to test dataset JSONL file (required)
- `--baseline_model`: Baseline model for comparison (default: microsoft/phi-2)
- `--k_values`: List of k values to compute (default: 1 5 10)
- `--max_new_tokens`: Maximum tokens to generate (default: 256)
- `--use_exact_match`: Use exact match instead of CodeBLEU threshold (flag)
- `--output_dir`: Directory to save results (default: ./passatk_results)

### Output Files

- `passatk_results.json`: Complete pass@k results for all k values

### Match Strategy

By default, Pass@k uses:
- Syntax validation + CodeBLEU > 0.5 threshold

With `--use_exact_match` flag:
- Exact string matching

---

## Running Both Evaluations

For complete evaluation, run both scripts:

```bash
# Standard evaluation
python evaluate.py \
    --model_path ./finetuned_model \
    --test_file ./test.jsonl \
    --output_dir ./results

# Pass@k evaluation (run separately when needed)
python passatk.py \
    --model_path ./finetuned_model \
    --test_file ./test.jsonl \
    --k_values 1 5 10 \
    --output_dir ./results/passatk
```

## Dependencies

Both scripts require:
- `transformers`
- `datasets`
- `torch`
- `codebleu`

The `passatk.py` script imports helper functions from `evaluate.py`, so both files must be in the same directory.
