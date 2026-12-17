
import re

from functools import lru_cache

from langchain_core.documents import Document

from langchain_community.document_loaders import PyPDFLoader

from langchain_community.vectorstores import FAISS

from langchain_text_splitters import (
    RecursiveCharacterTextSplitter
)

from src.models import get_embeddings

from src.config import (
    EU_AI_ACT_PATH,
    VECTORSTORE_DIR,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    RETRIEVAL_K,
    REGULATORY_TITLE,
    REGULATORY_VERSION,
    REGULATORY_SOURCE_TYPE,
    REGULATORY_SOURCE_URL,
    REGULATORY_INDEX_NAME
)


INDEX_PATH = VECTORSTORE_DIR / REGULATORY_INDEX_NAME


# Regulatory provision patterns

PROVISION_PATTERN = re.compile(
    r"\bArticle\s+\d+[a-z]?\b"
    r"|\bAnnex\s+[IVXLCDM]+\b",
    re.IGNORECASE
)


HEADING_PATTERN = re.compile(
    r"^\s*(Article\s+\d+[a-z]?"
    r"|ANNEX\s+[IVXLCDM]+)\s*$",
    re.IGNORECASE
)


def normalize_provision(provision: str):

    return " ".join(
        provision.upper().split()
    )


def extract_provisions(text: str):

    provisions = PROVISION_PATTERN.findall(text)

    return list(
        dict.fromkeys(
            normalize_provision(provision)
            for provision in provisions
        )
    )


# STEP 1: Load the regulatory document

@lru_cache(maxsize=1)
def load_regulatory_document():

    if not EU_AI_ACT_PATH.exists():

        raise FileNotFoundError(
            f"Regulatory document not found: "
            f"{EU_AI_ACT_PATH}"
        )

    loader = PyPDFLoader(
        str(EU_AI_ACT_PATH)
    )

    documents = loader.load()

    for document in documents:

        document.metadata.update(
            {
                "regulatory_title": REGULATORY_TITLE,
                "regulatory_version": REGULATORY_VERSION,
                "source_type": REGULATORY_SOURCE_TYPE,
                "source_url": REGULATORY_SOURCE_URL,
                "document_name": EU_AI_ACT_PATH.name
            }
        )

    return documents


def get_regulatory_page_count():

    return len(
        load_regulatory_document()
    )


# STEP 2: Define expected regulatory provisions

def get_expected_sections():

    sections = []

    additional_articles = {
        4: ["4A"],
        60: ["60A"],
        75: ["75A", "75B", "75C", "75D"]
    }

    for number in range(1, 114):

        sections.append(
            f"ARTICLE {number}"
        )

        for additional in additional_articles.get(
            number, []
        ):

            sections.append(
                f"ARTICLE {additional}"
            )

    annexes = [
        "I", "II", "III", "IV",
        "V", "VI", "VII", "VIII",
        "IX", "X", "XI", "XII",
        "XIII", "XIV"
    ]

    sections.extend(
        f"ANNEX {annex}"
        for annex in annexes
    )

    return sections


# STEP 3: Extract regulatory sections

@lru_cache(maxsize=1)
def load_regulatory_sections():

    documents = load_regulatory_document()

    sections = {}

    expected_sections = get_expected_sections()

    current_section = None

    section_index = 0

    for document in documents:

        page_number = (
            document.metadata.get("page", 0) + 1
        )

        for line in document.page_content.splitlines():

            heading = HEADING_PATTERN.match(line)

            if heading:

                candidate = normalize_provision(
                    heading.group(1)
                )

                if (
                    section_index < len(expected_sections)
                    and candidate
                    == expected_sections[section_index]
                ):

                    current_section = candidate

                    sections[current_section] = []

                    section_index += 1

            if current_section:

                sections[current_section].append(
                    (page_number, line)
                )

    if section_index != len(expected_sections):

        missing_sections = [
            section
            for section in expected_sections
            if section not in sections
        ]

        raise ValueError(
            "Regulatory indexing incomplete. "
            f"Found {section_index} of "
            f"{len(expected_sections)} sections. "
            f"Missing sections: {missing_sections}"
        )

    return sections


# STEP 4: Targeted regulatory retrieval

def retrieve_regulatory_section(provision: str):

    sections = load_regulatory_sections()

    key = normalize_provision(provision)

    lines = sections.get(key, [])

    if not lines:

        return []

    pages = {}

    for page_number, line in lines:

        pages.setdefault(
            page_number, []
        ).append(line)

    documents = []

    for page_number, page_lines in pages.items():

        document = Document(

            page_content="\n".join(page_lines),

            metadata={
                "page": page_number - 1,
                "provision": key,
                "retrieval_method": "targeted",
                "regulatory_title": REGULATORY_TITLE,
                "regulatory_version": REGULATORY_VERSION,
                "source_type": REGULATORY_SOURCE_TYPE,
                "source_url": REGULATORY_SOURCE_URL,
                "document_name": EU_AI_ACT_PATH.name
            }
        )

        documents.append(document)

    return documents


# STEP 5: Build the version-specific vectorstore

def build_vectorstore():

    documents = load_regulatory_document()

    # Validate section extraction before embedding.

    sections = load_regulatory_sections()

    splitter = RecursiveCharacterTextSplitter(

        chunk_size=CHUNK_SIZE,

        chunk_overlap=CHUNK_OVERLAP
    )

    chunks = splitter.split_documents(
        documents
    )

    print("\n--- REGULATORY KNOWLEDGE BASE ---")

    print("Document:", EU_AI_ACT_PATH.name)

    print("Version:", REGULATORY_VERSION)

    print("Pages loaded:", len(documents))

    print("Sections indexed:", len(sections))

    print("Chunks created:", len(chunks))

    embeddings = get_embeddings()

    vectorstore = FAISS.from_documents(
        chunks,
        embeddings
    )

    INDEX_PATH.mkdir(
        parents=True,
        exist_ok=True
    )

    vectorstore.save_local(
        str(INDEX_PATH)
    )

    print("Vectorstore location:", INDEX_PATH)

    print(
        "Regulatory vectorstore created successfully"
    )

    return vectorstore


# STEP 6: Load the correct vectorstore

@lru_cache(maxsize=1)
def load_vectorstore():

    required_files = [
        INDEX_PATH / "index.faiss",
        INDEX_PATH / "index.pkl"
    ]

    if not all(
        file.exists()
        for file in required_files
    ):

        return build_vectorstore()

    return FAISS.load_local(

        str(INDEX_PATH),

        get_embeddings(),

        allow_dangerous_deserialization=True
    )


# STEP 7: Hybrid regulatory retrieval

def retrieve_regulations(query: str):

    vectorstore = load_vectorstore()

    semantic_documents = (
        vectorstore.similarity_search(
            query,
            k=RETRIEVAL_K
        )
    )

    provisions = extract_provisions(query)

    targeted_documents = []

    for provision in provisions:

        targeted_documents.extend(
            retrieve_regulatory_section(
                provision
            )
        )

    combined_documents = (
        targeted_documents
        + semantic_documents
    )

    unique_documents = []

    seen = set()

    for document in combined_documents:

        key = (
            document.metadata.get("page"),
            document.page_content
        )

        if key not in seen:

            seen.add(key)

            unique_documents.append(document)

    return unique_documents


# STEP 8: Format regulatory evidence

def format_regulatory_context(documents):

    context = []

    for document in documents:

        metadata = document.metadata

        page = metadata.get("page")

        page_number = (
            page + 1
            if isinstance(page, int)
            else "Unknown"
        )

        provision = metadata.get(
            "provision",
            "Not explicitly indexed"
        )

        retrieval_method = metadata.get(
            "retrieval_method",
            "semantic"
        )

        context.append(

            f"Source: EU AI Act\n"

            f"Provision: {provision}\n"

            f"PDF page: {page_number}\n"

            f"Retrieval method: {retrieval_method}\n"

            f"Content: {document.page_content}"
        )

    return "\n\n".join(context)


if __name__ == "__main__":

    build_vectorstore()
