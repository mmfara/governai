
import json
from uuid import uuid4

from src.agent import assess_ai_system


def main():

    system_description = """
    A private recruitment company purchases an
    AI-powered recruitment system from an external
    vendor.

    The system screens CVs, ranks applicants and
    recommends candidates for interviews.

    Recruiters make the final hiring decisions.

    The system does not directly interact with
    job applicants.
    """

    response = assess_ai_system(
        system_description=system_description,
        thread_id=str(uuid4())
    )

    assessment = response["structured_response"]

    print("\n--- FINAL ASSESSMENT ---")

    print(
        assessment.model_dump_json(indent=4)
    )

    print("\n--- INITIAL VERIFICATION ---")

    print(
        json.dumps(
            response["initial_verification"],
            indent=4
        )
    )

    print("\n--- FINAL VERIFICATION ---")

    print(
        json.dumps(
            response["verification"],
            indent=4
        )
    )

    print(
        "\nCorrection attempts:",
        response["correction_attempts"]
    )

    print(
        "Verification status:",
        response["verification_status"]
    )

    print(
        "Remaining issues:",
        response["verification_issues"]
    )

    print("\n--- APPLICABILITY WARNINGS ---")

    print(
        json.dumps(
            response["applicability_warnings"],
            indent=4
        )
    )


if __name__ == "__main__":
    main()
