"""
Supervisor + Researcher + Writer multi-agent system — single-file backend.

    pip install -r requirements.txt
    python db_seed.py          # one-time: creates sample SQLite data
    uvicorn main:app --reload

Flow:
    START -> supervisor -> (researcher | writer)   [supervisor decides]
    researcher -> supervisor                        (loops until enough research)
    writer -> human_approval                         (HITL interrupt() checkpoint)
    human_approval -> deliver (approved) | writer (rejected, revise)
    deliver -> END

Tracing: a fresh Langfuse CallbackHandler is attached to every graph run's
`callbacks` config, so every node's LLM call is traced automatically. Every
individual tool (web_search, pdf_reader, database_query, file_writer) is
additionally wrapped in `@observe(as_type="tool")`, so each tool call shows
up as its own nested span with inputs/outputs/latency.

Streaming: /api/chat/start and /api/chat/resume both return an SSE stream
(via astream_events) of node_start / node_end / tool_start / tool_end /
token events, ending in either an `interrupt` event (HITL pause, needs a
call to /api/chat/resume) or a `final` event (approved output delivered).
"""
from __future__ import annotations

import functools
import json
import operator
import os
import re
import sqlite3
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Annotated, AsyncIterator, Literal, TypedDict

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langfuse import get_client, observe
from langfuse.langchain import CallbackHandler
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field
from pypdf import PdfReader
from sse_starlette.sse import EventSourceResponse
from langgraph.checkpoint.memory import MemorySaver
from tavily import TavilyClient
from langfuse.langchain import CallbackHandler

load_dotenv()
langfuse_handler = CallbackHandler()



DATABASE_PATH = os.environ.get("DATABASE_PATH", "./app.db")
CHECKPOINT_DB_PATH = os.environ.get("CHECKPOINT_DB_PATH", "./checkpoints.sqlite")
OUTPUT_DIR = os.environ.get("OUTPUT_DIR", "./outputs")
MAX_RESEARCH_ROUNDS = 4
MAX_REVISIONS = 3
MAX_TOOL_ROUNDS = 5


# ==========================================================================
# 1. TRACING (Langfuse)
# ==========================================================================

_langfuse = None


def init_langfuse():
    global _langfuse
    _langfuse = get_client()
    _langfuse.auth_check()
    return _langfuse



def traced_tool(name: str):
    """Wraps a tool function so each call is its own Langfuse span, nested
    under whichever node/trace is currently active."""

    def decorator(fn):
        observed = observe(name=name, as_type="tool")(fn)

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            return observed(*args, **kwargs)

        return wrapper

    return decorator


# ==========================================================================
# 2. TOOLS: web search (Tavily), PDF reader, database query, file writer
# ==========================================================================

_tavily_client: TavilyClient | None = None


@tool("web_search")
@traced_tool("tool.web_search")
def web_search_tool(query: str, max_results: int = 5) -> str:
    """Search the live web for up-to-date information on a topic."""
    global _tavily_client
    if _tavily_client is None:
        api_key = os.environ.get("TAVILY_API_KEY")
        if not api_key:
            return "Error: TAVILY_API_KEY is not set."
        _tavily_client = TavilyClient(api_key=api_key)

    response = _tavily_client.search(
        query=query, max_results=max_results, search_depth="advanced", include_answer=True
    )
    lines = []
    if response.get("answer"):
        lines.append(f"Quick answer: {response['answer']}")
    for i, r in enumerate(response.get("results", []), start=1):
        lines.append(f"[{i}] {r.get('title')}\n    URL: {r.get('url')}\n    Snippet: {r.get('content', '')[:500]}")
    return "\n\n".join(lines) if lines else "No results found."


@tool("pdf_reader")
@traced_tool("tool.pdf_reader")
def pdf_reader_tool(file_path: str, max_pages: int = 30) -> str:
    """Extract text content from a PDF file on disk."""
    MAX_CHARS = 12_000
    if not os.path.exists(file_path):
        return f"Error: file not found at '{file_path}'."
    try:
        reader = PdfReader(file_path)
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
    return "\n\n".join(chunks)[:MAX_CHARS]


_DISALLOWED_SQL = re.compile(r"\b(insert|update|delete|drop|alter|create|attach|pragma|replace)\b", re.IGNORECASE)


@tool("database_query")
@traced_tool("tool.database_query")
def database_query_tool(sql: str) -> str:
    """Run a read-only SQL SELECT query against the application database."""
    stripped = sql.strip().rstrip(";")
    if not stripped.lower().startswith("select"):
        return "Error: only SELECT statements are allowed."
    if _DISALLOWED_SQL.search(stripped):
        return "Error: query contains a disallowed keyword."
    if not os.path.exists(DATABASE_PATH):
        return f"Error: database not found at '{DATABASE_PATH}'. Run db_seed.py first."

    conn = sqlite3.connect(DATABASE_PATH)
    try:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(f"{stripped} LIMIT 50")
        rows = cur.fetchall()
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


def _safe_filename(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_\-]", "_", name).strip("_") or "output"


@tool("structured_file_writer")
@traced_tool("tool.file_writer")
def file_writer_tool(filename: str, content: str, format: str = "markdown") -> str:
    """Write structured content (markdown or json) to a file on disk."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    if format not in ("markdown", "json"):
        return "Error: format must be 'markdown' or 'json'."

    ext = "md" if format == "markdown" else "json"
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = os.path.join(OUTPUT_DIR, f"{_safe_filename(filename)}_{ts}.{ext}")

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


# ==========================================================================
# 3. STATE + LLM helper
# ==========================================================================

class AgentState(TypedDict):
    task: str
    messages: Annotated[list[dict], operator.add]
    plan: str
    research_notes: Annotated[list[str], operator.add]
    tool_calls: Annotated[list[dict], operator.add]
    draft: str
    final_output: str
    next_agent: Literal["researcher", "writer", "supervisor", "end"]
    approval_status: Literal["pending", "approved", "rejected", ""]
    approval_feedback: str
    revision_count: int


def _llm(temperature: float = 0.2):
    return ChatGroq(model=os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile"), temperature=temperature)


# ==========================================================================
# 4. NODES: supervisor, researcher, writer, human_approval, deliver
# ==========================================================================

class SupervisorDecision(BaseModel):
    next_agent: str = Field(description="one of: researcher, writer, end")
    instructions: str = Field(description="short instructions for the next agent")


SUPERVISOR_SYSTEM = """You are the Supervisor of a research-and-writing team.
Given the user's task and what has happened so far, decide who acts next:
- "researcher": more information is needed before a good answer can be written.
- "writer": enough research exists (or none is needed) to draft the final answer.
- "end": a final, approved answer already exists.
Keep instructions short and concrete. Do not do the work yourself."""

WRITER_SYSTEM = """
You are the Writer.

Your job is to produce a polished, accurate, and well-structured final response.

Rules:
- Use the research notes provided.
- If research notes are insufficient, use general knowledge carefully.
- Follow any revision feedback from the reviewer.
- Write clearly and professionally.
- Do not invent facts.
- Return only the final answer without explaining your reasoning.
"""

async def supervisor_node(state: AgentState) -> dict:
    llm = _llm().with_structured_output(SupervisorDecision)
    context = (
        f"Task: {state['task']}\n"
        f"Research notes so far ({len(state.get('research_notes', []))}):\n"
        + "\n---\n".join(state.get("research_notes", [])[-3:])
        + f"\nDraft exists: {bool(state.get('draft'))}\n"
        f"Approval status: {state.get('approval_status') or 'none'}\n"
    )
    decision = await llm.ainvoke([SystemMessage(content=SUPERVISOR_SYSTEM), HumanMessage(content=context)])
    
    next_agent = decision.next_agent if decision.next_agent in ("researcher", "writer", "end") else "writer"
    if next_agent == "researcher" and len(state.get("research_notes", [])) >= MAX_RESEARCH_ROUNDS:
        next_agent = "writer"
        
    return {
        "plan": decision.instructions,
        "next_agent": next_agent,
        "messages": [{"role": "supervisor", "content": f"-> {next_agent}: {decision.instructions}"}],
    }


def supervisor_route(state: AgentState) -> str:
    return state["next_agent"]


RESEARCHER_SYSTEM = """
You are a research agent.

If the task requires current information,
ALWAYS call web_search.

If the task mentions a PDF,
call pdf_reader.

If the task mentions SQL or database,
call database_query.

Never answer directly before calling the appropriate tool.
"""


async def researcher_node(state: AgentState) -> dict:
    # Use the tools directly bound to the LLM
    llm_with_tools = _llm().bind_tools(
    RESEARCH_TOOLS,
    tool_choice="auto"
)
    
    conversation = [
        SystemMessage(content=RESEARCHER_SYSTEM),
        HumanMessage(content=f"Task: {state['task']}\nInstructions: {state.get('plan', '')}"),
    ]

    # Invoke once to let the LLM decide which tool to use
    ai_msg = await llm_with_tools.ainvoke(conversation)
    
    # If the LLM successfully generated a tool call, we execute it
    if ai_msg.tool_calls:
        # Just execute the first tool call found
        for tool_call in ai_msg.tool_calls:
         tool_fn = {t.name: t for t in RESEARCH_TOOLS}[tool_call["name"]]
         result = await tool_fn.ainvoke(tool_call["args"])
        
        return {
            "research_notes": [f"Result from {tool_call['name']}: {result}"],
            "messages": [ai_msg, ToolMessage(content=str(result), tool_call_id=tool_call["id"])]
        }
    
    return {"messages": [ai_msg]}

async def writer_node(state: AgentState) -> dict:
    llm = _llm(temperature=0.4)
    notes = "\n\n".join(state.get("research_notes", [])) or "(no research notes; use general knowledge)"
    feedback = state.get("approval_feedback", "")
    feedback_block = f"\n\nRevision feedback from the human reviewer:\n{feedback}" if feedback else ""
    prompt = (
        f"Task: {state['task']}\n\nResearch notes:\n{notes}"
        f"{feedback_block}\n\nPrevious draft:\n{state.get('draft', '(none)')}"
    )
    
    ai_msg = await llm.ainvoke([SystemMessage(content=WRITER_SYSTEM), HumanMessage(content=prompt)])
    
    return {
        "draft": ai_msg.content,
        "approval_status": "pending",
        "messages": [{"role": "writer", "content": "Draft ready for review."}],
    }


def human_approval_node(state: AgentState) -> dict:
    """Pauses the graph; resumed via Command(resume={"decision": ..., "feedback": ...})."""
    decision = interrupt(
        {
            "type": "approval_request",
            "task": state["task"],
            "draft": state["draft"],
            "revision_count": state.get("revision_count", 0),
        }
    )
    approved = decision.get("decision") == "approve"
    return {
        "approval_status": "approved" if approved else "rejected",
        "approval_feedback": decision.get("feedback", ""),
        "revision_count": state.get("revision_count", 0) + (0 if approved else 1),
        "messages": [
            {
                "role": "human",
                "content": f"Reviewer {'approved' if approved else 'requested changes'}: " + decision.get("feedback", ""),
            }
        ],
    }


def approval_route(state: AgentState) -> str:
    if state["approval_status"] == "approved":
        return "deliver"
    if state.get("revision_count", 0) >= MAX_REVISIONS:
        return "deliver"  # avoid infinite revise loops; deliver best-effort draft
    return "writer"


def deliver_node(state: AgentState) -> dict:
    payload = json.dumps(
        {
            "task": state["task"],
            "output": state["draft"],
            "approval_status": state["approval_status"],
            "revisions": state.get("revision_count", 0),
        }
    )
    result = file_writer_tool.invoke({"filename": "final_deliverable", "content": payload, "format": "json"})
    return {"final_output": state["draft"], "messages": [{"role": "system", "content": result}]}


# ==========================================================================
# 5. GRAPH ASSEMBLY
# ==========================================================================

def build_graph():
    os.makedirs(OUTPUT_DIR, exist_ok=True) # Ensure output dir exists

    graph = StateGraph(AgentState)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("researcher", researcher_node)
    graph.add_node("writer", writer_node)
    graph.add_node("human_approval", human_approval_node)
    graph.add_node("deliver", deliver_node)

    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges("supervisor", supervisor_route, {"researcher": "researcher", "writer": "writer", "end": END})
    graph.add_edge("researcher", "supervisor")
    graph.add_edge("writer", "human_approval")
    graph.add_conditional_edges("human_approval", approval_route, {"deliver": "deliver", "writer": "writer"})
    graph.add_edge("deliver", END)

    # Use MemorySaver to completely eliminate Windows file-locking deadlocks
    memory = MemorySaver()
    return graph.compile(checkpointer=memory)

@asynccontextmanager
async def lifespan(app: FastAPI):
    _app_state["graph"] = build_graph()
    try:
        init_langfuse()
    except Exception as exc:
        print(f"[warn] Langfuse init failed: {exc}")
    yield


# ==========================================================================
# 6. FASTAPI APP + SSE STREAMING
# ==========================================================================

class RunRequest(BaseModel):
    task: str
    thread_id: str | None = None


class ResumeRequest(BaseModel):
    thread_id: str
    decision: Literal["approve", "reject"]
    feedback: str = ""


_app_state: dict = {}
NODE_NAMES = {"supervisor", "researcher", "writer", "human_approval", "deliver"}



app = FastAPI(title="Supervisor-Researcher-Writer Agent", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _sse(event_type: str, **data) -> dict:
    return {"event": event_type, "data": json.dumps({"type": event_type, **data})}


async def _stream_graph(graph_input, config: dict) -> AsyncIterator[dict]:
    graph = _app_state["graph"]
    try:
        async for event in graph.astream_events(graph_input, config=config, version="v2"):
            kind, name = event["event"], event.get("name", "")
            if kind == "on_chain_start" and name in NODE_NAMES:
                yield _sse("node_start", node=name)
            elif kind == "on_chain_end" and name in NODE_NAMES:
                yield _sse("node_end", node=name)
            elif kind == "on_tool_start":
                yield _sse("tool_start", tool=name, args=event.get("data", {}).get("input", {}))
            elif kind == "on_tool_end":
                output = event.get("data", {}).get("output")
                yield _sse("tool_end", tool=name, result=str(output)[:2000])
            elif kind == "on_chat_model_stream":
                chunk = event.get("data", {}).get("chunk")
                text = getattr(chunk, "content", "") if chunk else ""
                if text:
                    yield _sse("token", node=event.get("metadata", {}).get("langgraph_node", ""), text=text)
    except Exception as exc:
        yield _sse("error", message=str(exc))
        return

    snapshot = await graph.aget_state(config)
    if snapshot.next:
        interrupt_payload = {}
        for task in snapshot.tasks:
            if task.interrupts:
                interrupt_payload = task.interrupts[0].value
                break
        yield _sse("interrupt", node="human_approval", data=interrupt_payload)
    else:
        yield _sse("final", node="deliver", output=snapshot.values.get("final_output", ""))


@app.post("/api/chat/start")
async def start_chat(req: RunRequest):
    thread_id = req.thread_id or str(uuid.uuid4())
    config = {
        "configurable": {"thread_id": thread_id},
        "callbacks": [langfuse_handler], 
        "metadata": {
            "langfuse_session_id": thread_id 
        }
    }
    initial_state = {
        "task": req.task,
        "messages": [{"role": "user", "content": req.task}],
        "plan": "",
        "research_notes": [],
        "tool_calls": [],
        "draft": "",
        "final_output": "",
        "next_agent": "supervisor",
        "approval_status": "",
        "approval_feedback": "",
        "revision_count": 0,
    }

    async def gen():
        yield _sse("node_start", node="__thread__", data={"thread_id": thread_id})
        async for evt in _stream_graph(initial_state, config):
            yield evt

    return EventSourceResponse(gen())


@app.post("/api/chat/resume")
async def resume_chat(req: ResumeRequest):
    config = {
        "configurable": {"thread_id": req.thread_id}, 
        "callbacks": [langfuse_handler], 
        "metadata": {
            "langfuse_session_id": req.thread_id 
        }
    }
    resume_value = {"decision": req.decision, "feedback": req.feedback}

    async def gen():
        async for evt in _stream_graph(Command(resume=resume_value), config):
            yield evt

    return EventSourceResponse(gen())


@app.get("/api/chat/{thread_id}/state")
async def get_state(thread_id: str):
    graph = _app_state["graph"]
    snapshot = await graph.aget_state({"configurable": {"thread_id": thread_id}})
    return {
        "values": {k: v for k, v in snapshot.values.items() if k != "messages"},
        "next": snapshot.next,
        "is_paused": bool(snapshot.next),
    }


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}
