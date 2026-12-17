from src.models import get_llm
from src.prompts import GOVERNANCE_SYSTEM_PROMPT
from src.schemas import RiskAssessment

from langchain_core.messages import (
    SystemMessage,
    HumanMessage
)


def main():

    llm = get_llm()

    structured_llm = llm.with_structured_output(
        RiskAssessment
    )

    system_description = """
    An organisation uses an AI-powered recruitment system
    to screen CVs, rank job applicants and recommend
    candidates for interviews.

    Recruiters use these recommendations when deciding
    which applicants should progress to the next stage.
    """

    messages = [
        SystemMessage(
            content=GOVERNANCE_SYSTEM_PROMPT
        ),
        HumanMessage(
            content=f"""
            Conduct a preliminary risk assessment of
            the following AI system:

            {system_description}

            Regulatory retrieval is not yet available.
            Clearly identify unverified regulatory claims
            and assessment limitations.
            """
        )
    ]

    assessment = structured_llm.invoke(messages)

    print(assessment.model_dump_json(indent=4))


if __name__ == "__main__":
    main()