
import json
import time

from uuid import uuid4

from src.agent import assess_ai_system

from evaluation.test_cases import TEST_CASES


TARGET_CASES = [
    "TC004",
    # "TC005",
    # "TC006",
    # "TC007"
]


def test_assessment_case(test_case):

    print("\n" + "=" * 70)

    print("Test case:", test_case["id"])

    print("Domain:", test_case["domain"])

    print("Description:", test_case["description"])

    print(
        "Expected classification:",
        test_case["expected_classification"]
    )

    start_time = time.perf_counter()

    response = assess_ai_system(
        system_description=test_case["description"],
        thread_id=str(uuid4())
    )

    execution_time = (
        time.perf_counter() - start_time
    )

    initial_assessment = response[
        "initial_assessment"
    ]

    final_assessment = response[
        "structured_response"
    ]

    initial_semantic = response[
        "initial_semantic_verification"
    ]

    final_semantic = response[
        "semantic_verification"
    ]

    expected = test_case[
        "expected_classification"
    ]

    initial_classification = initial_assessment[
        "risk_classification"
    ]

    final_classification = (
        final_assessment.risk_classification
    )

    initial_correct = (
        initial_classification == expected
    )

    final_correct = (
        final_classification == expected
    )

    print("\n--- CLASSIFICATION RESULTS ---")

    print("Expected:", expected)

    print("Initial:", initial_classification)

    print("Final:", final_classification)

    print("Initial correct:", initial_correct)

    print("Final correct:", final_correct)

    print(
        "Classification changed:",
        response["classification_changed"]
    )

    print("\n--- INITIAL SEMANTIC VERIFICATION ---")

    print(
        json.dumps(
            initial_semantic,
            indent=4,
            ensure_ascii=False
        )
    )

    print("\n--- FINAL SEMANTIC VERIFICATION ---")

    print(
        json.dumps(
            final_semantic,
            indent=4,
            ensure_ascii=False
        )
    )

    print("\n--- CORRECTION HISTORY ---")

    for correction in response["correction_history"]:

        print(
            "Attempt:",
            correction["attempt"]
        )

        print(
            "Classification before:",
            correction["classification_before"]
        )

        print(
            "Classification after:",
            correction["classification_after"]
        )

        print(
            "Semantic verdict before:",
            correction[
                "semantic_verification_before"
            ]["verdict"]
        )

        print(
            "Semantic verdict after:",
            correction[
                "semantic_verification_after"
            ]["verdict"]
        )

    print("\n--- FINAL CLASSIFICATION REASONING ---")

    print(
        final_assessment.classification_reasoning
    )

    print("\n--- FINAL REGULATORY REFERENCES ---")

    for reference in final_assessment.regulatory_references:

        print("\nProvision:", reference.provision)

        print("Explanation:", reference.explanation)

        print("Evidence:", reference.evidence)

    print("\n--- FINAL VERIFICATION STATUS ---")

    print(
        "Deterministic:",
        response["verification_status"]
    )

    print(
        "Semantic:",
        response["semantic_verification_status"]
    )

    print(
        "Overall:",
        response["overall_verification_status"]
    )

    print(
        "Correction attempts:",
        response["correction_attempts"]
    )

    print(
        "Applicability warnings:",
        len(response["applicability_warnings"])
    )

    print(
        "Execution time:",
        round(execution_time, 2),
        "seconds"
    )

    return {

        "test_id": test_case["id"],

        "domain": test_case["domain"],

        "expected_classification": expected,

        "initial_classification": (
            initial_classification
        ),

        "final_classification": (
            final_classification
        ),

        "initial_correct": initial_correct,

        "final_correct": final_correct,

        "classification_changed": (
            response["classification_changed"]
        ),

        "initial_semantic_verdict": (
            initial_semantic["verdict"]
        ),

        "final_semantic_verdict": (
            final_semantic["verdict"]
        ),

        "initial_semantic_issues": (
            len(initial_semantic["issues"])
        ),

        "final_semantic_issues": (
            len(final_semantic["issues"])
        ),

        "correction_attempts": (
            response["correction_attempts"]
        ),

        "overall_verification_status": (
            response["overall_verification_status"]
        ),

        "final_evidence_coverage": (
            response["verification"]["metrics"]
            ["reference_evidence_coverage"]
        ),

        "execution_time_seconds": (
            round(execution_time, 2)
        )
    }


def main():

    selected_cases = [

        case for case in TEST_CASES

        if case["id"] in TARGET_CASES
    ]

    results = []

    errors = []

    for test_case in selected_cases:

        try:

            result = test_assessment_case(
                test_case
            )

            results.append(result)

        except Exception as error:

            errors.append({

                "test_id": test_case["id"],

                "error": str(error)
            })

            print(
                "\nExecution error:",
                str(error)
            )

    total_cases = len(selected_cases)

    successful_cases = len(results)

    initial_correct = sum(
        result["initial_correct"]
        for result in results
    )

    final_correct = sum(
        result["final_correct"]
        for result in results
    )

    improved_cases = sum(

        not result["initial_correct"]
        and result["final_correct"]

        for result in results
    )

    deteriorated_cases = sum(

        result["initial_correct"]
        and not result["final_correct"]

        for result in results
    )

    initial_semantic_passes = sum(

        result["initial_semantic_verdict"] == "Pass"

        for result in results
    )

    final_semantic_passes = sum(

        result["final_semantic_verdict"] == "Pass"

        for result in results
    )

    summary = {

        "total_cases": total_cases,

        "successful_cases": successful_cases,

        "failed_executions": len(errors),

        "initial_correct_classifications": (
            initial_correct
        ),

        "final_correct_classifications": (
            final_correct
        ),

        "initial_classification_accuracy": (
            initial_correct / total_cases
            if total_cases else None
        ),

        "final_classification_accuracy": (
            final_correct / total_cases
            if total_cases else None
        ),

        "improved_cases": improved_cases,

        "deteriorated_cases": deteriorated_cases,

        "initial_semantic_passes": (
            initial_semantic_passes
        ),

        "final_semantic_passes": (
            final_semantic_passes
        ),

        "total_correction_attempts": sum(

            result["correction_attempts"]

            for result in results
        ),

        "average_execution_time_seconds": (

            round(
                sum(
                    result["execution_time_seconds"]
                    for result in results
                ) / successful_cases,
                2
            )

            if successful_cases else None
        )
    }

    print("\n" + "=" * 70)

    print("\n--- TARGETED EVALUATION SUMMARY ---\n")

    print(
        json.dumps(
            summary,
            indent=4
        )
    )

    print("\n--- INDIVIDUAL CASE RESULTS ---\n")

    print(
        json.dumps(
            results,
            indent=4,
            ensure_ascii=False
        )
    )

    if errors:

        print("\n--- EXECUTION ERRORS ---\n")

        print(
            json.dumps(
                errors,
                indent=4
            )
        )


if __name__ == "__main__":

    main()
