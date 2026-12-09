import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'civora.db').as_posix()}")
UPLOAD_DIR = Path(os.getenv("CIVORA_UPLOAD_DIR", BASE_DIR / "uploads"))
KNOWLEDGE_DIR = BASE_DIR / "knowledge"

# Claude model used by every agent. Effort: low | medium | high | xhigh | max.
MODEL = os.getenv("CIVORA_MODEL", "claude-opus-5-5")
EFFORT = os.getenv("CIVORA_EFFORT", "low")
# Server-side refusal fallback (Claude API only). Set to "false" on Bedrock/Vertex/Foundry.
USE_FALLBACKS = os.getenv("CIVORA_FALLBACKS", "true").lower() == "true"

# Fast mode: one LLM call per round produces all five agents' outputs (far fewer tokens).
FAST_MODE = os.getenv("CIVORA_FAST", "true").lower() == "true"

# OpenStreetMap lookups (Nominatim + Overpass) for the project location.
ENABLE_OSM = os.getenv("CIVORA_ENABLE_OSM", "true").lower() == "true"
OSM_USER_AGENT = os.getenv("CIVORA_OSM_USER_AGENT", "CIVORA-decision-support/0.1")

CORS_ORIGINS = os.getenv("CIVORA_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def llm_configured() -> bool:
    """True when Groq or Anthropic credentials are present."""
    def real(name: str) -> bool:
        v = os.getenv(name, "").strip()
        return bool(v) and not v.startswith("your-")

    if real("GROQ_API_KEY") or real("ANTHROPIC_API_KEY") or real("ANTHROPIC_AUTH_TOKEN"):
        return True
    # `ant auth login` stores a profile the SDK reads automatically.
    return (Path.home() / ".config" / "anthropic").exists()
