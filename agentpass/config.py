import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


def _get(name, default=None):
    """Read from env/.env first, then from Streamlit Cloud secrets."""
    value = os.getenv(name)
    if value:
        return value
    try:
        import streamlit as st

        return st.secrets.get(name, default)
    except Exception:
        return default


SECRET = _get("AGENTPASS_SECRET", "dev-only-secret-change-me-dev-only-secret-change-me")
ALGORITHM = "HS256"
PASS_TTL_SECONDS = 60
DB_PATH = BASE_DIR / "agentpass.db"

GEMINI_API_KEY = _get("GEMINI_API_KEY")
GEMINI_MODEL = _get("GEMINI_MODEL", "gemini-3.5-flash-lite")