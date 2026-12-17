
from src.rag import (
    load_regulatory_sections,
    retrieve_regulatory_section,
    get_regulatory_page_count,
    extract_provisions,
    get_expected_sections
)

from src.config import (
    REGULATORY_VERSION,
    EU_AI_ACT_PATH
)


def main():

    print("\n--- UPDATED REGULATORY RETRIEVAL TEST ---")

    print("Document:", EU_AI_ACT_PATH.name)

    print("Version:", REGULATORY_VERSION)

    page_count = get_regulatory_page_count()

    print("PDF pages:", page_count)

    sections = load_regulatory_sections()

    expected_sections = get_expected_sections()

    print("Expected sections:", len(expected_sections))

    print("Indexed sections:", len(sections))

    assert page_count == 151

    assert len(sections) == 133

    assert list(sections.keys()) == expected_sections

    test_provisions = [
        "Article 4",
        "Article 4a",
        "Article 5",
        "Article 6",
        "Article 14",
        "Article 26",
        "Article 27",
        "Article 49",
        "Article 50",
        "Article 53",
        "Article 55",
        "Article 56",
        "Article 60",
        "Article 60a",
        "Article 75",
        "Article 75a",
        "Article 75b",
        "Article 75c",
        "Article 75d",
        "Article 76",
        "Article 113",
        "Annex III",
        "Annex XIII",
        "Annex XIV"
    ]

    print("\n--- TARGETED RETRIEVAL ---")

    for provision in test_provisions:

        documents = retrieve_regulatory_section(
            provision
        )

        assert documents, (
            f"No documents found for {provision}"
        )

        pages = [
            document.metadata["page"] + 1
            for document in documents
        ]

        for document in documents:

            assert (
                document.metadata["regulatory_version"]
                == REGULATORY_VERSION
            )

            assert (
                document.metadata["provision"]
                == provision.upper()
            )

        print(
            f"{provision}: "
            f"PDF pages {pages}"
        )

    print("\n--- PROVISION RECOGNITION ---")

    test_cases = [
        (
            "Explain Article 4a",
            ["ARTICLE 4A"]
        ),
        (
            "Compare Article 75 and Article 75b",
            ["ARTICLE 75", "ARTICLE 75B"]
        ),
        (
            "What is Annex XIV?",
            ["ANNEX XIV"]
        ),
        (
            "Explain Article 60a and Article 60",
            ["ARTICLE 60A", "ARTICLE 60"]
        )
    ]

    for query, expected in test_cases:

        actual = extract_provisions(query)

        assert actual == expected, (
            f"Expected {expected}, got {actual}"
        )

        print(query, "->", actual)

    print("\n--- INVALID PROVISION TEST ---")

    assert retrieve_regulatory_section(
        "Article 999"
    ) == []

    print("Article 999: Correctly not found")

    print("\nALL UPDATED RETRIEVAL TESTS PASSED")


if __name__ == "__main__":

    main()
