"""Application configuration, environment loading, and Langfuse tracing helpers."""
from __future__ import annotations

import functools
import os
import secrets
import sys

from dotenv import load_dotenv
from langfuse import get_client, observe
from langfuse.langchain import CallbackHandler

load_dotenv()

DATABASE_PATH = os.environ.get("DATABASE_PATH", "./app.db")
CHECKPOINT_DB_PATH = os.environ.get("CHECKPOINT_DB_PATH", "./checkpoints.sqlite")
OUTPUT_DIR = os.environ.get("OUTPUT_DIR", "./outputs")
UPLOAD_DIR = os.environ.get("UPLOAD_DIR", "./uploads")

ALLOWED_ORIGINS = [
    o.strip()
    for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if o.strip() and o.strip() != "*"
]

JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY")
if not JWT_SECRET_KEY:
    print("[warn] JWT_SECRET_KEY is not set; generating an ephemeral secret (sessions will reset on restart).")
    JWT_SECRET_KEY = secrets.token_hex(32)
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.environ.get("JWT_EXPIRE_MINUTES", "1440"))

MAX_RESEARCH_ROUNDS = 4
MAX_REVISIONS = 3
MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB

DEPTH_PRESETS = {
    "low": {
        "max_rounds": 1,
        "max_results": 3,
        "search_depth": "basic",
        "max_tokens": 4096,
        "writer_hint": "Keep the response concise, scannable, and focused on key bullet points (under ~500 words).",
    },
    "medium": {
        "max_rounds": 2,
        "max_results": 5,
        "search_depth": "advanced",
        "max_tokens": 4096,
        "writer_hint": "Provide a balanced, well-structured guide with clear sections and key takeaways.",
    },
    "high": {
        "max_rounds": 3,
        "max_results": 6,
        "search_depth": "advanced",
        "max_tokens": 6000,
        "writer_hint": "Provide a thorough, multi-angle guide with detailed explanations and comparison tables.",
    },
    "ultra_high": {
        "max_rounds": 4,
        "max_results": 8,
        "search_depth": "advanced",
        "max_tokens": 8192,
        "writer_hint": "Provide an exhaustive, deep-dive reference guide covering nuances, edge cases, tables, and full citations.",
    },
}

CLAMD_HOST = os.environ.get("CLAMD_HOST", "localhost")
CLAMD_PORT = int(os.environ.get("CLAMD_PORT", "3310"))
ANTIVIRUS_ENABLED = os.environ.get("ANTIVIRUS_ENABLED", "true").lower() == "true"
ANTIVIRUS_FAIL_CLOSED = os.environ.get("ANTIVIRUS_FAIL_CLOSED", "false").lower() == "true"


def get_db_path() -> str:
    m = sys.modules.get("main")
    return getattr(m, "DATABASE_PATH", DATABASE_PATH) if m else DATABASE_PATH


def get_checkpoint_db_path() -> str:
    m = sys.modules.get("main")
    return getattr(m, "CHECKPOINT_DB_PATH", CHECKPOINT_DB_PATH) if m else CHECKPOINT_DB_PATH


def get_upload_dir() -> str:
    m = sys.modules.get("main")
    return getattr(m, "UPLOAD_DIR", UPLOAD_DIR) if m else UPLOAD_DIR


def get_output_dir() -> str:
    m = sys.modules.get("main")
    return getattr(m, "OUTPUT_DIR", OUTPUT_DIR) if m else OUTPUT_DIR


# Langfuse tracing
_langfuse = None


def init_langfuse():
    global _langfuse
    _langfuse = get_client()
    _langfuse.auth_check()
    return _langfuse


def get_langfuse_client():
    return _langfuse


def traced_tool(name: str):
    """Wraps a tool function so each call is its own Langfuse span."""
    def decorator(fn):
        observed = observe(name=name, as_type="tool")(fn)

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            return observed(*args, **kwargs)

        return wrapper

    return decorator


def get_langfuse_callbacks() -> list:
    try:
        return [CallbackHandler()]
    except Exception:
        return []
