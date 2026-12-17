
from uuid import uuid4

from src.agent import assess_ai_system

from src.memory import load_confirmed_history


def main():

    thread_id = f"multiturn_test_{uuid4()}"

    first_message = (
        "Our company deploys an AI system that "
        "screens job applicants and automatically "
        "rejects unsuitable candidates. "
        "There is currently no human review."
    )

    second_message = (
        "We have now introduced mandatory human "
        "review of all proposed rejections before "
        "a final decision is made."
    )

    print("\n--- MULTI-TURN ASSESSMENT TEST ---")

    # STEP 1: Initial assessment.

    print("\n--- TURN 1: INITIAL ASSESSMENT ---")

    first_response = assess_ai_system(
        system_description=first_message,
        thread_id=thread_id
    )

    first_assessment = first_response[
        "structured_response"
    ]

    print(
        "\nInitial classification:",
        first_assessment.risk_classification
    )

    assert load_confirmed_history(thread_id) == [
        {
            "role": "user",
            "content": first_message
        }
    ]

    print("First-turn persistence: PASSED")

    # STEP 2: Update the existing assessment.

    print("\n--- TURN 2: ASSESSMENT UPDATE ---")

    second_response = assess_ai_system(
        system_description=second_message,
        thread_id=thread_id
    )

    second_assessment = second_response[
        "structured_response"
    ]

    expected_history = [
        {
            "role": "user",
            "content": first_message
        },
        {
            "role": "user",
            "content": second_message
        }
    ]

    recovered_history = load_confirmed_history(
        thread_id
    )

    assert recovered_history == expected_history

    assert (
        second_response["confirmed_user_history"]
        == expected_history
    )

    print("Multi-turn persistence: PASSED")

    print("\n--- CLASSIFICATION COMPARISON ---")

    print(
        "Initial classification:",
        first_assessment.risk_classification
    )

    print(
        "Updated classification:",
        second_assessment.risk_classification
    )

    print("\n--- UPDATED SYSTEM DESCRIPTION ---")

    print(second_assessment.system_description)

    print("\n--- UPDATED CLASSIFICATION REASONING ---")

    print(second_assessment.classification_reasoning)

    print("\n--- UPDATED HUMAN OVERSIGHT ---")

    for measure in (
        second_assessment.human_oversight_measures
    ):

        print("-", measure)

    print("\n--- RECOVERED USER HISTORY ---")

    for index, message in enumerate(
        recovered_history,
        start=1
    ):

        print(f"Turn {index}: {message['content']}")

    print("\n--- FINAL VERIFICATION ---")

    print(
        "Semantic verdict:",
        second_response["semantic_verification_status"]
    )

    print(
        "Overall verification:",
        second_response["overall_verification_status"]
    )

    print("\n--- MEMORY INTEGRATION CHECKS PASSED ---")


if __name__ == "__main__":

    main()
