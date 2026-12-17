from langchain.agents import create_agent
from langgraph.types import Command

from src.models import get_llm
from src.memory import get_checkpointer
from src.middleware import get_review_middleware
from src.tools import finalize_assessment
from src.schemas import RiskAssessment


def create_review_agent(checkpointer):

    return create_agent(
        model=get_llm(),
        tools=[finalize_assessment],
        system_prompt="""
        You are the GovernAI assessment review agent.

        Submit the supplied assessment to the
        finalize_assessment tool without changing it.

        Do not claim that an assessment has been
        approved unless the tool executes successfully.

        If the human rejects the assessment, stop
        and acknowledge the rejection.

        Do not attempt to bypass human review.
        """,
        middleware=get_review_middleware(),
        checkpointer=checkpointer
    )


def submit_for_review(
    assessment: RiskAssessment,
    thread_id: str
):

    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    with get_checkpointer() as checkpointer:

        agent = create_review_agent(checkpointer)

        response = agent.invoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": (
                            "Submit this assessment for review:\n"
                            + assessment.model_dump_json()
                        )
                    }
                ]
            },
            config=config
        )

        return response


def resume_review(
    thread_id: str,
    decision: dict
):

    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    with get_checkpointer() as checkpointer:

        agent = create_review_agent(checkpointer)

        response = agent.invoke(
            Command(
                resume={
                    "decisions": [decision]
                }
            ),
            config=config
        )

        return response


from langchain_core.messages import ToolMessage


from langchain_core.messages import ToolMessage



from langchain_core.messages import ToolMessage


def get_approved_assessment(
    response: dict,
    decision: dict,
    reviewed_assessment: RiskAssessment
):

    print("\n--- APPROVAL VERIFICATION ---")

    decision_type = decision.get("type")

    print("Decision:", decision_type)

    if decision_type not in ["approve", "edit"]:
        print("FAILED: Invalid approval decision.")
        return None

    if response.get("__interrupt__"):
        print("FAILED: Further human review required.")
        return None

    messages = response.get("messages", [])

    for message in reversed(messages):

        if (
            isinstance(message, ToolMessage)
            and message.name == "finalize_assessment"
        ):

            print("Finalization tool result found.")

            if getattr(message, "status", None) == "error":

                print("FAILED: Tool execution error.")
                return None

            content = message.content

            if not isinstance(content, str):

                print("FAILED: Unexpected tool output type.")
                return None

            # Handle middleware-generated editing notification
            if (
                decision_type == "edit"
                and content.startswith(
                    "Note: a human reviewer replaced this tool call"
                )
            ):

                separator = "\nTool response:\n"

                if separator not in content:

                    print("FAILED: Tool response missing.")
                    return None

                content = content.split(separator, 1)[1]

                print("Edited tool response extracted.")

            try:

                assessment = RiskAssessment.model_validate_json(
                    content.strip()
                )

            except (ValueError, TypeError) as error:

                print("FAILED: Invalid tool output.")
                print(error)
                return None

            # Verify that the final assessment matches
            # exactly what the human reviewer approved.
            if assessment != reviewed_assessment:

                print("FAILED: Assessment mismatch.")
                return None

            print("SUCCESS: Assessment verified.")

            return assessment

    print("FAILED: No finalization tool result found.")

    return None
