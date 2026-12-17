from src.rag import (
    load_regulatory_sections,
    retrieve_regulatory_section
)


def main():

    sections = load_regulatory_sections()

    print("\n--- REGULATORY SECTION INDEX ---\n")

    print("Sections identified:", len(sections))

    print("\nAvailable sections:")

    print(list(sections.keys()))

    provisions = [
    "Article 5",
    "Article 6",
    "Article 9",
    "Article 14",
    "Article 26",
    "Article 27",
    "Article 49",
    "Article 50",
    "Annex III"]

    for provision in provisions:

        print("\n" + "=" * 60)

        print("Requested provision:", provision)

        documents = retrieve_regulatory_section(
            provision
        )

        if not documents:

            print("FAILED: Provision not found.")

            continue

        print("Documents retrieved:", len(documents))

        for document in documents:

            print(
                "PDF page:",
                document.metadata["page"] + 1
            )

        print("\nBeginning of provision:\n")

        print(documents[0].page_content[:1500])


if __name__ == "__main__":
    main()