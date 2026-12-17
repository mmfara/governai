
import json

from langchain_core.messages import (
    SystemMessage,
    HumanMessage
)

from src.models import get_llm

from src.schemas import (
    SemanticVerification,
    RegulatoryAnswer,
    AssessmentSemanticVerification
)

from src.rag import (
    format_regulatory_context,
    retrieve_regulatory_section
)

from src.prompts import (
    SEMANTIC_VERIFICATION_PROMPT,
    REGULATORY_QA_CORRECTION_PROMPT,
    ASSESSMENT_SEMANTIC_VERIFICATION_PROMPT,
    ASSESSMENT_SEMANTIC_CORRECTION_PROMPT
)

from src.verification import (
    merge_evidence_indexes,
    build_correction_prompt
)


def verify_answer_semantics(response: dict):

    answer = response["structured_response"]

    documents = response["retrieved_documents"]

    regulatory_context = format_regulatory_context(
        documents
    )

    llm = get_llm()

    verifier = llm.with_structured_output(
        SemanticVerification
    )

    messages = [
        SystemMessage(
            content=SEMANTIC_VERIFICATION_PROMPT
        ),

        HumanMessage(
            content=f"""
Original question:

{answer.question}

Standalone question:

{response["standalone_question"]}

Generated regulatory answer:

{answer.model_dump_json(indent=4)}

Retrieved regulatory evidence:

{regulatory_context}

Critically evaluate the generated answer.

Return a structured SemanticVerification response.
"""
        )
    ]

    verification = verifier.invoke(messages)

    # Enforce consistency between the verdict
    # and the individual verification checks.

    checks = [
        verification.directly_answers_question,
        verification.factually_supported,
        verification.logically_consistent,
        verification.preserves_conditions_and_exceptions
    ]

    if verification.verdict == "Pass":

        if verification.issues or not all(checks):

            verification.verdict = "Fail"

    return verification


def correct_regulatory_answer(
    response: dict,
    semantic_verification: SemanticVerification
):

    answer = response["structured_response"]

    regulatory_context = format_regulatory_context(
        response["retrieved_documents"]
    )

    citation_verification = response["verification"]

    llm = get_llm()

    corrector = llm.with_structured_output(
        RegulatoryAnswer
    )

    messages = [
        SystemMessage(
            content=REGULATORY_QA_CORRECTION_PROMPT
        ),

        HumanMessage(
            content=f"""
Original question:

{answer.question}

Standalone question:

{response["standalone_question"]}

Original regulatory answer:

{answer.model_dump_json(indent=4)}

Citation verification:

{json.dumps(citation_verification, indent=4)}

Semantic verification:

{semantic_verification.model_dump_json(indent=4)}

Retrieved regulatory evidence:

{regulatory_context}

Correct the regulatory answer using the supplied
verification feedback and evidence.

Return a complete revised RegulatoryAnswer.
"""
        )
    ]

    corrected_answer = corrector.invoke(
        messages
    )

    corrected_answer.question = answer.question

    return corrected_answer



def retrieve_classification_evidence():

    core_provisions = [
        "Article 5",
        "Article 6",
        "Article 50",
        "Annex III"
    ]

    evidence_index = {}

    for provision in core_provisions:

        documents = retrieve_regulatory_section(
            provision
        )

        for document in documents:

            provision_name = document.metadata[
                "provision"
            ]

            page_number = (
                document.metadata["page"] + 1
            )

            content = document.page_content

            if content.strip():

                evidence_index.setdefault(
                    provision_name,
                    {}
                )[page_number] = content

    return evidence_index


def format_assessment_evidence(
    evidence_index: dict
):

    evidence_blocks = []

    for provision, pages in evidence_index.items():

        for page_number, content in sorted(
            pages.items()
        ):

            evidence_blocks.append(
                f"Source: EU AI Act\n"
                f"Provision: {provision}\n"
                f"PDF page: {page_number}\n"
                f"Content:\n{content}"
            )

    return "\n\n".join(evidence_blocks)



def verify_assessment_semantics(
    response: dict,
    system_description: str,
    evidence_index: dict,
    conversation_history=None
):

    assessment = response["structured_response"]

    # Retrieve core classification provisions
    # independently of the assessment agent.

    classification_evidence = (
        retrieve_classification_evidence()
    )

    # Combine agent evidence with additional
    # classification evidence.

    combined_evidence = merge_evidence_indexes(
        evidence_index,
        classification_evidence
    )

    regulatory_context = (
        format_assessment_evidence(
            combined_evidence
        )
    )

    history = conversation_history or []

    llm = get_llm()

    verifier = llm.with_structured_output(
        AssessmentSemanticVerification
    )

    messages = [

        SystemMessage(
            content=(
                ASSESSMENT_SEMANTIC_VERIFICATION_PROMPT
            )
        ),

        HumanMessage(
            content=f"""
CURRENT USER-PROVIDED SYSTEM INFORMATION

{system_description}


PREVIOUS CONFIRMED USER INFORMATION

{json.dumps(history, indent=4, ensure_ascii=False)}


GENERATED RISK ASSESSMENT

{assessment.model_dump_json(indent=4)}


RETRIEVED REGULATORY EVIDENCE

{regulatory_context}


VERIFICATION TASK

Critically evaluate the complete risk assessment.

Determine whether the assigned classification,
regulatory obligations, references and conclusions
are supported by the original system information
and supplied regulatory evidence.

Pay particular attention to prohibited practices,
high-risk classification conditions, transparency
obligations and regulatory applicability.

Do not assume that retrieved provisions apply
merely because they appear in the evidence.

Identify material errors, missing provisions,
unsupported assumptions and unresolved uncertainty.

Return a complete structured
AssessmentSemanticVerification response.
"""
        )
    ]

    verification = verifier.invoke(messages)

    # Ensure the original classification reflects
    # the actual assessment.

    verification.original_classification = (
        assessment.risk_classification
    )

    checks = (
        verification.checks.model_dump()
    )

    classification_matches = (
        verification.recommended_classification
        == assessment.risk_classification
    )

    # Enforce consistency between the verdict
    # and the structured verification findings.

    if verification.verdict == "Pass":

        if (
            not all(checks.values())
            or verification.issues
            or verification.missing_regulatory_provisions
            or not classification_matches
        ):

            verification.verdict = "Fail"

    return verification


def build_assessment_semantic_correction_prompt(
    response: dict,
    system_description: str,
    evidence_index: dict,
    semantic_verification: AssessmentSemanticVerification,
    conversation_history=None
):

    assessment = response["structured_response"]

    deterministic_verification = response[
        "verification"
    ]

    deterministic_feedback = (
        build_correction_prompt(
            deterministic_verification
        )
    )

    classification_evidence = (
        retrieve_classification_evidence()
    )

    combined_evidence = merge_evidence_indexes(
        evidence_index,
        classification_evidence
    )

    regulatory_context = (
        format_assessment_evidence(
            combined_evidence
        )
    )

    history = conversation_history or []

    return f"""
{ASSESSMENT_SEMANTIC_CORRECTION_PROMPT}


CURRENT USER-PROVIDED SYSTEM INFORMATION

{system_description}


PREVIOUS CONFIRMED USER INFORMATION

{json.dumps(history, indent=4, ensure_ascii=False)}


CURRENT RISK ASSESSMENT

{assessment.model_dump_json(indent=4)}


DETERMINISTIC VERIFICATION FEEDBACK

{deterministic_feedback}


SEMANTIC VERIFICATION FEEDBACK

{semantic_verification.model_dump_json(indent=4)}


RETRIEVED REGULATORY EVIDENCE

{regulatory_context}


FINAL CORRECTION TASK

Review the deterministic and semantic
verification findings.

Correct all supported material issues.

Retrieve additional regulatory provisions
where necessary.

If the recommended classification differs
from the current classification, critically
evaluate the supporting evidence before
changing the assessment.

Update all affected assessment sections.

Do not introduce unsupported assumptions.

Return a complete revised RiskAssessment.

The revised assessment will undergo
deterministic and semantic reverification.
"""
