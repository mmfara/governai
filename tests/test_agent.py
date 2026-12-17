
from uuid import uuid4

from src.agent import assess_ai_system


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

    print("\n--- AGENT EXECUTION ---\n")

    for message in response["messages"]:

        print(f"Message type: {message.type}")

        if getattr(message, "tool_calls", None):

            for tool_call in message.tool_calls:

                print("Tool:", tool_call["name"])
                print("Arguments:", tool_call["args"])

        print("-" * 50)

    print("\n--- STRUCTURED RISK ASSESSMENT ---\n")

    assessment = response["structured_response"]

    print(assessment.model_dump_json(indent=4))


if __name__ == "__main__":
    main()
