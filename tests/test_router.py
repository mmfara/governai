
from src.router import route_intent


TEST_CASES = [
    {
        "message": "What is Article 56 of the EU AI Act?",
        "has_assessment": False,
        "expected_intent": "regulatory_question"
    },
    {
        "message": "Compare Articles 53 and 55.",
        "has_assessment": False,
        "expected_intent": "regulatory_question"
    },
    {
        "message": (
            "Assess an AI recruitment system that "
            "screens CVs and ranks job applicants."
        ),
        "has_assessment": False,
        "expected_intent": "risk_assessment"
    },
    {
        "message": (
            "A bank uses machine learning to evaluate "
            "mortgage applications."
        ),
        "has_assessment": False,
        "expected_intent": "risk_assessment"
    },
    {
        "message": (
            "The system now automatically rejects applicants."
        ),
        "has_assessment": True,
        "expected_intent": "assessment_update"
    },
    {
        "message": "Hello, what can you do?",
        "has_assessment": False,
        "expected_intent": "general_assistance"
    },
    {
        "message": "I want to assess an AI system.",
        "has_assessment": False,
        "expected_intent": "clarification_required"
    },
    {
        "message": "Update my existing assessment.",
        "has_assessment": False,
        "expected_intent": "clarification_required"
    },
    {
        "message": "What is Article 56?",
        "has_assessment": True,
        "expected_intent": "regulatory_question"
    },
    {
        "message": "",
        "has_assessment": False,
        "expected_intent": "clarification_required"
    }
]


def main():

    correct_predictions = 0

    for index, test_case in enumerate(
        TEST_CASES,
        start=1
    ):

        print("\n" + "=" * 60)

        print(f"Test case {index}")

        print("Message:", test_case["message"])

        result = route_intent(
            user_message=test_case["message"],
            has_existing_assessment=(
                test_case["has_assessment"]
            )
        )

        expected = test_case["expected_intent"]

        predicted = result["intent"]

        correct = expected == predicted

        if correct:

            correct_predictions += 1

        print("Expected:", expected)

        print("Predicted:", predicted)

        print("Workflow:", result["workflow"])

        print("Result:", "PASS" if correct else "FAIL")

        if result["clarification_question"]:

            print(
                "Clarification:",
                result["clarification_question"]
            )

    total_cases = len(TEST_CASES)

    accuracy = correct_predictions / total_cases

    print("\n" + "=" * 60)

    print("--- INTENT ROUTING RESULTS ---")

    print("Total cases:", total_cases)

    print("Correct predictions:", correct_predictions)

    print("Incorrect predictions:",
          total_cases - correct_predictions)

    print(f"Intent classification accuracy: {accuracy:.2%}")


if __name__ == "__main__":

    main()
