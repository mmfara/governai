
import json

from uuid import uuid4

from src.agent import assess_ai_system
from src.verification import verify_assessment


def main():

    system_description = """
    An organisation uses an AI-powered recruitment
    system to screen CVs, rank job applicants and
    recommend candidates for interviews.

    The organisation purchased the system from
    an external vendor.
    """

    response = assess_ai_system(
        system_description=system_description,
        thread_id=str(uuid4())
    )

    assessment = response["structured_response"]

    print("\n--- GENERATED ASSESSMENT ---\n")

    print(
        assessment.model_dump_json(indent=4)
    )

    verification = verify_assessment(response)

    print("\n--- REGULATORY VERIFICATION ---\n")

    print(
        json.dumps(
            verification,
            indent=4
        )
    )


if __name__ == "__main__":
    main()
