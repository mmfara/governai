from typing import List, Literal
from pydantic import BaseModel, Field


class RegulatoryReference(BaseModel):

    provision: str = Field(
        description="Relevant article or annex of the regulation"
    )

    explanation: str = Field(
        description="Explanation of why the provision is relevant"
    )

    evidence: str = Field(
        description="Supporting retrieved evidence, or an explicit "
                    "statement that evidence is unavailable"
    )


class IdentifiedRisk(BaseModel):

    category: Literal[
        "Fairness",
        "Transparency",
        "Privacy",
        "Safety",
        "Human Oversight",
        "Accountability"
    ]

    description: str = Field(
        description="Description of the identified risk"
    )

    severity: Literal[
        "Low",
        "Medium",
        "High",
        "Critical"
    ]

    affected_stakeholders: List[str] = Field(
        description="Individuals or groups potentially affected"
    )

    mitigation_measures: List[str] = Field(
        description="Recommended measures to mitigate the risk"
    )


class RegulatoryObligation(BaseModel):

    provision: str

    requirement: str

    applicability: Literal[
        "Likely applicable",
        "Potentially applicable",
        "Uncertain"
    ]

    recommended_action: str


class RiskAssessment(BaseModel):

    system_name: str

    system_description: str

    intended_purpose: str

    risk_classification: Literal[
        "Potentially prohibited",
        "Potentially high-risk",
        "Potential transparency obligations",
        "No identified high-risk classification",
        "Insufficient information"
    ]

    classification_reasoning: str

    regulatory_references: List[RegulatoryReference]

    identified_risks: List[IdentifiedRisk]

    regulatory_obligations: List[RegulatoryObligation]

    human_oversight_measures: List[str]

    missing_information: List[str]

    assessment_limitations: List[str]

    executive_summary: str



class IntentClassification(BaseModel):

    intent: Literal[
        "regulatory_question",
        "risk_assessment",
        "assessment_update",
        "general_assistance",
        "clarification_required"
    ] = Field(
        description="The primary intention of the user's message"
    )

    reasoning: str = Field(
        description="Brief justification for the selected intent"
    )

    clarification_question: str = Field(
        default="",
        description=(
            "A question requesting missing information "
            "when clarification is required"
        )
    )


class RegulatoryAnswer(BaseModel):

    question: str = Field(
        description="The regulatory question asked by the user"
    )

    answer: str = Field(
        description="A direct answer grounded in retrieved evidence"
    )

    key_points: List[str] = Field(
        description="Important regulatory points relevant to the question"
    )

    regulatory_references: List[RegulatoryReference] = Field(
        description="Supporting regulatory provisions and evidence"
    )

    limitations: List[str] = Field(
        description="Uncertainties and limitations of the answer"
    )

    evidence_sufficient: bool = Field(
        description=(
            "Whether the retrieved evidence is sufficient "
            "to answer the question"
        )
    )


class SemanticIssue(BaseModel):

    category: Literal[
        "Factual accuracy",
        "Logical consistency",
        "Regulatory applicability",
        "Completeness",
        "Evidence grounding",
        "Question relevance"
    ]

    description: str

    supporting_evidence: str

    recommended_correction: str


class SemanticVerification(BaseModel):

    verdict: Literal[
        "Pass",
        "Fail",
        "Uncertain"
    ]

    directly_answers_question: bool

    factually_supported: bool

    logically_consistent: bool

    preserves_conditions_and_exceptions: bool

    issues: List[SemanticIssue]

    summary: str



class AssessmentSemanticIssue(BaseModel):

    category: Literal[
        "Classification correctness",
        "Regulatory applicability",
        "Reference completeness",
        "Evidence grounding",
        "Logical consistency",
        "Conditions and exceptions",
        "Information sufficiency"
    ]

    severity: Literal[
        "Low",
        "Medium",
        "High",
        "Critical"
    ]

    description: str = Field(
        description=(
            "Description of the detected semantic "
            "or regulatory assessment issue"
        )
    )

    supporting_evidence: str = Field(
        description=(
            "Relevant retrieved regulatory evidence "
            "supporting the identified issue, or an "
            "explicit explanation of missing evidence"
        )
    )

    recommended_correction: str = Field(
        description=(
            "Specific correction required to address "
            "the identified issue"
        )
    )


class AssessmentVerificationChecks(BaseModel):

    classification_correct: bool = Field(
        description=(
            "Whether the assigned classification is "
            "supported by the system description "
            "and regulatory evidence"
        )
    )

    regulatory_applicability_correct: bool = Field(
        description=(
            "Whether regulatory obligations correctly "
            "reflect the organisation's role, intended "
            "purpose and applicable legal conditions"
        )
    )

    references_complete: bool = Field(
        description=(
            "Whether material regulatory provisions "
            "necessary to support the assessment "
            "have been included"
        )
    )

    evidence_grounded: bool = Field(
        description=(
            "Whether material regulatory claims are "
            "supported by retrieved evidence"
        )
    )

    logically_consistent: bool = Field(
        description=(
            "Whether the classification, reasoning, "
            "obligations and executive summary "
            "are logically consistent"
        )
    )

    preserves_conditions_and_exceptions: bool = Field(
        description=(
            "Whether relevant regulatory conditions, "
            "exceptions and limitations are preserved"
        )
    )

    handles_missing_information: bool = Field(
        description=(
            "Whether missing information and "
            "uncertainty are handled appropriately "
            "without unsupported assumptions"
        )
    )


class AssessmentSemanticVerification(BaseModel):

    verdict: Literal[
        "Pass",
        "Fail",
        "Uncertain"
    ]

    original_classification: Literal[
        "Potentially prohibited",
        "Potentially high-risk",
        "Potential transparency obligations",
        "No identified high-risk classification",
        "Insufficient information"
    ]

    recommended_classification: Literal[
        "Potentially prohibited",
        "Potentially high-risk",
        "Potential transparency obligations",
        "No identified high-risk classification",
        "Insufficient information"
    ]

    classification_reasoning: str = Field(
        description=(
            "Evidence-grounded reasoning supporting "
            "the recommended classification"
        )
    )

    checks: AssessmentVerificationChecks

    issues: List[AssessmentSemanticIssue]

    missing_regulatory_provisions: List[str] = Field(
        description=(
            "Material regulatory provisions missing "
            "from the assessment or required for "
            "reliable verification"
        )
    )

    summary: str = Field(
        description=(
            "Overall semantic verification findings "
            "and remaining uncertainties"
        )
    )
