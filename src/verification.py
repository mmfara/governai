
import re

from src.rag import get_regulatory_page_count

from langchain_core.messages import ToolMessage

from src.rag import (
    extract_provisions as extract_regulatory_provisions,
    get_regulatory_page_count
)


def extract_provisions(text):

    return extract_regulatory_provisions(text)


def extract_retrieved_evidence(response):

    evidence_index = {}

    for message in response.get("messages", []):

        if not isinstance(message, ToolMessage):
            continue

        if message.name != "search_eu_ai_act":
            continue

        if not isinstance(message.content, str):
            continue

        if getattr(message, "status", None) == "error":
            continue

        pattern = (
            r"Source: EU AI Act\n"
            r"Provision: ([^\n]+)\n"
            r"PDF page: (\d+)\n"
            r"Retrieval method: targeted\n"
            r"Content: (.*?)"
            r"(?=\n\nSource: EU AI Act\n|\Z)"
        )

        matches = re.findall(
            pattern,
            message.content,
            flags=re.DOTALL
        )

        for provision, page, content in matches:

            provision = " ".join(
                provision.upper().split()
            )

            if not content.strip():
                continue

            evidence_index.setdefault(
                provision, {}
            )[int(page)] = content

    return evidence_index


def verify_provision(provision, evidence_index):

    extracted_provisions = extract_provisions(
        provision
    )

    missing_provisions = [
        item
        for item in extracted_provisions
        if not evidence_index.get(item)
    ]

    evidence_pages = {
        item: sorted(evidence_index[item].keys())
        for item in extracted_provisions
        if evidence_index.get(item)
    }

    return {
        "provision": provision,
        "evidence_located": (
            bool(extracted_provisions)
            and not missing_provisions
        ),
        "missing_provisions": missing_provisions,
        "retrieved_pages": evidence_pages
    }



def extract_cited_pages(text: str):

    if not text:
        return []

    max_page = get_regulatory_page_count()

    pages = set()

    pattern = re.compile(
        r"\b(?:pages?\b|pp?\.)(?:\s*:)?\s*"
        r"(\d+(?:\s*[-–—]\s*\d+)?"
        r"(?:\s*(?:,|and|&)\s*"
        r"\d+(?:\s*[-–—]\s*\d+)?)*)",
        re.IGNORECASE
    )

    for match in pattern.finditer(text):

        page_expression = match.group(1)

        page_groups = re.split(
            r"\s*(?:,|\band\b|&)\s*",
            page_expression,
            flags=re.IGNORECASE
        )

        for group in page_groups:

            numbers = re.findall(
                r"\d+",
                group
            )

            if len(numbers) == 1:

                page = int(numbers[0])

                if 1 <= page <= max_page:

                    pages.add(page)

            elif len(numbers) == 2:

                start = int(numbers[0])

                end = int(numbers[1])

                if 1 <= start <= end <= max_page:

                    pages.update(
                        range(start, end + 1)
                    )

    return sorted(pages)



def merge_evidence_indexes(existing, incoming):

    merged = {
        provision: pages.copy()
        for provision, pages in existing.items()
    }

    for provision, pages in incoming.items():

        merged.setdefault(provision, {})

        merged[provision].update(pages)

    return merged


def verify_assessment(response, evidence_index=None):

    assessment = response["structured_response"]

    if evidence_index is None:

        evidence_index = extract_retrieved_evidence(
            response
        )

    reference_results = []

    for reference in assessment.regulatory_references:

        result = verify_provision(
            reference.provision,
            evidence_index
        )

        cited_pages = extract_cited_pages(
            reference.evidence
        )

        extracted_provisions = extract_provisions(
            reference.provision
        )

        retrieved_pages = {
            page
            for pages in result["retrieved_pages"].values()
            for page in pages
        }

        # Each cited provision must have at least
        # one corresponding cited PDF page.

        each_provision_supported = (
            bool(extracted_provisions)
            and all(
                set(cited_pages).intersection(
                    result["retrieved_pages"].get(
                        provision, []
                    )
                )
                for provision in extracted_provisions
            )
        )

        result["cited_pages"] = cited_pages

        result["page_match"] = (
            bool(cited_pages)
            and set(cited_pages).issubset(
                retrieved_pages
            )
            and each_provision_supported
        )

        result["passed"] = (
            result["evidence_located"]
            and result["page_match"]
        )

        reference_results.append(result)

    obligation_results = []

    for obligation in assessment.regulatory_obligations:

        result = verify_provision(
            obligation.provision,
            evidence_index
        )

        obligation_results.append(result)

    supported_references = sum(
        item["passed"]
        for item in reference_results
    )

    retrieved_obligations = sum(
        item["evidence_located"]
        for item in obligation_results
    )

    total_references = len(reference_results)

    total_obligations = len(obligation_results)

    return {
        "retrieved_provisions": sorted(
            evidence_index.keys()
        ),
        "reference_results": reference_results,
        "obligation_results": obligation_results,
        "metrics": {
            "total_references": total_references,
            "references_passing_checks": (
                supported_references
            ),
            "reference_evidence_coverage": (
                supported_references / total_references
                if total_references else None
            ),
            "total_obligations": total_obligations,
            "obligations_with_retrieved_provisions": (
                retrieved_obligations
            ),
            "obligation_retrieval_coverage": (
                retrieved_obligations / total_obligations
                if total_obligations else None
            )
        }
    }


def get_verification_issues(verification):

    issues = []

    for reference in verification["reference_results"]:

        if not reference["evidence_located"]:

            issues.append(
                f"Reference {reference['provision']} "
                f"has no targeted regulatory evidence."
            )

        elif not reference["page_match"]:

            issues.append(
                f"Reference {reference['provision']} "
                f"has incorrect, incomplete or missing "
                f"page numbers. "
                f"Retrieved pages: "
                f"{reference['retrieved_pages']}"
            )

    for obligation in verification["obligation_results"]:

        if not obligation["evidence_located"]:

            issues.append(
                f"Obligation {obligation['provision']} "
                f"has no targeted regulatory evidence."
            )

    return issues


def build_correction_prompt(verification):

    issues = get_verification_issues(
        verification
    )

    formatted_issues = "\n".join(
        f"- {issue}"
        for issue in issues
    )

    return f"""
    Automated regulatory evidence verification
    identified the following issues:

    {formatted_issues}

    Revise the previous assessment.

    Requirements:

    1. Retrieve the exact missing regulatory
       provisions using search_eu_ai_act.

    2. Verify whether each provision actually
       supports the associated legal claim.

    3. Correct inaccurate regulatory references
       and PDF page numbers.

    4. Include short supporting regulatory extracts.

    5. Distinguish provider obligations from
       deployer obligations.

    6. Remove or qualify obligations that are
       unsupported or inapplicable.

    7. Do not remove valid references merely
       to pass automated verification.

    8. Preserve relevant risks, mitigation measures
       and information supplied by the user.

    9. Return the complete revised structured
       risk assessment.

    10. When citing multiple regulatory provisions
        in a single reference, provide supporting
        PDF page numbers for each provision.

    The revised assessment remains a draft
    requiring human review.

    During correction, reassess the legal
    applicability of each obligation, not just
    whether its regulatory provision was retrieved.

    Retrieve Article 26 for high-risk deployers
    and Article 16 for high-risk providers.

    Preserve all material facts supplied by the
    user, including organisational role, intended
    purpose and whether the system interacts
    directly with natural persons.

    Do not retain an obligation merely because
    its provision and page number pass verification.
    """
