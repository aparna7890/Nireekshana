"""Central configuration, loaded from environment variables (.env)."""
import os
from dotenv import load_dotenv

load_dotenv()


def _bool(name: str, default: bool) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
MOCK_MODE = _bool("MOCK_MODE", True)

# Which provider call_claude() actually hits when MOCK_MODE=false.
# "anthropic"        -> real Claude API (default)
# "openai_compatible" -> any provider exposing an OpenAI-style /chat/completions
#                        endpoint (OpenAI itself, Groq, Together, Fireworks,
#                        a local Ollama server, etc.) — swap by changing
#                        these three values, no pipeline code changes needed.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "anthropic")
OPENAI_COMPATIBLE_API_KEY = os.getenv("OPENAI_COMPATIBLE_API_KEY", "")
OPENAI_COMPATIBLE_BASE_URL = os.getenv("OPENAI_COMPATIBLE_BASE_URL", "https://api.openai.com/v1")

RELEVANCE_MODEL = os.getenv("RELEVANCE_MODEL", "claude-haiku-4-5")
FEASIBILITY_MODEL = os.getenv("FEASIBILITY_MODEL", "claude-haiku-4-5")
CRITERIA_MODEL = os.getenv("CRITERIA_MODEL", "claude-haiku-4-5")
SUMMARY_MODEL = os.getenv("SUMMARY_MODEL", "claude-haiku-4-5")

DB_PATH = os.getenv("DB_PATH", "data/db/triage.sqlite3")

# Retrieval / chunking tunables
CHUNK_MAX_CHARS = 1200
TOP_K_PASSAGES_PER_CRITERION = 3

# Originality
ORIGINALITY_NEAR_DUPLICATE_THRESHOLD = 0.86

# Embedding model (local, no API)
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"