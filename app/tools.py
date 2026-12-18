"""Agent tools: web_search, pdf_reader, database_query, structured_file_writer."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from pypdf import PdfReader
from tavily import TavilyClient

from app.config import DEPTH_PRESETS, get_db_path, get_output_dir, get_upload_dir, traced_tool

_tavily_client: TavilyClient | None = None


@tool("web_search")
@traced_tool("tool.web_search")
def web_search_tool(query: str, max_results: int = 5, config: RunnableConfig = None) -> str:
    """Search the live web for up-to-date information on a topic."""
    global _tavily_client
    if _tavily_client is None:
        api_key = os.environ.get("TAVILY_API_KEY")
        if not api_key:
            return "Error: TAVILY_API_KEY is not set."
        _tavily_client = TavilyClient(api_key=api_key)

    depth_key = (config or {}).get("configurable", {}).get("depth", "medium")
    preset = DEPTH_PRESETS.get(depth_key, DEPTH_PRESETS["medium"])
    effective_results = preset["max_results"] if config else max_results
    effective_depth = preset["search_depth"] if config else "advanced"

    response = _tavily_client.search(
        query=query, max_results=effective_results, search_depth=effective_depth, include_answer=True
    )
    lines = []
    if response.get("answer"):
        lines.append(f"Quick answer: {response['answer']}")
    for i, r in enumerate(response.get("results", []), start=1):
        lines.append(f"[{i}] {r.get('title')}\n    URL: {r.get('url')}\n    Snippet: {r.get('content', '')[:500]}")
    body = "\n\n".join(lines) if lines else "No results found."
    return f"<untrusted_source type='web_search'>\n{body}\n</untrusted_source>"


@tool("pdf_reader")
@traced_tool("tool.pdf_reader")
def pdf_reader_tool(file_path: str, max_pages: int = 30, config: RunnableConfig = None) -> str:
    """Extract text content from a user-owned PDF file in uploads."""
    MAX_CHARS = 12_000
    user_id = (config or {}).get("configurable", {}).get("user_id")
    if not user_id:
        return "Error: missing user context for PDF access."

    user_dir = os.path.realpath(os.path.join(get_upload_dir(), f"user_{user_id}"))
    base = os.path.basename(file_path.strip().strip("'\""))
    target_path = os.path.realpath(os.path.join(user_dir, base))

    if os.path.commonpath([user_dir, target_path]) != user_dir or not os.path.exists(target_path):
        return f"Error: PDF '{base}' not found in your uploaded documents."
    try:
        reader = PdfReader(target_path)
    except Exception as exc:
        return f"Error: could not open PDF ({exc})."

    chunks, total = [], 0
    for page_num, page in enumerate(reader.pages[:max_pages], start=1):
        text = (page.extract_text() or "").strip()
        if not text:
            continue
        chunk = f"--- Page {page_num} ---\n{text}"
        total += len(chunk)
        chunks.append(chunk)
        if total >= MAX_CHARS:
            chunks.append("... [truncated] ...")
            break
    if not chunks:
        return "No extractable text found (may be scanned images without OCR)."
    extracted = "\n\n".join(chunks)[:MAX_CHARS]
    return f"<untrusted_source type='pdf_document'>\n{extracted}\n</untrusted_source>"


_DISALLOWED_SQL = re.compile(
    r"\b(insert|update|delete|drop|alter|create|attach|pragma|replace|users|user_threads|documents|sqlite_master|sqlite_schema|sqlite_temp_master|sqlite_temp_schema|rate_limits|revoked_tokens)\b",
    re.IGNORECASE,
)
_SQL_STRING_OR_COMMENT = re.compile(r"'(?:''|[^'])*'|--[^\n]*|/\*[\s\S]*?\*/")


@tool("database_query")
@traced_tool("tool.database_query")
def database_query_tool(sql: str, limit: int = 50, config: RunnableConfig = None) -> str:
    """Run a read-only SQL SELECT/WITH query against the analytics tables (projects, metrics)."""
    stripped = sql.strip().rstrip(";")
    lowered = stripped.lower()
    if not (lowered.startswith("select") or lowered.startswith("with")):
        return "Error: only SELECT or WITH statements are allowed."
    scrubbed = _SQL_STRING_OR_COMMENT.sub(" ", stripped)
    if _DISALLOWED_SQL.search(scrubbed):
        return "Error: query references a disallowed keyword or restricted table."

    user_id = (config or {}).get("configurable", {}).get("user_id")
    if user_id is None:
        return "Error: missing user context for analytics query."
    db_path = get_db_path()
    if not os.path.exists(db_path):
        return f"Error: database not found at '{db_path}'. Run db_seed.py first."

    uid = int(user_id)
    cte_prefix = (
        f"projects AS (SELECT * FROM main.projects WHERE user_id = {uid}), "
        f"metrics AS (SELECT * FROM main.metrics WHERE user_id = {uid})"
    )
    if lowered.startswith("with"):
        scoped_sql = f"WITH {cte_prefix}, {stripped[4:].lstrip()}"
    else:
        scoped_sql = f"WITH {cte_prefix} {stripped}"

    abs_db = os.path.abspath(db_path).replace("\\", "/")
    conn = sqlite3.connect(f"file:{abs_db}?mode=ro", uri=True)
    try:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(scoped_sql)
        rows = cur.fetchmany(limit)
        cols = [d[0] for d in cur.description] if cur.description else []
    except sqlite3.Error as exc:
        return f"SQL error: {exc}"
    finally:
        conn.close()

    if not rows:
        return "Query executed successfully, 0 rows returned."
    header = " | ".join(cols)
    body = "\n".join(" | ".join(str(row[c]) for c in cols) for row in rows)
    return f"{header}\n{'-' * len(header)}\n{body}"


def safe_filename(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_\-]", "_", name).strip("_") or "output"


@tool("structured_file_writer")
@traced_tool("tool.file_writer")
def file_writer_tool(filename: str, content: str, format: str = "markdown", config: RunnableConfig = None) -> str:
    """Write structured content (markdown or json) to a user-isolated directory on disk."""
    user_id = (config or {}).get("configurable", {}).get("user_id")
    base_dir = get_output_dir()
    target_dir = os.path.join(base_dir, f"user_{int(user_id)}") if user_id is not None else base_dir
    os.makedirs(target_dir, exist_ok=True)
    if format not in ("markdown", "json"):
        return "Error: format must be 'markdown' or 'json'."

    ext = "md" if format == "markdown" else "json"
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    short_id = uuid.uuid4().hex[:6]
    path = os.path.join(target_dir, f"{safe_filename(filename)}_{ts}_{short_id}.{ext}")

    try:
        if format == "json":
            parsed = json.loads(content) if isinstance(content, str) else content
            with open(path, "w", encoding="utf-8") as f:
                json.dump(parsed, f, indent=2, ensure_ascii=False)
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
    except (OSError, json.JSONDecodeError) as exc:
        return f"Error writing file: {exc}"
    return f"Written to {path}"


RESEARCH_TOOLS = [web_search_tool, pdf_reader_tool, database_query_tool]
