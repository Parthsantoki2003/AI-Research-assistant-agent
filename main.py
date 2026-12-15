"""
Briefline API entrypoint.

    pip install -r requirements.txt
    python db_seed.py          # one-time: creates sample SQLite data
    uvicorn main:app --reload
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from app.auth import auth_router
from app.config import (
    ALLOWED_ORIGINS,
    CHECKPOINT_DB_PATH,
    DATABASE_PATH,
    OUTPUT_DIR,
    UPLOAD_DIR,
    get_checkpoint_db_path,
    get_db_path,
    get_langfuse_client,
    init_langfuse,
)
from app.db import configure_and_prune_checkpoints, init_app_db
from app.graph import build_graph
from app.routes_chat import app_state, chat_router
from app.routes_docs import docs_router
from app.tools import database_query_tool, file_writer_tool, pdf_reader_tool, web_search_tool


@asynccontextmanager
async def lifespan(app: FastAPI):
    missing = []
    if not os.environ.get("GROQ_API_KEY"):
        missing.append("GROQ_API_KEY")
    if not os.environ.get("TAVILY_API_KEY"):
        missing.append("TAVILY_API_KEY")
    jwt_secret = os.environ.get("JWT_SECRET_KEY", "")
    if not jwt_secret or jwt_secret == "your_jwt_secret_key_here":
        missing.append("JWT_SECRET_KEY (set a real secret; current value is a placeholder or missing)")
    if missing:
        raise RuntimeError(
            "Missing or insecure required configuration: "
            + ", ".join(missing)
            + ". Set these in .env or environment before starting."
        )

    init_app_db()
    configure_and_prune_checkpoints()

    try:
        init_langfuse()
    except Exception as exc:
        print(f"[warn] Langfuse init failed: {exc}")

    try:
        async with AsyncSqliteSaver.from_conn_string(get_checkpoint_db_path()) as checkpointer:
            app_state["graph"] = build_graph(checkpointer)
            yield
    except Exception as exc:
        print(f"[warn] AsyncSqliteSaver init failed ({exc}), falling back to MemorySaver.")
        app_state["graph"] = build_graph()
        yield


app = FastAPI(title="Briefline API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(docs_router)


@app.get("/healthz")
async def healthz():
    checks = {"database": "unknown", "langfuse": "unknown"}
    overall = "ok"

    try:
        conn = sqlite3.connect(get_db_path())
        try:
            conn.execute("SELECT 1").fetchone()
            checks["database"] = "ok"
        finally:
            conn.close()
    except Exception:
        checks["database"] = "error"
        overall = "degraded"

    checks["langfuse"] = "ok" if get_langfuse_client() is not None else "not_initialized"
    status_code = 200 if overall == "ok" else 503
    return JSONResponse(status_code=status_code, content={"status": overall, "checks": checks})


__all__ = [
    "app",
    "DATABASE_PATH",
    "CHECKPOINT_DB_PATH",
    "UPLOAD_DIR",
    "OUTPUT_DIR",
    "init_app_db",
    "build_graph",
    "web_search_tool",
    "pdf_reader_tool",
    "database_query_tool",
    "file_writer_tool",
]
