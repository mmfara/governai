from src.rag import (
    retrieve_regulations,
    format_regulatory_context
)


def main():

    query = """
    EU AI Act Annex III employment and recruitment
    AI systems used to analyse and filter job applications
    and evaluate candidates.
    """

    documents = retrieve_regulations(query)

    context = format_regulatory_context(documents)

    print(context)


if __name__ == "__main__":
    main()