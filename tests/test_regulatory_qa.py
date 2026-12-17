
import json
from uuid import uuid4

from src.regulatory_qa import (
    answer_regulatory_question
)


def main():

    thread_id = str(uuid4())

    conversation_history = []

    questions = [
        "What is Article 56 of the EU AI Act?",

        "What is the difference between Articles 53 and 55?",

        "Does Article 27 require every deployer of a "
        "high-risk AI system to conduct a fundamental "
        "rights impact assessment?",

        "What exceptions or limitations apply to "
        "that requirement?",

        "What is Article 999 of the EU AI Act?"
    ]

    for index, question in enumerate(
        questions,
        start=1
    ):

        print("\n" + "=" * 70)

        print(f"QUESTION {index}")

        print(question)

        response = answer_regulatory_question(
            question=question,
            thread_id=thread_id,
            conversation_history=conversation_history
        )

        answer = response["structured_response"]

        print("\n--- REGULATORY ANSWER ---\n")

        print(
            answer.model_dump_json(
                indent=4
            )
        )

        # Evidence verification

        print("\n--- EVIDENCE VERIFICATION ---")

        print(
            json.dumps(
                response["verification"],
                indent=4
            )
        )

        print("\n--- INITIAL SEMANTIC VERIFICATION ---")

        print(
            json.dumps(
                response["initial_semantic_verification"],
                indent=4
            )
        )

        print("\n--- FINAL SEMANTIC VERIFICATION ---")

        print(
            json.dumps(
                response["semantic_verification"],
                indent=4
            )
        )

        print(
            "Overall verification status:",
            response["verification_status"]
        )

        print(
            "Correction attempts:",
            response["correction_attempts"]
        )

        # Update conversation history

        conversation_history.append(
            {
                "role": "user",
                "content": question
            }
        )

        conversation_history.append(
            {
                "role": "assistant",
                "content": answer.answer
            }
        )

        # Display response summary

        print("\n--- RESPONSE SUMMARY ---")

        print(
            "Regulatory references:",
            len(answer.regulatory_references)
        )

        print(
            "Evidence sufficient:",
            answer.evidence_sufficient
        )

        print(
            "Documents retrieved:",
            len(response["retrieved_documents"])
        )

        print(
            "Requested provisions:",
            response["requested_provisions"]
        )

        print(
            "Conversation messages:",
            len(conversation_history)
        )


if __name__ == "__main__":

    main()
