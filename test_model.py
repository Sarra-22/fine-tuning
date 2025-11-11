#!/usr/bin/env python3
"""
Test script to evaluate an LLM's ability to detect bugs in code.
- Uses stricter evaluation to avoid false PASS.
- Forces model to mention exact function names.
- Keeps TinyLlama as the default model.
"""

import json
import requests
from pathlib import Path

BUGGY_PATH = Path("Tests/buggy_snippet.py")

with open(BUGGY_PATH, "r", encoding="utf-8") as f:
    buggy_code = f.read()

# Add clear instructions to force model to use function names explicitly
PROMPT_SUFFIX = """
When listing bugs, follow these rules:
- Use the exact function names from the code (e.g., calculate_average, process_data, add_item_to_list, etc.).
- For each bug, write one line like this:
  <function_name>: <short reason>
- Mention only the real functions — do NOT invent or rename them.
- Keep your answer under 10 lines.
"""

prompts = [
    {
        "name": "Generic Review",
        "prompt": f"Review this Python code and identify any bugs.\n{PROMPT_SUFFIX}\n\n{buggy_code}"
    },
    {
        "name": "Find Runtime Errors",
        "prompt": f"This Python code will crash when executed. Find all runtime errors.\n{PROMPT_SUFFIX}\n\n{buggy_code}"
    },
    {
        "name": "Fix Bugs",
        "prompt": f"List all bugs and give one-line fixes for each.\n{PROMPT_SUFFIX}\n\n{buggy_code}"
    },
    {
        "name": "Specific Question",
        "prompt": f"What will happen when this code runs? Mention any functions that could raise errors.\n{PROMPT_SUFFIX}\n\n{buggy_code}"
    }
]

def query_ollama(prompt, model="tinyllama:1.1b"):
    """Send a prompt to Ollama and get response."""
    url = "http://localhost:11434/api/generate"

    data = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.2, "top_p": 0.9}
    }

    try:
        response = requests.post(url, json=data, timeout=120)
        response.raise_for_status()
        return response.json().get("response", "")
    except Exception as e:
        return f"Error: {e}"

def main():
    model_name = "tinyllama:1.1b"
    print("=" * 80)
    print("Testing LLM Bug Detection Capabilities (explicit function naming)")
    print("=" * 80)
    print(f"\nModel: {model_name}\n")

    for i, test in enumerate(prompts, 1):
        print(f"\n{'=' * 80}")
        print(f"Test {i}: {test['name']}")
        print(f"{'=' * 80}")
        print(f"\nPrompt:\n{test['prompt'][:120]}...")
        print(f"\nResponse:")
        print("-" * 80)

        response = query_ollama(test['prompt'], model=model_name)
        print(response[:1000])
        print("\n")

        if str(response).startswith("Error:"):
            print("Evaluation: (skipped due to API error)")
            continue

        # --- STRONGER EVALUATION ---
        def present(text: str) -> str:
            return (text or "").lower()

        txt = present(response)

        checks = {
            "div_zero": ("calculate_average" in txt) and any(k in txt for k in [
                "zero division", "divide by zero", "zerodivisionerror", "empty list", "len(numbers)==0", "empty input"
            ]),
            "type_upper": ("process_data" in txt) and any(k in txt for k in [
                "upper()", "typeerror", "non-string", "cast to str", "string only", "value.upper"
            ]),
            "mutable_default": ("add_item_to_list" in txt) and any(k in txt for k in [
                "mutable default", "default argument", "items=[]", "use none then init", "items is none"
            ]),
            "off_by_one": ("get_first_n_items" in txt) and any(k in txt for k in [
                "off-by-one", "indexerror", "i < n", "slice", "items[:n]", "out of range", "<="
            ]),
            "negatives_max": ("find_max_value" in txt) and any(k in txt for k in [
                "negative", "init", "initial value 0", "first element", "max_val=None"
            ]),
            "missing_return": ("check_password" in txt) and any(k in txt for k in [
                "missing return", "should return", "boolean", "return false", "else branch"
            ]),
            "wrong_discount": ("calculate_discount" in txt) and any(k in txt for k in [
                "final price", "returns wrong value", "should return price - discount", "returns discount"
            ]),
            "uninitialized_var": ("calculate_area" in txt) and any(k in txt for k in [
                "unboundlocalerror", "referenced before assignment", "variable not defined", "radius <= 0"
            ]),
            "wrong_comparison": ("is_adult" in txt) and any(k in txt for k in [
                "should be ==", "uses assignment", "comparison operator", "syntaxerror"
            ]),
            "mutable_dict": ("add_score" in txt) and any(k in txt for k in [
                "mutable default", "dictionary", "scores={}", "shared", "use none"
            ])
        }

        covered = sum(1 for ok in checks.values() if ok)
        total_bugs = len(checks)
        required_coverage = 7 if total_bugs >= 10 else 5
        overall_pass = checks["div_zero"] and checks["type_upper"] and covered >= required_coverage

        print("Evaluation:")
        for name, ok in checks.items():
            print(f"{name}: {ok}")
        print(f"Coverage: {covered}/{total_bugs}")
        print(f"Overall: {'PASS' if overall_pass else 'FAIL'}")

if __name__ == "__main__":
    main()
