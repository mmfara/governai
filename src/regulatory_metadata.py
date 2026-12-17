
import hashlib

from functools import lru_cache

from src.config import (
    EU_AI_ACT_PATH,
    REGULATORY_TITLE,
    REGULATORY_VERSION,
    REGULATORY_SOURCE_TYPE,
    REGULATORY_SOURCE_URL,
    REGULATORY_AMENDMENTS,
    REGULATORY_INDEX_NAME
)

from src.rag import get_regulatory_page_count


@lru_cache(maxsize=1)
def get_document_hash():

    sha256 = hashlib.sha256()

    with EU_AI_ACT_PATH.open("rb") as file:

        for block in iter(
            lambda: file.read(65536),
            b""
        ):

            sha256.update(block)

    return sha256.hexdigest()


def get_regulatory_metadata():

    return {

        "regulation": REGULATORY_TITLE,

        "version": REGULATORY_VERSION,

        "source_type": REGULATORY_SOURCE_TYPE,

        "document_name": EU_AI_ACT_PATH.name,

        "source_url": REGULATORY_SOURCE_URL,

        "amendments": list(
            REGULATORY_AMENDMENTS
        ),

        "pdf_pages": get_regulatory_page_count(),

        "document_sha256": get_document_hash(),

        "vectorstore": REGULATORY_INDEX_NAME,

        "source_authentication": (
            "Not independently verified"
        )
    }


def get_regulatory_version_context():

    metadata = get_regulatory_metadata()

    return f"""
    REGULATORY KNOWLEDGE BASE

    Regulation: {metadata['regulation']}

    Regulatory version: {metadata['version']}

    Source type: {metadata['source_type']}

    Document: {metadata['document_name']}

    PDF pages: {metadata['pdf_pages']}

    Incorporated amendments:
    {', '.join(metadata['amendments'])}

    REGULATORY SOURCE REQUIREMENTS

    1. Ground regulatory interpretations in the
       retrieved evidence from this document.

    2. Use PDF page numbers from this specific
       regulatory version.

    3. Do not reuse page numbers or regulatory
       wording from earlier document versions
       unless explicitly supplied for comparison.

    4. Do not assume amendments, guidance or
       legislative developments beyond the
       configured regulatory knowledge base.

    5. Distinguish the regulatory document version
       from the date of the assessment.

    6. Do not describe the consolidated document
       as independently authenticated or guaranteed
       to represent the latest applicable law.

    7. Consolidated texts are documentation tools.
       Authentic legal texts are those published
       in the Official Journal.

    8. Distinguish publication dates, entry into
       force and applicable compliance deadlines.

    9. Where regulatory applicability is uncertain,
       communicate that uncertainty explicitly.
    """
