
from src.verification import (
    extract_provisions,
    extract_cited_pages
)


def build_qa_evidence_index(documents):

    evidence_index = {}

    for document in documents:

        metadata = document.metadata

        if metadata.get("retrieval_method") != "targeted":

            continue

        provision = metadata.get("provision")

        page = metadata.get("page")

        if not provision or not isinstance(page, int):

            continue

        provision = " ".join(
            provision.upper().split()
        )

        page_number = page + 1

        evidence_index.setdefault(
            provision, {}
        )[page_number] = document.page_content

    return evidence_index


def verify_regulatory_answer(response: dict):

    answer = response["structured_response"]

    documents = response.get(
        "retrieved_documents", []
    )

    requested_provisions = response.get(
        "requested_provisions", []
    )

    evidence_index = build_qa_evidence_index(
        documents
    )

    reference_results = []

    issues = []

    cited_provisions = set()

    for reference in answer.regulatory_references:

        provisions = extract_provisions(
            reference.provision
        )

        cited_pages = extract_cited_pages(
            reference.evidence
        )

        missing_provisions = [
            provision
            for provision in provisions
            if provision not in evidence_index
        ]

        evidence_located = (
            bool(provisions)
            and not missing_provisions
        )

        retrieved_pages = {
            provision: sorted(
                evidence_index.get(
                    provision, {}
                ).keys()
            )
            for provision in provisions
        }

        # Check that every cited page belongs to
        # at least one referenced provision.

        available_pages = set()

        for pages in retrieved_pages.values():

            available_pages.update(pages)

        # Also require each referenced provision
        # to have at least one matching cited page.

        each_provision_supported = (
            bool(provisions)
            and all(
                set(cited_pages).intersection(
                    retrieved_pages[provision]
                )
                for provision in provisions
            )
        )

        page_match = (
            bool(cited_pages)
            and set(cited_pages).issubset(
                available_pages
            )
            and each_provision_supported
        )

        passed = (
            evidence_located
            and page_match
        )

        cited_provisions.update(provisions)

        reference_results.append(
            {
                "provision": reference.provision,
                "evidence_located": evidence_located,
                "missing_provisions": missing_provisions,
                "cited_pages": cited_pages,
                "retrieved_pages": retrieved_pages,
                "page_match": page_match,
                "passed": passed
            }
        )

        if not evidence_located:

            issues.append(
                f"Supporting evidence not located "
                f"for {reference.provision}."
            )

        if not page_match:

            issues.append(
                f"Missing or incorrect PDF page "
                f"citations for {reference.provision}."
            )

    missing_requested_provisions = [
        provision
        for provision in requested_provisions
        if provision.upper() not in evidence_index
    ]

    uncited_requested_provisions = [
        provision
        for provision in requested_provisions
        if provision.upper() not in cited_provisions
    ]

    if answer.evidence_sufficient:

        if not answer.regulatory_references:

            issues.append(
                "The answer claims sufficient evidence "
                "but contains no regulatory references."
            )

        for provision in missing_requested_provisions:

            issues.append(
                f"Requested provision not retrieved: "
                f"{provision}."
            )

        for provision in uncited_requested_provisions:

            issues.append(
                f"Requested provision not cited: "
                f"{provision}."
            )

    total_references = len(reference_results)

    references_passing = sum(
        result["passed"]
        for result in reference_results
    )

    coverage = (
        references_passing / total_references
        if total_references else None
    )

    if issues:

        status = "Issues detected"

    elif not answer.evidence_sufficient:

        status = "Insufficient evidence"

    else:

        status = "No detected citation issues"

    return {
        "status": status,

        "retrieved_provisions": sorted(
            evidence_index.keys()
        ),

        "requested_provisions": requested_provisions,

        "missing_requested_provisions": (
            missing_requested_provisions
        ),

        "uncited_requested_provisions": (
            uncited_requested_provisions
        ),

        "reference_results": reference_results,

        "issues": issues,

        "metrics": {
            "total_references": total_references,

            "references_passing_checks": (
                references_passing
            ),

            "reference_evidence_coverage": coverage
        }
    }
