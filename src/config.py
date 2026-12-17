import os
from pathlib import Path
from dotenv import load_dotenv

# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
VECTORSTORE_DIR = BASE_DIR / "vectorstore"
REPORTS_DIR = BASE_DIR / "reports"

# Load environment variables
load_dotenv(BASE_DIR / ".env")

# Model configuration
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

OPENAI_MODEL = os.getenv(
    "OPENAI_MODEL", "gpt-4o-mini"
)

EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL", "text-embedding-3-small"
)

# Regulatory knowledge base configuration

EU_AI_ACT_ORIGINAL_PATH = DATA_DIR / "EU_AI_Act.pdf"

EU_AI_ACT_PATH = DATA_DIR / "EU_AI_Act_Updated.pdf"

REGULATORY_TITLE = "Regulation (EU) 2024/1689"

REGULATORY_VERSION = "2026-07-27"

REGULATORY_SOURCE_TYPE = "Consolidated text"

REGULATORY_AMENDMENTS = [
    "Regulation (EU) 2026/1744"
]

REGULATORY_SOURCE_URL = (
    "https://eur-lex.europa.eu/eli/reg/2024/1689"
)

REGULATORY_INDEX_NAME = "eu_ai_act_2026_07_27"

# RAG configuration
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
RETRIEVAL_K = 8
MAX_CORRECTION_ATTEMPTS = 2

# Validate configuration
if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY is missing from .env")