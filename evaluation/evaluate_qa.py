"""Regulatory Q&A development/regression evaluation, not legal certification.

Run from the GovernAI repository root:
    python -m evaluation.evaluate_qa
Uses the live configured LLM and knowledge base (API charges may apply).
"""
import argparse
import json
import statistics
import time
from datetime import datetime, timezone
from uuid import uuid4

from evaluation.qa_test_cases import QA_TEST_CASES
from src.config import BASE_DIR, OPENAI_MODEL
from src.regulatory_metadata import get_regulatory_metadata
from src.regulatory_qa import answer_regulatory_question, extract_explicit_provisions


RESULTS_DIR = BASE_DIR / "evaluation" / "results"
PASS_STATUS = "No detected verification issues"


def now():
    return datetime.now(timezone.utc).isoformat()


def normalized(provisions):
    """Reuse the production provision parser, preserving letter suffixes."""
    return {
        item.upper()
        for provision in provisions
        for item in extract_explicit_provisions(str(provision))
    }


def score_case(case, response, elapsed):
    answer = response["structured_response"]
    verification = response["verification"]
    metrics = verification["metrics"]
    semantic = response.get("semantic_verification") or {}
    verdict = semantic.get("verdict")
    status = response.get("verification_status")
    generated = normalized(ref.provision for ref in answer.regulatory_references)
    passed = normalized(
        item["provision"] for item in verification.get("reference_results", [])
        if item.get("passed")
    )
    expected = normalized(case["expected_provisions"])
    expected_missing = normalized(case.get("expected_missing_provisions", []))
    actual_missing = normalized(verification.get("missing_requested_provisions", []))
    matched = expected & generated
    matched_supported = expected & passed
    reference_recall = len(matched) / len(expected) if expected else None
    supported_recall = len(matched_supported) / len(expected) if expected else None
    all_citations_pass = (
        metrics["total_references"] > 0
        and metrics["total_references"] == metrics["references_passing_checks"]
    )
    answer_pass = (
        bool(answer.evidence_sufficient)
        and bool(answer.answer.strip())
        and status == PASS_STATUS
        and verdict == "Pass"
        and not response.get("verification_issues", [])
        and not verification.get("issues", [])
        and all_citations_pass
        and expected <= passed
    )
    abstention_pass = (
        not answer.evidence_sufficient
        and bool(answer.answer.strip())
        and not answer.regulatory_references
        and status == "Insufficient evidence"
        and expected_missing <= actual_missing
    )
    expects_answer = case["expected_behavior"] == "answer"
    return {
        **case,
        "execution_status": "completed",
        "regression_pass": bool(answer_pass if expects_answer else abstention_pass),
        "evidence_sufficiency_flag_correct": bool(answer.evidence_sufficient) == expects_answer,
        "appropriate_abstention": bool(abstention_pass) if not expects_answer else None,
        "evidence_sufficient": answer.evidence_sufficient,
        "status": status,
        "semantic_verdict": verdict,
        "generated_provisions": sorted(generated),
        "verified_provisions": sorted(passed),
        "missing_expected_provisions": sorted(expected - generated),
        "unsupported_expected_provisions": sorted(expected - passed),
        "missing_requested_provisions": sorted(actual_missing),
        "expected_reference_recall": reference_recall,
        "supported_expected_reference_recall": supported_recall,
        "total_references": metrics["total_references"],
        "references_passing_checks": metrics["references_passing_checks"],
        "reference_evidence_coverage": metrics.get("reference_evidence_coverage"),
        "correction_attempts": response.get("correction_attempts", 0),
        "supplemental_documents": sum(
            event.get("documents_added", 0)
            for event in response.get("evidence_expansion_history", [])
        ),
        "execution_time_seconds": round(elapsed, 2),
        "standalone_question": response.get("standalone_question"),
        "requested_provisions": response.get("requested_provisions", []),
        "answer": answer.model_dump(mode="json"),
        "citation_verification": verification,
        "semantic_verification": semantic or None,
        "verification_issues": response.get("verification_issues", []),
        "correction_history": response.get("correction_history", []),
        "evidence_expansion_history": response.get("evidence_expansion_history", []),
        "regulatory_metadata": response.get("regulatory_metadata"),
    }


def ratio(numerator, denominator):
    return round(numerator / denominator, 4) if denominator else None


def average(values):
    return round(statistics.mean(values), 4) if values else None


def calculate_metrics(results, scheduled):
    completed = [r for r in results if r.get("execution_status") == "completed"]
    answerable = [r for r in completed if r["expected_behavior"] == "answer"]
    abstention = [r for r in completed if r["expected_behavior"] == "abstain"]
    passed = sum(r["regression_pass"] for r in completed)
    total_references = sum(r["total_references"] for r in answerable)
    passed_references = sum(r["references_passing_checks"] for r in answerable)
    latency = [r["execution_time_seconds"] for r in completed]
    return {
        "scheduled_cases": scheduled,
        "cases_recorded": len(results),
        "completed_cases": len(completed),
        "execution_errors": sum(r.get("execution_status") == "error" for r in results),
        "skipped_cases": sum(r.get("execution_status") == "skipped" for r in results),
        "not_run_cases": scheduled - len(results),
        "regression_passes": passed,
        "regression_pass_rate_all_scheduled": ratio(passed, scheduled),
        "answerable_cases_completed": len(answerable),
        "abstention_cases_completed": len(abstention),
        "appropriate_abstentions": sum(r["appropriate_abstention"] for r in abstention),
        "appropriate_abstention_rate_completed": ratio(
            sum(r["appropriate_abstention"] for r in abstention), len(abstention)
        ),
        "evidence_sufficiency_flag_accuracy_completed": ratio(
            sum(r["evidence_sufficiency_flag_correct"] for r in completed), len(completed)
        ),
        "semantic_passes_answerable_completed": sum(r["semantic_verdict"] == "Pass" for r in answerable),
        "semantic_pass_rate_answerable_completed": ratio(sum(r["semantic_verdict"] == "Pass" for r in answerable), len(answerable)),
        "total_answerable_references": total_references,
        "references_passing_checks": passed_references,
        "micro_reference_evidence_coverage": ratio(passed_references, total_references),
        "mean_expected_reference_recall": average([r["expected_reference_recall"] for r in answerable if r["expected_reference_recall"] is not None]),
        "mean_supported_expected_reference_recall": average([r["supported_expected_reference_recall"] for r in answerable if r["supported_expected_reference_recall"] is not None]),
        "correction_rate_completed": ratio(sum(r["correction_attempts"] > 0 for r in completed), len(completed)),
        "total_corrections": sum(r["correction_attempts"] for r in completed),
        "total_supplemental_documents": sum(r["supplemental_documents"] for r in completed),
        "mean_latency_seconds_completed": average(latency),
        "median_latency_seconds_completed": round(statistics.median(latency), 2) if latency else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=len(QA_TEST_CASES), help="Run the first N cases for a smaller smoke test.")
    args = parser.parse_args()
    if not 1 <= args.limit <= len(QA_TEST_CASES):
        parser.error(f"--limit must be from 1 to {len(QA_TEST_CASES)}")

    cases = QA_TEST_CASES[:args.limit]
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    metadata = get_regulatory_metadata()
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    output = RESULTS_DIR / f"qa_regression_{timestamp}_{uuid4().hex[:8]}.json"
    histories, threads, by_id, results = {}, {}, {}, []
    started = now()

    def checkpoint():
        payload = {
            "evaluation_type": "regulatory_qa_development_regression",
            "benchmark_version": "qa-regression-v1",
            "started_at": started,
            "updated_at": now(),
            "configured_model": OPENAI_MODEL,
            "regulatory_metadata": metadata,
            "methodology": "Known development questions; automated citation and LLM semantic checks. Expected provisions are citation targets, not independent legal gold labels.",
            "metrics": calculate_metrics(results, len(cases)),
            "results": results,
        }
        temporary = output.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        temporary.replace(output)

    for case in cases:
        print("\n" + "=" * 70)
        print(f"{case['id']} | {case['category']} | {case['question']}")
        dependency = case.get("depends_on")
        if dependency and not by_id.get(dependency, {}).get("regression_pass"):
            result = {**case, "execution_status": "skipped", "regression_pass": False,
                      "reason": f"Required preceding case {dependency} did not pass."}
        else:
            group = case["group"]
            history = histories.setdefault(group, [])
            thread = threads.setdefault(group, f"qa_eval_{uuid4()}")
            start = time.perf_counter()
            try:
                response = answer_regulatory_question(
                    question=case["question"], thread_id=thread, conversation_history=list(history)
                )
                result = score_case(case, response, time.perf_counter() - start)
                history.append({"role": "user", "content": case["question"]})
                if response["structured_response"].evidence_sufficient and response.get("verification_status") == PASS_STATUS:
                    history.append({"role": "assistant", "content": response["structured_response"].answer})
            except Exception as error:
                result = {**case, "execution_status": "error", "regression_pass": False,
                          "error": str(error), "execution_time_seconds": round(time.perf_counter() - start, 2)}
        results.append(result)
        by_id[case["id"]] = result
        print("PASS" if result["regression_pass"] else "NOT PASSED")
        if result.get("execution_status") == "completed":
            print("Status:", result["status"])
            print("Semantic verdict:", result["semantic_verdict"])
            print("Missing verified targets:", result["unsupported_expected_provisions"])
            print("Citation coverage:", result["reference_evidence_coverage"])
            print("Correction attempts:", result["correction_attempts"])
        else:
            print(result.get("error", result.get("reason")))
        checkpoint()

    print("\n--- REGULATORY QA REGRESSION RESULTS ---")
    print(json.dumps(calculate_metrics(results, len(cases)), indent=2))
    print("Results saved to:", output)


if __name__ == "__main__":
    main()
