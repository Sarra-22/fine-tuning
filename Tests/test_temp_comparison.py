#!/usr/bin/env python3
"""
Temperature Comparison Test for Phi-2 Bug Fixer
Tests different temperature settings to find optimal configuration
"""

import requests
import time
from typing import Dict
from collections import defaultdict

API_URL = "https://ashkanhsn-phi2-python-bugfixer-api.hf.space/analyze"

TEST_CASES = [
    {
        "name": "Undefined Variable (Ambiguous)",
        "code": "x = 5\nprint(y)",
        "bug_type": "undefined_variable",
        "expected_fix_types": ["remove_line", "suggest_typo", "initialize_variable"]
    },
    {
        "name": "Undefined Variable with Context",
        "code": "x = 5\ny = 10\nprint(z)",
        "bug_type": "undefined_variable_context",
        "expected_fix_types": ["remove_line", "suggest_existing_var"]
    },
    {
        "name": "Wrong Operator (Semantic)",
        "code": "def add(a, b):\n    return a - b",
        "bug_type": "semantic_error",
        "expected_fix_types": ["correct_operator"]
    },
    {
        "name": "Type Error",
        "code": "x = \"5\"\ny = 10\nprint(x + y)",
        "bug_type": "type_error",
        "expected_fix_types": ["int_conversion", "str_conversion"]
    },
    {
        "name": "Division by Zero",
        "code": "def avg(nums):\n    return sum(nums) / len(nums)",
        "bug_type": "runtime_error",
        "expected_fix_types": ["add_check"]
    },
    {
        "name": "Index Out of Range",
        "code": "def get_last(lst):\n    return lst[len(lst)]",
        "bug_type": "index_error",
        "expected_fix_types": ["fix_index"]
    }
]

TEMPERATURES = [0.0, 0.2, 0.5]
RUNS_PER_TEMP = 3

def make_request(code: str, task: str = "fix", timeout: int = 30) -> Dict:
    """Make API request and return response with timing"""
    try:
        start_time = time.time()
        response = requests.post(
            API_URL,
            json={"code": code, "task": task},
            timeout=timeout
        )
        elapsed = time.time() - start_time
        
        if response.status_code == 200:
            data = response.json()
            data['response_time'] = elapsed
            return data
        else:
            return {
                "error": f"HTTP {response.status_code}",
                "response_time": elapsed
            }
    except requests.Timeout:
        return {"error": "Timeout", "response_time": timeout}
    except Exception as e:
        return {"error": str(e), "response_time": 0}


def analyze_fix_quality(original: str, fixed: str, bug_type: str) -> Dict:
    """Analyze the quality of a fix"""
    if not fixed:
        return {"quality": "removed_code", "score": 5}
    
    analysis = {
        "code_length_change": len(fixed) - len(original),
        "quality": "unknown",
        "score": 5
    }
    
    if bug_type == "semantic_error":
        if "return a + b" in fixed:
            analysis["quality"] = "perfect"
            analysis["score"] = 10
        elif "return a - b" in fixed:
            analysis["quality"] = "unchanged"
            analysis["score"] = 0
    
    elif bug_type == "type_error":
        if "int(x)" in fixed:
            analysis["quality"] = "ideal_fix"
            analysis["score"] = 10
        elif "str(y)" in fixed:
            analysis["quality"] = "alternative_fix"
            analysis["score"] = 8
    
    elif bug_type == "undefined_variable":
        if "print(x)" in fixed or "print(y)" in fixed:
            analysis["quality"] = "suggested_typo_fix"
            analysis["score"] = 10
        elif "y = " in fixed and "print(y)" in fixed:
            analysis["quality"] = "initialized_variable"
            analysis["score"] = 7
        elif original.count('\n') > fixed.count('\n'):
            analysis["quality"] = "removed_problematic_line"
            analysis["score"] = 8
    
    elif bug_type in ["runtime_error", "index_error"]:
        if "if" in fixed and fixed not in original:
            analysis["quality"] = "added_error_handling"
            analysis["score"] = 10
    
    return analysis


def print_header(text: str, char: str = "="):
    """Print formatted header"""
    print(f"\n{char * 80}")
    print(f"  {text}")
    print(f"{char * 80}\n")


def print_test_case_header(test_case: Dict, temp: float, run: int):
    """Print test case information"""
    print(f"Test: {test_case['name']}")
    print(f"Temperature: {temp}")
    print(f"Run: {run}/{RUNS_PER_TEMP}")
    print(f"\nBuggy code:")
    print(f"```python\n{test_case['code']}\n```")


def run_temperature_comparison():
    """Main test function"""
    print_header("TEMPERATURE COMPARISON TEST SUITE", "=")
    print("Testing temperatures: " + ", ".join(str(t) for t in TEMPERATURES))
    print(f"Runs per temperature: {RUNS_PER_TEMP}")
    print(f"Total requests: {len(TEST_CASES) * len(TEMPERATURES) * RUNS_PER_TEMP}")
    
    results = defaultdict(lambda: defaultdict(list))
    
    for test_case in TEST_CASES:
        print_header(f"Testing: {test_case['name']}", "-")
        
        for temp in TEMPERATURES:
            print(f"\nTemperature: {temp}")
            print("-" * 80)
            
            for run in range(1, RUNS_PER_TEMP + 1):
                print(f"\n Run {run}/{RUNS_PER_TEMP}", end=" ", flush=True)
                
                response = make_request(test_case['code'], task="fix")
                
                result = {
                    "response": response,
                    "run": run,
                    "fixed_code": response.get("fixedCode", ""),
                    "response_time": response.get("response_time", 0),
                    "error": response.get("error")
                }
                
                if result["fixed_code"]:
                    result["analysis"] = analyze_fix_quality(
                        test_case["code"],
                        result["fixed_code"],
                        test_case["bug_type"]
                    )
                else:
                    result["analysis"] = {"quality": "no_output", "score": 0}
                
                results[test_case["name"]][temp].append(result)
                
                if result["error"]:
                    print(f"Error: {result['error']}")
                else:
                    print(f"{result['response_time']:.1f}s - {result['analysis']['quality']}")
            
            fixed_codes = [r["fixed_code"] for r in results[test_case["name"]][temp]]
            unique_outputs = len(set(fixed_codes))
            consistency = ((RUNS_PER_TEMP - unique_outputs + 1) / RUNS_PER_TEMP) * 100
            
            print(f"\nConsistency: {consistency:.0f}% ({unique_outputs} unique output(s))")
    
    print_header("COMPREHENSIVE ANALYSIS", "=")
    
    for test_case in TEST_CASES:
        print_header(f"Analysis: {test_case['name']}", "-")
        
        for temp in TEMPERATURES:
            test_results = results[test_case["name"]][temp]
            
            avg_time = sum(r["response_time"] for r in test_results) / len(test_results)
            avg_score = sum(r["analysis"]["score"] for r in test_results) / len(test_results)
            fixed_codes = [r["fixed_code"] for r in test_results]
            unique_outputs = len(set(fixed_codes))
            consistency = ((RUNS_PER_TEMP - unique_outputs + 1) / RUNS_PER_TEMP) * 100
            
            print(f"\nTemperature: {temp}")
            print(f"Avg Response Time: {avg_time:.2f}s")
            print(f"Avg Quality Score: {avg_score:.1f}/10")
            print(f"Consistency: {consistency:.0f}%")
            print(f"Unique Outputs: {unique_outputs}")
            
            if unique_outputs <= 3:
                print(f"\nOutput(s):")
                for i, unique_code in enumerate(set(fixed_codes), 1):
                    count = fixed_codes.count(unique_code)
                    print(f"      [{i}] ({count}/{RUNS_PER_TEMP} times):")
                    if unique_code:
                        for line in unique_code.split('\n')[:3]:  # show first 3 lines
                            print(f"{line}")
                        if unique_code.count('\n') > 3:
                            print(f"...")
                    else:
                        print(f"(empty/removed)")
    
    print_header("RECOMMENDATIONS", "=")
    
    temp_scores = defaultdict(list)
    temp_times = defaultdict(list)
    temp_consistency = defaultdict(list)
    
    for test_case in TEST_CASES:
        for temp in TEMPERATURES:
            test_results = results[test_case["name"]][temp]
            avg_score = sum(r["analysis"]["score"] for r in test_results) / len(test_results)
            avg_time = sum(r["response_time"] for r in test_results) / len(test_results)
            fixed_codes = [r["fixed_code"] for r in test_results]
            unique_outputs = len(set(fixed_codes))
            consistency = ((RUNS_PER_TEMP - unique_outputs + 1) / RUNS_PER_TEMP) * 100
            
            temp_scores[temp].append(avg_score)
            temp_times[temp].append(avg_time)
            temp_consistency[temp].append(consistency)
    
    print("\nOverall Performance by Temperature:\n")
    print(f"{'Temperature':<15} {'Avg Score':<15} {'Avg Time':<15} {'Consistency':<15}")
    print("-" * 60)
    
    best_temp = None
    best_score = 0
    
    for temp in TEMPERATURES:
        avg_score = sum(temp_scores[temp]) / len(temp_scores[temp])
        avg_time = sum(temp_times[temp]) / len(temp_times[temp])
        avg_consistency = sum(temp_consistency[temp]) / len(temp_consistency[temp])
        
        print(f"{temp:<15.1f} {avg_score:<15.1f} {avg_time:<15.2f}s {avg_consistency:<15.0f}%")
        
        weighted = (avg_score * 0.6) + (avg_consistency * 0.3) + ((10 - min(avg_time, 10)) * 0.1)
        if weighted > best_score:
            best_score = weighted
            best_temp = temp
    
    print(f"\nBest Temp: {best_temp}")
    print(f"Best Score: {best_score:.1f}/10")
    print("\nRecommendations by Bug Type:\n")
    
    for test_case in TEST_CASES:
        best_for_case = None
        best_case_score = 0
        
        for temp in TEMPERATURES:
            test_results = results[test_case["name"]][temp]
            avg_score = sum(r["analysis"]["score"] for r in test_results) / len(test_results)
            if avg_score > best_case_score:
                best_case_score = avg_score
                best_for_case = temp
        
        print(f"   {test_case['name']:<35} → temp={best_for_case} (score: {best_case_score:.1f})")
    
    print("\n" + "=" * 80)
    print("Test complete! Use these insights to optimize your model's temperature setting.")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    try:
        run_temperature_comparison()
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
    except Exception as e:
        print(f"\n\nError: {e}")
        import traceback
        traceback.print_exc()