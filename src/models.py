from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from src.config import (
    OPENAI_API_KEY,
    OPENAI_MODEL,
    EMBEDDING_MODEL
)


def get_llm():
    return ChatOpenAI(
        model=OPENAI_MODEL,
        api_key=OPENAI_API_KEY,
        temperature=0
    )


def get_embeddings():
    return OpenAIEmbeddings(
        model=EMBEDDING_MODEL,
        api_key=OPENAI_API_KEY
    )