"""Settings: models per agent, OpenRouter client, file filters and size limits."""
import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")
if not os.getenv("OPENROUTER_API_KEY"):
    # Until this project has its own key file, reuse the Week 2 one (read by code only).
    load_dotenv(PROJECT_ROOT.parents[1] / "Week 2 Project" / ".env")

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-4o-mini"

# One setting per agent, so any single agent can move to another model later
# (e.g. MODEL_SECURITY=qwen/qwen3-coder) without touching code.
MODELS = {
    "bugs": os.getenv("MODEL_BUGS", DEFAULT_MODEL),
    "security": os.getenv("MODEL_SECURITY", DEFAULT_MODEL),
    "tests": os.getenv("MODEL_TESTS", DEFAULT_MODEL),
    "critic": os.getenv("MODEL_CRITIC", DEFAULT_MODEL),
}

CODE_SUFFIXES = {".py"}            # Python only for now
MAX_FILE_LINES = 600               # bigger files are reviewed only around the changed lines
MAX_FILES = 12                     # per PR; the rest are listed as "not reviewed"
SEVERITIES = ["critical", "high", "medium", "low"]
REPORTS_DIR = PROJECT_ROOT / "reports"
MIN_CONFIDENCE = int(os.getenv("MIN_CONFIDENCE", "4"))   # critic confidence (1-5) needed to keep a finding
MAX_PER_FILE = 6
MAX_PER_PR = 15
# Repos the agent may post review comments to (comma-separated "owner/name"). Empty = never post.
POST_REPOS = {r.strip() for r in os.getenv("POST_REPOS", "").split(",") if r.strip()}


def require(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} is not set. Add it to {PROJECT_ROOT / '.env'} (see .env.example).")
    return value


@lru_cache(maxsize=None)
def get_llm(role: str) -> ChatOpenAI:
    return ChatOpenAI(
        model=MODELS.get(role, DEFAULT_MODEL),
        base_url=OPENROUTER_BASE_URL,
        api_key=require("OPENROUTER_API_KEY"),
        temperature=0,
        timeout=90,
        max_retries=2,
    )
