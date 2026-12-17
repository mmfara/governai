from langchain.tools import tool

from src.rag import (
    retrieve_regulations,
    format_regulatory_context
)


@tool
def search_eu_ai_act(query: str) -> str:
    """
    Search the EU AI Act for relevant regulatory
    provisions, risk classifications, legal obligations,
    requirements and human oversight measures.

    Use this tool to retrieve supporting regulatory
    evidence before making regulatory claims.
    """

    documents = retrieve_regulations(query)

    if not documents:
        return "No relevant regulatory evidence retrieved."

    return format_regulatory_context(documents)


GOVERNANCE_TOOLS = [
    search_eu_ai_act
]


from src.schemas import RiskAssessment


@tool
def finalize_assessment(assessment_json: str) -> str:
    """
    Finalize a structured AI risk assessment after
    receiving explicit human approval.

    The assessment_json argument must contain a complete
    JSON representation of a valid RiskAssessment.
    """

    assessment = RiskAssessment.model_validate_json(
        assessment_json
    )

    return assessment.model_dump_json()