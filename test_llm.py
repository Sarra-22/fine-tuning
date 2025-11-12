#!/usr/bin/env python3
"""
Test script to evaluate LLM's ability to detect bugs in code.
Supports both local Ollama and Hugging Face API.
"""

import json
import requests
import os

# =============================================================================
# CONFIGURATION
# =============================================================================

# Choose backend: "ollama" or "huggingface"
BACKEND = "huggingface"

# Ollama configuration
OLLAMA_MODEL = "tinyllama:1.1b" # add a model here which is already downloaded locally
OLLAMA_URL = "http://localhost:11434/api/generate"

# Hugging Face configuration
HF_API_KEY = os.getenv("HF_API_KEY", "")  # Set via: export HF_API_KEY="your_key_here"
HF_MODEL = "Qwen/Qwen2.5-Coder-0.5B-Instruct"  # Set model from Hugging Face
HF_URL = f"https://api-inference.huggingface.co/models/{HF_MODEL}"

# =============================================================================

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

def query_ollama(prompt, model=OLLAMA_MODEL):
    """Send a prompt to Ollama and get response."""
    data = {
        "model": model,
        "prompt": prompt,
        "stream": False
    }

    try:
        response = requests.post(OLLAMA_URL, json=data)
        response.raise_for_status()
        return response.json()["response"]
    except Exception as e:
        return f"Error: {e}"


def query_huggingface(prompt, model=HF_MODEL):
    """Send a prompt to Hugging Face Inference API and get response."""
    if not HF_API_KEY:
        return "Error: HF_API_KEY not set. Run: export HF_API_KEY='your_key_here'"

    headers = {
        "Authorization": f"Bearer {HF_API_KEY}"
    }

    data = {
        "inputs": prompt,
        "parameters": {
            "max_new_tokens": 500,
            "temperature": 0.7,
            "return_full_text": False
        }
    }

    try:
        response = requests.post(HF_URL, headers=headers, json=data)
        response.raise_for_status()
        result = response.json()

        if isinstance(result, list) and len(result) > 0:
            return result[0].get("generated_text", str(result))
        elif isinstance(result, dict):
            return result.get("generated_text", str(result))
        else:
            return str(result)
    except Exception as e:
        return f"Error: {e}"


def query_model(prompt):
    """Query the configured model backend."""
    if BACKEND == "ollama":
        return query_ollama(prompt)
    elif BACKEND == "huggingface":
        return query_huggingface(prompt)
    else:
        return f"Error: Unknown backend '{BACKEND}'"

def main():
    print("=" * 80)
    print("Testing LLM Bug Detection Capabilities")
    print("=" * 80)

    if BACKEND == "ollama":
        print(f"\nBackend: Ollama (Local)")
        print(f"Model: {OLLAMA_MODEL}\n")
    elif BACKEND == "huggingface":
        print(f"\nBackend: Hugging Face API")
        print(f"Model: {HF_MODEL}\n")
    else:
        print(f"\nBackend: {BACKEND}\n")

    for i, test in enumerate(prompts, 1):
        print(f"\n{'=' * 80}")
        print(f"Test {i}: {test['name']}")
        print(f"{'=' * 80}")
        print(f"\nPrompt:\n{test['prompt'][:100]}...")
        print(f"\nResponse:")
        print("-" * 80)

        response = query_model(test['prompt'])
        print(response)
        print("\n")

        mentions_division = "division" in response.lower() or "divide by zero" in response.lower() or "zerodivision" in response.lower()
        mentions_type = "type" in response.lower() or "upper" in response.lower() or "string" in response.lower() or "integer" in response.lower()

        print("Evaluation:")
        print(f"Detected division by zero: {mentions_division}")
        print(f"Detected type error: {mentions_type}")
        print(f"Overall: {'PASS' if (mentions_division and mentions_type) else 'FAIL'}")


if __name__ == "__main__":
    main()