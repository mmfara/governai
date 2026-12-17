
import re

from src.schemas import RiskAssessment


APPLICABILITY_RULES = {

    "ARTICLE 16": (
        "Confirm that the assessed organisation "
        "is a provider of a high-risk AI system "
        "before assigning provider obligations."
    ),

    "ARTICLE 26": (
        "Confirm that the assessed organisation "
        "is a deployer of a high-risk AI system "
        "and identify the applicable paragraphs."
    ),

    "ARTICLE 27": (
        "Confirm that the organisation and use case "
        "fall within the categories subject to "
        "fundamental rights impact assessment."
    ),

    "ARTICLE 49": (
        "Distinguish provider registration duties "
        "from registration duties applicable to "
        "specified public-sector deployers and "
        "persons acting on their behalf."
    ),

    "ARTICLE 50": (
        "Identify the specific paragraph, responsible "
        "actor, triggering conditions and exceptions. "
        "Do not assume that all AI systems have "
        "the same transparency obligations."
    )

}


def check_regulatory_applicability(
    assessment: RiskAssessment
):

    warnings = []

    for obligation in assessment.regulatory_obligations:

        provisions = re.findall(
            r"\bArticle\s+\d+\b",
            obligation.provision,
            flags=re.IGNORECASE
        )

        for provision in provisions:

            key = " ".join(
                provision.upper().split()
            )

            if key in APPLICABILITY_RULES:

                warnings.append({
                    "provision": obligation.provision,
                    "requirement": obligation.requirement,
                    "applicability": obligation.applicability,
                    "warning": APPLICABILITY_RULES[key],
                    "review_required": True
                })

    return warnings
