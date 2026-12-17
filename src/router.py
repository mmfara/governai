
import json

from langchain_core.messages import (
    SystemMessage,
    HumanMessage
)

from src.models import get_llm
from src.schemas import IntentClassification
from src.prompts import INTENT_ROUTING_PROMPT


def classify_intent(
    user_message: str,
    has_existing_assessment: bool = False,
    conversation_history: list = None
) -> IntentClassification:

    if not user_message.strip():

        return IntentClassification(
            intent="clarification_required",
            reasoning="The user message is empty.",
            clarification_question=(
                "Please enter a regulatory question "
                "or describe an AI system."
            )
        )

    llm = get_llm()

    classifier = llm.with_structured_output(
        IntentClassification
    )

    recent_history = (
        conversation_history[-6:]
        if conversation_history else []
    )

    context = {
        "current_user_message": user_message,
        "has_existing_assessment": has_existing_assessment,
        "recent_conversation_history": recent_history
    }

    messages = [
        SystemMessage(
            content=INTENT_ROUTING_PROMPT
        ),

        HumanMessage(
            content=json.dumps(
                context,
                ensure_ascii=False
            )
        )
    ]

    classification = classifier.invoke(messages)

    # Deterministic safeguard:
    # An assessment cannot be updated if none exists.

    if (
        classification.intent == "assessment_update"
        and not has_existing_assessment
    ):

        return IntentClassification(
            intent="clarification_required",
            reasoning=(
                "The user requested an assessment update, "
                "but no existing assessment is available."
            ),
            clarification_question=(
                "There is no existing assessment to update. "
                "Could you describe the AI system you "
                "would like to assess?"
            )
        )

    if (
        classification.intent == "clarification_required"
        and not classification.clarification_question.strip()
    ):

        classification.clarification_question = (
            "Could you provide more information about "
            "what you would like GovernAI to do?"
        )

    print("\n--- INTENT CLASSIFICATION ---")

    print("Intent:", classification.intent)

    print("Reasoning:", classification.reasoning)

    return classification


def route_intent(
    user_message: str,
    has_existing_assessment: bool = False,
    conversation_history: list = None
):

    classification = classify_intent(
        user_message=user_message,
        has_existing_assessment=has_existing_assessment,
        conversation_history=conversation_history
    )

    workflow_mapping = {
        "regulatory_question": "regulatory_qa",
        "risk_assessment": "assessment",
        "assessment_update": "assessment",
        "general_assistance": "general_assistance",
        "clarification_required": "clarification"
    }

    workflow = workflow_mapping[
        classification.intent
    ]

    return {
        "intent": classification.intent,
        "workflow": workflow,
        "reasoning": classification.reasoning,
        "clarification_question": (
            classification.clarification_question
        )
    }
