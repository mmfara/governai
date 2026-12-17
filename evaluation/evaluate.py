
import json
import re
import time

from datetime import datetime, timezone
from uuid import uuid4

from src.agent import assess_ai_system
from src.schemas import RiskAssessment
from src.config import (
    BASE_DIR,
    REGULATORY_VERSION,
    OPENAI_MODEL,
    EMBEDDING_MODEL,
    MAX_CORRECTION_ATTEMPTS
)

from src.regulatory_metadata import (
    get_regulatory_metadata
)

from evaluation.test_cases import TEST_CASES


RESULTS_DIR = BASE_DIR / "evaluation" / "results"

BASELINE_PATH = (
    RESULTS_DIR / "baseline_20261216_235345.json"
)

ENHANCED_PATH = (
    RESULTS_DIR / "enhanced_20261217_010530.json"
)


# ----------------------------------------
# Utility functions
# ----------------------------------------

def normalize_text(text):

    return " ".join(text.lower().split())


def calculate_average(values, digits=4):

    valid_values = [
        value for value in values
        if value is not None
    ]

    if not valid_values:
        return None

    return round(
        sum(valid_values) / len(valid_values),
        digits
    )


# ----------------------------------------
# Regulatory reference evaluation
# ----------------------------------------

def evaluate_references(assessment, expected_references):

    generated_references = [
        reference.provision
        for reference in assessment.regulatory_references
    ]

    matched_references = []
    missing_references = []

    for expected in expected_references:

        pattern = (
            r"\b"
            + re.escape(normalize_text(expected))
            + r"\b"
        )

        matched = any(
            re.search(pattern, normalize_text(reference))
            for reference in generated_references
        )

        if matched:
            matched_references.append(expected)

        else:
            missing_references.append(expected)

    reference_recall = (
        len(matched_references) / len(expected_references)
        if expected_references else None
    )

    return {
        "generated_references": generated_references,
        "matched_references": matched_references,
        "missing_references": missing_references,
        "reference_recall": reference_recall
    }


# ----------------------------------------
# Individual case evaluation
# ----------------------------------------

def evaluate_case(test_case):

    print("\n" + "=" * 60)

    print(
        f"Evaluating {test_case['id']} "
        f"- {test_case['domain']}"
    )

    start_time = time.perf_counter()

    response = assess_ai_system(
        system_description=test_case["description"],
        thread_id=f"evaluation_{uuid4()}"
    )

    elapsed_time = time.perf_counter() - start_time

    assessment = response["structured_response"]

    initial_verification = response["initial_verification"]
    final_verification = response["verification"]

    initial_metrics = initial_verification["metrics"]
    final_metrics = final_verification["metrics"]

    applicability_warnings = response["applicability_warnings"]
    verification_issues = response["verification_issues"]

    classification_correct = (
        assessment.risk_classification
        == test_case["expected_classification"]
    )

    reference_results = evaluate_references(
        assessment,
        test_case["expected_references"]
    )

    initial_assessment = RiskAssessment.model_validate(response["initial_assessment"])
    initial_semantic = response["initial_semantic_verification"]
    final_semantic = response["semantic_verification"]
    initial_correct = initial_assessment.risk_classification == test_case["expected_classification"]
    initial_reference_results = evaluate_references(initial_assessment, test_case["expected_references"])

    result = {
        "initial_classification": initial_assessment.risk_classification,
        "initial_classification_correct": initial_correct,
        "classification_changed": response["classification_changed"],
        "initial_reference_recall": initial_reference_results["reference_recall"],
        "initial_assessment": response["initial_assessment"],
        "initial_semantic_verification": initial_semantic,
        "final_semantic_verification": final_semantic,
        "initial_semantic_verdict": initial_semantic["verdict"],
        "final_semantic_verdict": final_semantic["verdict"],
        "initial_semantic_issue_count": len(initial_semantic["issues"]),
        "final_semantic_issue_count": len(final_semantic["issues"]),
        "overall_verification_status": response["overall_verification_status"],
        "correction_history": response["correction_history"],
        "test_id": test_case["id"],
        "domain": test_case["domain"],
        "description": test_case["description"],

        "expected_classification": (
            test_case["expected_classification"]
        ),

        "generated_classification": (
            assessment.risk_classification
        ),

        "classification_correct": classification_correct,

        "expected_references": (
            test_case["expected_references"]
        ),

        **reference_results,

        "identified_risks": len(
            assessment.identified_risks
        ),

        "missing_information": (
            assessment.missing_information
        ),

        "execution_time_seconds": round(
            elapsed_time, 2
        ),

        "initial_reference_evidence_coverage": (
            initial_metrics["reference_evidence_coverage"]
        ),

        "final_reference_evidence_coverage": (
            final_metrics["reference_evidence_coverage"]
        ),

        "initial_obligation_retrieval_coverage": (
            initial_metrics["obligation_retrieval_coverage"]
        ),

        "final_obligation_retrieval_coverage": (
            final_metrics["obligation_retrieval_coverage"]
        ),

        "correction_attempts": (
            response["correction_attempts"]
        ),

        "verification_status": (
            response["verification_status"]
        ),

        "verification_issues": verification_issues,

        "unresolved_issue_count": len(
            verification_issues
        ),

        "applicability_warning_count": len(
            applicability_warnings
        ),

        "applicability_warnings": applicability_warnings,

        "initial_verification": initial_verification,

        "final_verification": final_verification,

        "regulatory_metadata": (
        response["regulatory_metadata"]
        ),

        "assessment_generated_at": (
        response["assessment_generated_at"]
        ),

        "assessment": assessment.model_dump(
        mode="json"
        )
    }

    print(
        "Expected classification:",
        result["expected_classification"]
    )

    print(
        "Generated classification:",
        result["generated_classification"]
    )

    print(
        "Classification correct:",
        classification_correct
    )

    print(
        "Generated references:",
        result["generated_references"]
    )

    print(
        "Missing references:",
        result["missing_references"]
    )

    print(
        "Reference recall:",
        result["reference_recall"]
    )

    print(
        "Initial evidence coverage:",
        result["initial_reference_evidence_coverage"]
    )

    print(
        "Final evidence coverage:",
        result["final_reference_evidence_coverage"]
    )

    print(
        "Final obligation coverage:",
        result["final_obligation_retrieval_coverage"]
    )

    print(
        "Correction attempts:",
        result["correction_attempts"]
    )

    print(
        "Applicability warnings:",
        result["applicability_warning_count"]
    )

    print(
        "Unresolved verification issues:",
        result["unresolved_issue_count"]
    )

    print(
        "Execution time:",
        result["execution_time_seconds"],
        "seconds"
    )

    print("Initial classification:", result["initial_classification"])
    print("Initial semantic verdict:", result["initial_semantic_verdict"])
    print("Final semantic verdict:", result["final_semantic_verdict"])
    print("Overall verification:", result["overall_verification_status"])
    return result


# ----------------------------------------
# Aggregate evaluation metrics
# ----------------------------------------

def calculate_metrics(results):

    total_cases = len(results)

    successful_results = [
        result
        for result in results
        if "error" not in result
    ]

    successful_cases = len(successful_results)

    correct_classifications = sum(
        result["classification_correct"]
        for result in successful_results
    )

    reference_scores = [
        result["reference_recall"]
        for result in successful_results
        if result["reference_recall"] is not None
    ]

    corrected_cases = [
        result
        for result in successful_results
        if result["correction_attempts"] > 0
    ]

    cases_without_detected_issues = sum(
        result["unresolved_issue_count"] == 0
        for result in successful_results
    )

    metrics = {
        "total_cases": total_cases,

        "successful_cases": successful_cases,

        "failed_cases": total_cases - successful_cases,

        "execution_success_rate": round(
            successful_cases / total_cases, 4
        ) if total_cases else None,

        "correct_classifications": correct_classifications,

        "classification_accuracy": round(
            correct_classifications / total_cases, 4
        ) if total_cases else 0,

        "average_reference_recall": calculate_average(
            reference_scores
        ),

        "reference_cases_scored": len(reference_scores),

        "average_execution_time_seconds": calculate_average(
            [
                result["execution_time_seconds"]
                for result in successful_results
            ],
            digits=2
        ),

        "cases_requiring_correction": len(corrected_cases),

        "total_correction_attempts": sum(
            result["correction_attempts"]
            for result in successful_results
        ),

        "average_correction_attempts": calculate_average(
            [
                result["correction_attempts"]
                for result in successful_results
            ]
        ),

        "cases_without_detected_evidence_issues": (
            cases_without_detected_issues
        ),

        "cases_with_unresolved_evidence_issues": (
            successful_cases - cases_without_detected_issues
        ),

        "total_unresolved_evidence_issues": sum(
            result["unresolved_issue_count"]
            for result in successful_results
        ),

        "total_applicability_warnings": sum(
            result["applicability_warning_count"]
            for result in successful_results
        ),

        "average_applicability_warnings": calculate_average(
            [
                result["applicability_warning_count"]
                for result in successful_results
            ]
        )
    }

    coverage_fields = [
        "initial_reference_evidence_coverage",
        "final_reference_evidence_coverage",
        "initial_obligation_retrieval_coverage",
        "final_obligation_retrieval_coverage"
    ]

    for field in coverage_fields:

        scores = [
            result[field]
            for result in successful_results
            if result[field] is not None
        ]

        metrics[f"average_{field}"] = (
            calculate_average(scores)
        )

        metrics[f"{field}_cases_scored"] = len(scores)

    # Paired comparison of initial and final coverage.

    reference_changes = [
        result["final_reference_evidence_coverage"]
        - result["initial_reference_evidence_coverage"]

        for result in successful_results

        if (
            result["initial_reference_evidence_coverage"]
            is not None
            and result["final_reference_evidence_coverage"]
            is not None
        )
    ]

    metrics["average_reference_coverage_change"] = (
        calculate_average(reference_changes)
    )

    metrics["reference_coverage_improved_cases"] = sum(
        change > 0 for change in reference_changes
    )

    metrics["reference_coverage_unchanged_cases"] = sum(
        change == 0 for change in reference_changes
    )

    metrics["reference_coverage_deteriorated_cases"] = sum(
        change < 0 for change in reference_changes
    )

    # Classification accuracy includes failed executions in its denominator.
    initial_correct = sum(r["initial_classification_correct"] for r in successful_results)
    metrics["initial_correct_classifications"] = initial_correct
    metrics["initial_classification_accuracy"] = round(initial_correct / total_cases, 4) if total_cases else None
    metrics["final_classification_accuracy"] = metrics["classification_accuracy"]
    metrics["classification_improved_cases"] = sum(not r["initial_classification_correct"] and r["classification_correct"] for r in successful_results)
    metrics["classification_deteriorated_cases"] = sum(r["initial_classification_correct"] and not r["classification_correct"] for r in successful_results)
    metrics["classification_unchanged_cases"] = sum(not r["classification_changed"] for r in successful_results)
    metrics["classification_changed_cases"] = sum(r["classification_changed"] for r in successful_results)
    metrics["classification_correctness_unchanged_cases"] = sum(r["initial_classification_correct"] == r["classification_correct"] for r in successful_results)
    metrics["average_initial_reference_recall"] = calculate_average([r["initial_reference_recall"] for r in successful_results])
    for stage, correctness_key in [("initial", "initial_classification_correct"), ("final", "classification_correct")]:
        passes = sum(r[f"{stage}_semantic_verdict"] == "Pass" for r in successful_results)
        metrics[f"{stage}_semantic_passes"] = passes
        metrics[f"{stage}_semantic_pass_rate"] = round(passes / successful_cases, 4) if successful_cases else None
        metrics[f"{stage}_semantic_failures"] = sum(r[f"{stage}_semantic_verdict"] == "Fail" for r in successful_results)
        metrics[f"{stage}_semantic_uncertain"] = sum(r[f"{stage}_semantic_verdict"] == "Uncertain" for r in successful_results)
        metrics[f"{stage}_incorrect_classifications_with_semantic_pass"] = sum(not r[correctness_key] and r[f"{stage}_semantic_verdict"] == "Pass" for r in successful_results)
        metrics[f"{stage}_total_semantic_issues"] = sum(r[f"{stage}_semantic_issue_count"] for r in successful_results)
    metrics["net_semantic_issue_reduction"] = metrics["initial_total_semantic_issues"] - metrics["final_total_semantic_issues"]
    metrics["overall_verification_counts"] = {
        status: sum(r["overall_verification_status"] == status for r in successful_results)
        for status in ("No detected verification issues", "Issues detected", "Insufficient evidence")
    }
    metrics["incorrect_classifications_with_overall_pass"] = sum(not r["classification_correct"] and r["overall_verification_status"] == "No detected verification issues" for r in successful_results)
    return metrics


# ----------------------------------------
# Baseline comparison
# ----------------------------------------


def compare_with_previous(metrics, results):

    comparisons = {}

    historical_files = {
        "baseline": BASELINE_PATH,
        "enhanced": ENHANCED_PATH,
        "updated_kb": RESULTS_DIR / "updated_2026_07_27_20261217_122919_bd52d415.json"
    }

    comparable_metrics = [
        "classification_accuracy",
        "average_reference_recall",
        "average_execution_time_seconds",
        "execution_success_rate",
        "average_final_reference_evidence_coverage",
        "average_final_obligation_retrieval_coverage",
        "total_correction_attempts",
        "total_unresolved_evidence_issues",
        "total_applicability_warnings"
    ]

    for evaluation_name, path in historical_files.items():

        if not path.exists():

            print(
                f"\nHistorical evaluation not found: "
                f"{path.name}"
            )

            continue

        try:

            previous = json.loads(
                path.read_text(encoding="utf-8")
            )

            previous_metrics = previous["metrics"].copy()

            previous_results = {
                result["test_id"]: result
                for result in previous["results"]
            }

        except (
            OSError,
            ValueError,
            KeyError,
            TypeError
        ) as error:

            print(
                f"Unable to load {evaluation_name}:",
                error
            )

            continue

        if (
            previous_metrics.get("execution_success_rate")
            is None
            and previous_metrics.get("total_cases")
        ):

            previous_metrics["execution_success_rate"] = (
                previous_metrics["successful_cases"]
                / previous_metrics["total_cases"]
            )

        comparison = {

            "previous_file": path.name,

            "previous_regulatory_source": (
                previous.get("regulatory_metadata", {}).get("version", "Original 2024 regulatory document")
            ),

            "current_regulatory_version": (
                REGULATORY_VERSION
            ),

            "comparison_type": (
                "Descriptive development comparison"
            ),

            "metrics": {},

            "case_comparison": []
        }

        for metric in comparable_metrics:

            previous_value = previous_metrics.get(
                metric
            )

            current_value = metrics.get(metric)

            difference = None
            relative_change = None

            if (
                previous_value is not None
                and current_value is not None
            ):

                difference = round(
                    current_value - previous_value,
                    4
                )

                if previous_value != 0:

                    relative_change = round(
                        (
                            difference
                            / previous_value
                        ) * 100,
                        2
                    )

            comparison["metrics"][metric] = {

                "previous": previous_value,

                "current": current_value,

                "absolute_change": difference,

                "relative_change_percent": (
                    relative_change
                )
            }

        for result in results:

            test_id = result["test_id"]

            earlier = previous_results.get(test_id)

            if earlier is None:

                continue

            comparison["case_comparison"].append({

                "test_id": test_id,

                "domain": result["domain"],

                "previous_classification": earlier.get(
                    "generated_classification"
                ),

                "current_classification": result.get(
                    "generated_classification"
                ),

                "previous_correct": earlier.get(
                    "classification_correct"
                ),

                "current_correct": result.get(
                    "classification_correct"
                ),

                "previous_reference_recall": earlier.get(
                    "reference_recall"
                ),

                "current_reference_recall": result.get(
                    "reference_recall"
                ),

                "previous_evidence_coverage": earlier.get(
                    "final_reference_evidence_coverage"
                ),

                "current_evidence_coverage": result.get(
                    "final_reference_evidence_coverage"
                ),

                "previous_execution_time": earlier.get(
                    "execution_time_seconds"
                ),

                "current_execution_time": result.get(
                    "execution_time_seconds"
                ),

                "previous_error": earlier.get("error"),

                "current_error": result.get("error")
            })

        comparisons[evaluation_name] = comparison

    return comparisons


# ----------------------------------------
# Save evaluation results
# ----------------------------------------


def save_results(results, metrics, comparison):

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S")

    version_identifier = (
        REGULATORY_VERSION.replace("-", "_")
    )

    output_path = RESULTS_DIR / (
        f"semantic_{version_identifier}_"
        f"{timestamp}_{uuid4().hex[:8]}.json"
    )

    regulatory_metadata = get_regulatory_metadata()

    evaluation_output = {

        "evaluation_type": (
            "combined_semantic_verification"
        ),

        "evaluation_schema_version": "1.3",

        "timestamp": timestamp,

        "regulatory_metadata": regulatory_metadata,

        "model_configuration": {

            "llm_model": OPENAI_MODEL,
            "semantic_verification_model": OPENAI_MODEL,

            "embedding_model": EMBEDDING_MODEL,

            "max_correction_attempts": (
                MAX_CORRECTION_ATTEMPTS
            )
        },

        "benchmark_configuration": {

            "total_test_cases": len(TEST_CASES),

            "benchmark_type": (
                "Development benchmark"
            ),

            "expected_labels": (
                "Existing provisional benchmark labels"
            ),

            "test_cases": TEST_CASES
        },

        "metrics": metrics,

        "historical_comparisons": comparison,

        "evaluation_limitations": [

            "The benchmark contains eight development cases.",

            "The cases are not an independent held-out dataset.",

            "Expected classifications are predefined benchmark labels.",

            "Expected labels have not been independently revalidated against the updated regulatory document.",

            "Reference recall measures expected provision mentions.",

            "Evidence verification checks provision retrieval and page matching.",

            "Evidence coverage does not establish legal correctness.",

            "Applicability warnings do not establish legal applicability.",

            "Regulatory source authenticity has not been independently verified.",

            "Some historical evaluations used a different regulatory document version.",
            "Semantic verification uses the same model as generation and is not independent legal validation.",
            "Semantic pass rates use successful executions as denominator; classification accuracy uses all cases.",
            "Net issue reduction compares counts, not matched individual issues.",

            "Historical differences cannot be attributed to one component because models, prompts, verification and source versions may differ.",

            "Single-run results may vary across repeated evaluations.",

            "Human approval and semantic regulatory Q&A performance are evaluated separately."
        ],

        "results": results
    }

    output_path.write_text(

        json.dumps(
            evaluation_output,
            indent=4,
            ensure_ascii=False
        ),

        encoding="utf-8"
    )

    return output_path



# ----------------------------------------
# Main evaluation workflow
# ----------------------------------------


def main():

    print(
        "\n--- GOVERNAI COMBINED SEMANTIC "
        "EVALUATION ---"
    )

    print(
        "Regulatory version:",
        REGULATORY_VERSION
    )

    print("LLM model:", OPENAI_MODEL)

    print("Embedding model:", EMBEDDING_MODEL)

    print("Total test cases:", len(TEST_CASES))

    print("\n--- REGULATORY SOURCE ---\n")

    print(
        json.dumps(
            get_regulatory_metadata(),
            indent=4
        )
    )

    results = []

    for test_case in TEST_CASES:

        try:

            result = evaluate_case(test_case)

            results.append(result)

        except Exception as error:

            print(
                f"Evaluation failed for "
                f"{test_case['id']}: {error}"
            )

            results.append({

                "test_id": test_case["id"],

                "domain": test_case["domain"],

                "description": test_case["description"],

                "expected_classification": (
                    test_case["expected_classification"]
                ),

                "expected_references": (
                    test_case["expected_references"]
                ),

                "error": str(error)
            })

    metrics = calculate_metrics(results)

    comparison = compare_with_previous(
        metrics,
        results
    )

    print("\n" + "=" * 60)

    print(
        "\n--- COMBINED SEMANTIC "
        "EVALUATION RESULTS ---\n"
    )

    print(json.dumps(metrics, indent=4))

    if comparison:

        print(
            "\n--- HISTORICAL EVALUATION "
            "COMPARISON ---\n"
        )

        for name, result in comparison.items():

            print(
                f"\n--- COMPARISON WITH "
                f"{name.upper()} ---\n"
            )

            print(
                json.dumps(
                    result["metrics"],
                    indent=4
                )
            )

    output_path = save_results(
        results,
        metrics,
        comparison
    )

    print("\nResults saved to:", output_path)


if __name__ == "__main__":

    main()
