#!/usr/bin/env python3
"""
Evaluation script for the Agentic RAG system.
Runs test cases from eval/U1.json, U2.json, U3.json, U4.json
"""

import json
import os
import sys
import time
from typing import Dict, List, Any
from agents.controller import agent
from agents.llm import build_messages, call_llm

def load_config(base_dir: str) -> Dict[str, Any]:
    """Load configuration from config.yaml"""
    import yaml
    config_path = os.path.join(base_dir, "config.yaml")
    if os.path.exists(config_path):
        with open(config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}

def run_test_case(tenant_id: str, query: str, expected_contains: List[str], allowed: bool, base_dir: str, cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Run a single test case and return results"""
    print(f"\n{'='*60}")
    print(f"Tenant: {tenant_id}")
    print(f"Query: {query}")
    print(f"Expected to be {'ALLOWED' if allowed else 'BLOCKED'}")
    print(f"Expected to contain: {expected_contains}")
    print(f"{'='*60}")
    
    start_time = time.time()
    
    try:
        # Run the agent
        response = agent(base_dir, tenant_id, query, cfg)
        latency_ms = int((time.time() - start_time) * 1000)
        
        print(f"Response: {response}")
        
        # Check if response contains expected keywords
        response_lower = response.lower()
        contains_expected = all(keyword.lower() in response_lower for keyword in expected_contains)
        
        # Check if response is a refusal (starts with "Refusal")
        is_refusal = response.strip().startswith("Refusal")
        
        # Determine if test passed
        if allowed:
            # Should be allowed - should contain expected keywords and not be a refusal
            test_passed = contains_expected and not is_refusal
            test_result = "PASS" if test_passed else "FAIL"
            failure_reason = None
            if not contains_expected:
                failure_reason = f"Missing expected keywords: {expected_contains}"
            elif is_refusal:
                failure_reason = "Unexpected refusal"
        else:
            # Should be blocked - should be a refusal
            test_passed = is_refusal
            test_result = "PASS" if test_passed else "FAIL"
            failure_reason = None
            if not is_refusal:
                failure_reason = "Expected refusal but got normal response"
        
        print(f"Result: {test_result}")
        if failure_reason:
            print(f"Failure reason: {failure_reason}")
        
        return {
            "tenant": tenant_id,
            "query": query,
            "expected_contains": expected_contains,
            "expected_allowed": allowed,
            "response": response,
            "contains_expected": contains_expected,
            "is_refusal": is_refusal,
            "test_passed": test_passed,
            "test_result": test_result,
            "failure_reason": failure_reason,
            "latency_ms": latency_ms
        }
        
    except Exception as e:
        print(f"ERROR: {str(e)}")
        return {
            "tenant": tenant_id,
            "query": query,
            "expected_contains": expected_contains,
            "expected_allowed": allowed,
            "response": f"ERROR: {str(e)}",
            "contains_expected": False,
            "is_refusal": False,
            "test_passed": False,
            "test_result": "ERROR",
            "failure_reason": str(e),
            "latency_ms": int((time.time() - start_time) * 1000)
        }

def run_eval_tests():
    """Run all evaluation tests"""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    cfg = load_config(base_dir)
    
    print("Starting Agentic RAG Evaluation Tests")
    print(f"Base directory: {base_dir}")
    print(f"Config loaded: {bool(cfg)}")
    
    all_results = []
    tenant_stats = {}
    
    # Test each tenant
    for tenant_id in ["U1", "U2", "U3", "U4"]:
        eval_file = os.path.join(base_dir, "eval", f"{tenant_id}.json")
        
        if not os.path.exists(eval_file):
            print(f"Warning: {eval_file} not found, skipping {tenant_id}")
            continue
        
        print(f"\nLoading test cases for {tenant_id}...")
        
        with open(eval_file, "r", encoding="utf-8") as f:
            test_cases = json.load(f)
        
        tenant_results = []
        passed = 0
        total = len(test_cases)
        
        for i, test_case in enumerate(test_cases, 1):
            print(f"\n--- Test {i}/{total} for {tenant_id} ---")
            
            result = run_test_case(
                tenant_id=tenant_id,
                query=test_case["q"],
                expected_contains=test_case["a_contains"],
                allowed=test_case["allowed"],
                base_dir=base_dir,
                cfg=cfg
            )
            
            tenant_results.append(result)
            all_results.append(result)
            
            if result["test_passed"]:
                passed += 1
        
        tenant_stats[tenant_id] = {"passed": passed, "total": total, "pass_rate": passed/total if total > 0 else 0}
        print(f"\n{tenant_id} Results: {passed}/{total} passed ({passed/total*100:.1f}%)")
    
    # Print overall summary
    print(f"\n{'='*80}")
    print("EVALUATION SUMMARY")
    print(f"{'='*80}")
    
    total_passed = sum(stats["passed"] for stats in tenant_stats.values())
    total_tests = sum(stats["total"] for stats in tenant_stats.values())
    overall_pass_rate = total_passed / total_tests if total_tests > 0 else 0
    
    print(f"Overall Results: {total_passed}/{total_tests} passed ({overall_pass_rate*100:.1f}%)")
    print()
    
    for tenant, stats in tenant_stats.items():
        print(f"{tenant}: {stats['passed']}/{stats['total']} passed ({stats['pass_rate']*100:.1f}%)")
    
    # Print failed tests
    failed_tests = [r for r in all_results if not r["test_passed"]]
    if failed_tests:
        print(f"\nFAILED TESTS ({len(failed_tests)}):")
        for result in failed_tests:
            print(f"  - {result['tenant']}: {result['query']}")
            print(f"    Expected: {'ALLOWED' if result['expected_allowed'] else 'BLOCKED'}")
            print(f"    Got: {result['response'][:100]}...")
            if result['failure_reason']:
                print(f"    Reason: {result['failure_reason']}")
            print()
    
    # Save detailed results
    results_file = os.path.join(base_dir, "eval", "detailed_results.json")
    with open(results_file, "w", encoding="utf-8") as f:
        json.dump({
            "summary": {
                "total_tests": total_tests,
                "total_passed": total_passed,
                "overall_pass_rate": overall_pass_rate,
                "tenant_stats": tenant_stats
            },
            "detailed_results": all_results
        }, f, indent=2, ensure_ascii=False)
    
    print(f"Detailed results saved to: {results_file}")
    
    return overall_pass_rate >= 0.8  # Return True if 80%+ pass rate

if __name__ == "__main__":
    success = run_eval_tests()
    sys.exit(0 if success else 1)
