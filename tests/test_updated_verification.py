
import pytest

from types import SimpleNamespace

from src.verification import (
    extract_provisions,
    extract_cited_pages,
    verify_assessment
)

from src.regulatory_qa import (
    extract_explicit_provisions
)

from src.rag import (
    retrieve_regulatory_section,
    get_regulatory_page_count
)

from src.qa_verification import (
    verify_regulatory_answer
)

from src.schemas import (
    RegulatoryAnswer,
    RegulatoryReference
)


# TEST GROUP 1: Provision recognition

@pytest.mark.parametrize(
    "query, expected",
    [
        (
            "Article 4a",
            ["ARTICLE 4A"]
        ),
        (
            "Article 75 and Article 75b",
            ["ARTICLE 75", "ARTICLE 75B"]
        ),
        (
            "Article 60a and Annex XIV",
            ["ARTICLE 60A", "ANNEX XIV"]
        ),
        (
            "Article 75d",
            ["ARTICLE 75D"]
        )
    ]
)
def test_provision_recognition(query, expected):

    assert extract_provisions(query) == expected


# TEST GROUP 2: Page citation extraction

@pytest.mark.parametrize(
    "citation, expected",
    [
        ("Page 151", [151]),
        ("Pages 149-151", [149, 150, 151]),
        ("Pages 150–151", [150, 151]),
        ("Page 152", []),
        ("Page 0", []),
        ("Pages 151-149", []),
        ("PDF page: 150", [150]),
        ("Page 39 and page 40", [39, 40])
    ]
)
def test_page_citation_extraction(citation, expected):

    assert extract_cited_pages(citation) == expected


# TEST GROUP 3: Regulatory QA provision extraction

@pytest.mark.parametrize(
    "query, expected",
    [
        (
            "Explain Article 4a",
            ["Article 4a"]
        ),
        (
            "Compare Articles 75a and 75b",
            ["Article 75a", "Article 75b"]
        ),
        (
            "Explain Articles 4, 4a and 5",
            ["Article 4", "Article 4a", "Article 5"]
        ),
        (
            "Compare Annexes III and XIV",
            ["Annex III", "Annex XIV"]
        ),
        (
            "Explain Article 60a and Annex XIV",
            ["Article 60a", "Annex XIV"]
        )
    ]
)
def test_qa_provision_extraction(query, expected):

    assert extract_explicit_provisions(query) == expected


# TEST GROUP 4: Document page count

def test_document_page_count():

    assert get_regulatory_page_count() == 151


# TEST GROUP 5: Regulatory QA citation verification

@pytest.mark.parametrize(
    "page, expected_pass",
    [
        (151, True),
        (150, True),
        (152, False),
        (149, False),
        (0, False)
    ]
)
def test_qa_citation_verification(page, expected_pass):

    documents = retrieve_regulatory_section(
        "Annex XIV"
    )

    assert documents

    answer = RegulatoryAnswer(

        question="What is Annex XIV?",

        answer="Synthetic citation verification test.",

        key_points=[],

        regulatory_references=[

            RegulatoryReference(

                provision="Annex XIV",

                explanation="Citation verification test.",

                evidence=f"Supporting text, PDF page {page}."
            )
        ],

        limitations=[],

        evidence_sufficient=True
    )

    response = {

        "structured_response": answer,

        "retrieved_documents": documents,

        "requested_provisions": ["Annex XIV"]
    }

    verification = verify_regulatory_answer(
        response
    )

    assert (
        verification["reference_results"][0]["passed"]
        == expected_pass
    )

    assert bool(verification["issues"]) == (
        not expected_pass
    )


# TEST GROUP 6: Multiple-provision assessment citations

@pytest.mark.parametrize(
    "citation, expected_pass",
    [
        ("Page 17 and page 131", True),
        ("Page 17", False),
        ("Page 131", False),
        ("Page 17 and page 152", False),
        ("Page 17 and page 100", False),
        ("No page provided", False)
    ]
)
def test_multiple_provision_citations(
    citation,
    expected_pass
):

    evidence_index = {

        "ARTICLE 6": {
            17: "Synthetic Article 6 evidence.",
            18: "Synthetic Article 6 evidence."
        },

        "ANNEX III": {
            131: "Synthetic Annex III evidence.",
            132: "Synthetic Annex III evidence."
        }
    }

    assessment = SimpleNamespace(

        regulatory_references=[

            RegulatoryReference(

                provision="Article 6 and Annex III",

                explanation="Multiple-provision test.",

                evidence=citation
            )
        ],

        regulatory_obligations=[]
    )

    response = {
        "structured_response": assessment
    }

    verification = verify_assessment(

        response,

        evidence_index=evidence_index
    )

    assert (
        verification["reference_results"][0]["passed"]
        == expected_pass
    )
