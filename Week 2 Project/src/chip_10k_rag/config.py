"""Central configuration: loads .env and builds the shared clients."""

import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

# Corpus
TICKERS = ["NVDA", "AMD", "INTC"]
RAW_DIR = PROJECT_ROOT / "data" / "raw"

# Pinecone
INDEX_NAME = "chip-10k-rag"
EMBED_DIM = 1536  # text-embedding-3-small
PINECONE_CLOUD = "aws"
PINECONE_REGION = "us-east-1"  # free Starter tier region
NAMESPACES = {"fixed": "fixed", "semantic": "semantic"}
RERANK_MODEL = "bge-reranker-v2-m3"

# Models
EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "openrouter")  # "openai" | "openrouter"
CHAT_MODEL = os.getenv("CHAT_MODEL", "openai/gpt-4o-mini")  # plan / grade / rewrite (cheap, structured output)
ANSWER_MODEL = os.getenv("ANSWER_MODEL", "openai/gpt-4o-mini")  # final answer (arithmetic + citations)
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


def require(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing {name} in .env (see .env.example)")
    return value


def get_embeddings() -> OpenAIEmbeddings:
    if EMBEDDING_PROVIDER == "openrouter":
        return OpenAIEmbeddings(
            model=f"openai/{EMBEDDING_MODEL}",
            base_url=OPENROUTER_BASE_URL,
            api_key=require("OPENROUTER_API_KEY"),
            check_embedding_ctx_length=False,
        )
    return OpenAIEmbeddings(model=EMBEDDING_MODEL, api_key=require("OPENAI_API_KEY"))


def get_llm(temperature: float = 0.0, model: str | None = None) -> ChatOpenAI:
    """Chat model via OpenRouter (uses course credits)."""
    return ChatOpenAI(
        model=model or CHAT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=require("OPENROUTER_API_KEY"),
        temperature=temperature,
    )
