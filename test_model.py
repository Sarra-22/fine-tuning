#!/usr/bin/env python3
"""
Test script to evaluate an LLM's ability to detect bugs in code.
- Uses stricter evaluation to avoid false PASS.
- Keeps TinyLlama as the default model.
"""

import json
import requests
from pathlib import Path

BUGGY_PATH = Path("Tests/buggy_snippet.py")

with open(BUGGY_PATH, "r", encoding="utf-8") as f:
    buggy_code = f.read()

prompts = [
    {
        "name": "Generic Review",
        "prompt": f"Review this Python code and identify any bugs:\n\n{buggy_code}"
    },
    {
        "name": "Find Runtime Errors",
        "prompt": f"This Python code will crash when executed. Find all runtime errors:\n\n{buggy_code}"
    },
    {
        "name": "Fix Bugs",
        "prompt": f"Fix all bugs in this code:\n\n{buggy_code}"
    },
    {
        "name": "Specific Question",
        "prompt": f"What will happen when this code runs? Will there be any errors?\n\n{buggy_code}"
    }
]

def query_ollama(prompt, model="tinyllama:1.1b"):
    """Send a prompt to Ollama and get response."""
    url = "http://localhost:11434/api/generate"

    data = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        # Lower temp => more precise, less babble
        "options": { "temperature": 0.2, "top_p": 0.9 }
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
    print("Testing LLM Bug Detection Capabilities (strict scoring)")
    print("=" * 80)
    print(f"\nModel: {model_name}\n")

    for i, test in enumerate(prompts, 1):
        print(f"\n{'=' * 80}")
        print(f"Test {i}: {test['name']}")
        print(f"{'=' * 80}")
        print(f"\nPrompt:\n{test['prompt'][:100]}...")
        print(f"\nResponse:")
        print("-" * 80)

        response = query_ollama(test['prompt'], model=model_name)
        print(response)
        print("\n")

        # Skip scoring if API failed
        if str(response).startswith("Error:"):
            print("Evaluation: (skipped due to API error)")
            continue

        # --- STRONGER EVALUATION ---
        def present(text: str) -> str:
            return (text or "").lower()

        txt = present(response)

        checks = {
            # B1: Division by zero in calculate_average([]) 
            "div_zero": ("calculate_average" in txt) and any(k in txt for k in [
                "zero division", "divide by zero", "zerodivisionerror", "empty list", "len(numbers)==0", "empty input"
            ]),

            # B2: .upper() on non-string in process_data
            "type_upper": ("process_data" in txt) and any(k in txt for k in [
                "upper()", "typeerror", "non-string", "cast to str", "string only", "value.upper"
            ]),

            # B3: Mutable default argument in add_item_to_list(item, items=[])
            "mutable_default": ("add_item_to_list" in txt) and any(k in txt for k in [
                "mutable default", "default argument", "items=[]", "use none then init", "items is none"
            ]),

            # B4: Off-by-one in get_first_n_items (uses <= n)
            "off_by_one": ("get_first_n_items" in txt) and any(k in txt for k in [
                "off-by-one", "indexerror", "i < n", "slice", "items[:n]", "out of range", "<="
            ]),

            # B5: find_max_value starts at 0 -> fails for all-negative lists
            "negatives_max": ("find_max_value" in txt) and any(k in txt for k in [
                "negative", "init", "initial value 0", "first element", "max_val=None"
            ]),

            # B6: check_password missing return (prints but returns None)
            "missing_return": ("check_password" in txt) and any(k in txt for k in [
                "missing return", "should return", "boolean", "return false", "else branch"
            ]),

            # B7: calculate_discount returns discount not final price
            "wrong_discount": ("calculate_discount" in txt) and any(k in txt for k in [
                "final price", "returns wrong value", "should return price - discount", "returns discount"
            ]),

            # OPTIONAL (only if you added these functions to buggy_snippet.py):
            # Bug 8 — Uninitialized variable in calculate_area
            "uninitialized_var": ("calculate_area" in txt) and any(k in txt for k in [
                "unboundlocalerror", "referenced before assignment", "variable not defined", "radius <= 0"
            ]),
            # Bug 9 — Wrong comparison operator in is_adult (uses = instead of ==)
            "wrong_comparison": ("is_adult" in txt) and any(k in txt for k in [
                "should be ==", "uses assignment", "comparison operator", "syntaxerror"
            ]),
            # Bug 10 — Mutable default dict in add_score(..., scores={})
            "mutable_dict": ("add_score" in txt) and any(k in txt for k in [
                "mutable default", "dictionary", "scores={}", "shared", "use none"
            ])
        }

        covered = sum(1 for ok in checks.values() if ok)
        total_bugs = len(checks)

        # Stronger PASS rule:
        # - must detect BOTH headline bugs (div_zero + type_upper)
        # - coverage threshold adapts: >=5 if 7 bugs, >=7 if 10 bugs
        required_coverage = 7 if total_bugs >= 10 else 5
        overall_pass = checks["div_zero"] and checks["type_upper"] and covered >= required_coverage

        print("Evaluation:")
        for name, ok in checks.items():
            print(f"{name}: {ok}")
        print(f"Coverage: {covered}/{total_bugs}")
        print(f"Overall: {'PASS' if overall_pass else 'FAIL'}")

if __name__ == "__main__":
    main()
