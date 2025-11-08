#!/usr/bin/env python3
"""
Test script to evaluate LLM's ability to detect bugs in code.
"""

import json
import requests

with open('Tests/buggy_snippet.py', 'r') as f:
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
        "stream": False
    }

    try:
        response = requests.post(url, json=data)
        response.raise_for_status()
        return response.json()["response"]
    except Exception as e:
        return f"Error: {e}"

def main():
    print("=" * 80)
    print("Testing LLM Bug Detection Capabilities")
    print("=" * 80)
    print(f"\nModel: tinyllama:1.1b\n")

    for i, test in enumerate(prompts, 1):
        print(f"\n{'=' * 80}")
        print(f"Test {i}: {test['name']}")
        print(f"{'=' * 80}")
        print(f"\nPrompt:\n{test['prompt'][:100]}...")
        print(f"\nResponse:")
        print("-" * 80)

        response = query_ollama(test['prompt'])
        print(response)
        print("\n")

        # Simple evaluation - check if it mentions the bugs
        mentions_division = "division" in response.lower() or "divide by zero" in response.lower() or "zerodivision" in response.lower()
        mentions_type = "type" in response.lower() or "upper" in response.lower() or "string" in response.lower() or "integer" in response.lower()

        print("Evaluation:")
        print(f"Detected division by zero: {mentions_division}")
        print(f"Detected type error: {mentions_type}")
        print(f"Overall: {'PASS' if (mentions_division and mentions_type) else 'FAIL'}")


if __name__ == "__main__":
    main()