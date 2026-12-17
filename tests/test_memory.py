from uuid import uuid4

from src.agent import assess_ai_system


def main():

    thread_id = str(uuid4())

    # Initial assessment
    first_input = """
    An organisation uses an AI-powered recruitment
    system to screen CVs, rank applicants and
    recommend candidates for interviews.
    """

    first_response = assess_ai_system(
        first_input,
        thread_id=thread_id
    )

    first_assessment = first_response["structured_response"]

    print("\n--- INITIAL ASSESSMENT ---\n")

    print(first_assessment.model_dump_json(indent=4))

    # Additional information
    second_input = """
    Additional information about the same system:

    The organisation purchased the system from
    an external vendor and uses it internally.

    The system automatically rejects applicants
    whose scores fall below a specified threshold.

    Recruiters cannot review these rejected
    applications.

    Update the previous assessment to reflect
    this additional information.
    """

    second_response = assess_ai_system(
        second_input,
        thread_id=thread_id
    )

    second_assessment = second_response["structured_response"]

    print("\n--- UPDATED ASSESSMENT ---\n")

    print(second_assessment.model_dump_json(indent=4))

    print("\n--- MEMORY INFORMATION ---\n")

    print("Thread ID:", thread_id)

    print(
        "First response messages:",
        len(first_response["messages"])
    )

    print(
        "Second response messages:",
        len(second_response["messages"])
    )


if __name__ == "__main__":
    main()