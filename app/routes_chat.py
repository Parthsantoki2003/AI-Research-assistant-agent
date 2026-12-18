"""Chat & SSE streaming routes (/api/chat/*)."""
from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends
from langgraph.types import Command
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from app.auth import get_current_user, verify_thread_owner
from app.config import get_checkpoint_db_path, get_db_path, get_langfuse_callbacks
from app.db import check_rate_limit

chat_router = APIRouter(prefix="/api/chat", tags=["chat"])

app_state: dict = {}
NODE_NAMES = {"supervisor", "researcher", "writer", "human_approval", "deliver"}


class RunRequest(BaseModel):
    task: str = Field(min_length=1, max_length=16000)
    thread_id: str | None = None
    depth: Literal["low", "medium", "high", "ultra_high"] = "medium"


class ResumeRequest(BaseModel):
    thread_id: str
    decision: Literal["approve", "reject"]
    feedback: str = Field(default="", max_length=2000)


def _sse(event_type: str, **data):
    return {
        "event": event_type,
        "data": json.dumps({"type": event_type, **data}),
    }


async def _stream_graph(graph_input, config: dict):
    graph = app_state["graph"]

    try:
        async for event in graph.astream_events(graph_input, config=config, version="v2"):
            kind = event["event"]
            name = event.get("name", "")

            if kind == "on_chain_start" and name in NODE_NAMES:
                yield _sse("node_start", node=name)

            elif kind == "on_chain_end" and name in NODE_NAMES:
                yield _sse("node_end", node=name)

            elif kind == "on_tool_start":
                yield _sse(
                    "tool_start",
                    run_id=event.get("run_id", ""),
                    tool=name,
                    args=event.get("data", {}).get("input", {}),
                )

            elif kind == "on_tool_end":
                output_str = str(event.get("data", {}).get("output", ""))
                is_err = output_str.startswith(("Error:", "SQL error:", "Tool execution error"))
                yield _sse(
                    "tool_end",
                    run_id=event.get("run_id", ""),
                    tool=name,
                    ok=not is_err,
                    error=output_str if is_err else None,
                    result=output_str,
                )

            elif kind == "on_tool_error":
                err_obj = event.get("data", {}).get("error")
                err_msg = str(err_obj) if err_obj else "Tool execution failed"
                yield _sse(
                    "tool_error",
                    run_id=event.get("run_id", ""),
                    tool=name,
                    error=err_msg,
                )

            elif kind == "on_chat_model_stream":
                chunk = event.get("data", {}).get("chunk")
                text = getattr(chunk, "content", "") if chunk else ""
                if text:
                    yield _sse(
                        "token",
                        node=event.get("metadata", {}).get("langgraph_node", ""),
                        text=text,
                    )

    except Exception as e:
        yield _sse("error", message=str(e))
        return

    snapshot = await graph.aget_state(config)
    if snapshot.next:
        values = snapshot.values
        yield _sse(
            "interrupt",
            node="human_approval",
            task=values.get("task"),
            draft=values.get("draft"),
            revision_count=values.get("revision_count", 0),
        )
        return

    yield _sse(
        "final",
        node="deliver",
        output=snapshot.values.get("final_output", ""),
    )


@chat_router.post("/start")
async def start_chat(req: RunRequest, user: dict = Depends(get_current_user)):
    await asyncio.to_thread(check_rate_limit, f"chat:{user['id']}", 20, 60)
    is_followup = bool(req.thread_id)
    if is_followup:
        await asyncio.to_thread(verify_thread_owner, req.thread_id, user["id"])
        thread_id = req.thread_id
    else:
        thread_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()

        def _create_thread():
            conn = sqlite3.connect(get_db_path())
            try:
                conn.execute(
                    "INSERT OR IGNORE INTO user_threads (thread_id, user_id, title, created_at) VALUES (?, ?, ?, ?)",
                    (thread_id, user["id"], req.task[:200], now),
                )
                conn.commit()
            finally:
                conn.close()

        await asyncio.to_thread(_create_thread)

    config = {
        "configurable": {"thread_id": thread_id, "user_id": user["id"], "depth": req.depth},
        "callbacks": get_langfuse_callbacks(),
        "metadata": {
            "langfuse_session_id": thread_id,
            "langfuse_user_id": str(user["id"]),
        },
    }

    if is_followup:
        graph_input = {
            "task": req.task,
            "messages": [{"role": "user", "content": req.task}],
            "plan": "",
            "research_rounds": 0,
            "depth": req.depth,
            "draft": "",
            "final_output": "",
            "next_agent": "supervisor",
            "approval_status": "",
            "approval_feedback": "",
            "revision_count": 0,
        }
    else:
        graph_input = {
            "task": req.task,
            "messages": [{"role": "user", "content": req.task}],
            "plan": "",
            "research_notes": [],
            "research_rounds": 0,
            "depth": req.depth,
            "draft": "",
            "final_output": "",
            "next_agent": "supervisor",
            "approval_status": "",
            "approval_feedback": "",
            "revision_count": 0,
        }

    async def gen():
        yield _sse("node_start", node="__thread__", data={"thread_id": thread_id})
        async for evt in _stream_graph(graph_input, config):
            yield evt

    return EventSourceResponse(gen())


@chat_router.post("/resume")
async def resume_chat(req: ResumeRequest, user: dict = Depends(get_current_user)):
    await asyncio.to_thread(verify_thread_owner, req.thread_id, user["id"])
    config = {
        "configurable": {"thread_id": req.thread_id, "user_id": user["id"]},
        "callbacks": get_langfuse_callbacks(),
        "metadata": {
            "langfuse_session_id": req.thread_id,
            "langfuse_user_id": str(user["id"]),
        },
    }
    resume_value = {"decision": req.decision, "feedback": req.feedback}

    async def gen():
        async for evt in _stream_graph(Command(resume=resume_value), config):
            yield evt

    return EventSourceResponse(gen())


@chat_router.get("/threads")
async def list_threads(user: dict = Depends(get_current_user)):
    """List recent research threads owned by the authenticated user."""
    def _fetch_threads():
        conn = sqlite3.connect(get_db_path())
        try:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT thread_id, title, created_at FROM user_threads WHERE user_id = ? ORDER BY created_at DESC LIMIT 30",
                (user["id"],),
            ).fetchall()
            return [
                {"thread_id": r["thread_id"], "title": r["title"], "created_at": r["created_at"]}
                for r in rows
            ]
        finally:
            conn.close()

    return await asyncio.to_thread(_fetch_threads)


@chat_router.get("/{thread_id}/state")
async def get_state(thread_id: str, user: dict = Depends(get_current_user)):
    await asyncio.to_thread(verify_thread_owner, thread_id, user["id"])
    graph = app_state["graph"]
    snapshot = await graph.aget_state({"configurable": {"thread_id": thread_id}})
    return {
        "values": {k: v for k, v in snapshot.values.items() if k != "messages"},
        "next": snapshot.next,
        "is_paused": bool(snapshot.next),
    }


@chat_router.delete("/{thread_id}")
async def delete_thread(
    thread_id: str,
    delete_documents: bool = False,
    user: dict = Depends(get_current_user),
):
    """Delete a user-owned research thread from app.db and checkpoints.sqlite."""
    await asyncio.to_thread(verify_thread_owner, thread_id, user["id"])

    def _delete_db():
        conn = sqlite3.connect(get_db_path())
        try:
            conn.execute(
                "DELETE FROM user_threads WHERE thread_id = ? AND user_id = ?",
                (thread_id, user["id"]),
            )
            if delete_documents:
                remaining = conn.execute(
                    "SELECT COUNT(*) FROM user_threads WHERE user_id = ?",
                    (user["id"],),
                ).fetchone()[0]
                if remaining == 0:
                    rows = conn.execute(
                        "SELECT file_path FROM documents WHERE user_id = ?",
                        (user["id"],),
                    ).fetchall()
                    for (fpath,) in rows:
                        if fpath and os.path.exists(fpath):
                            try:
                                os.remove(fpath)
                            except OSError:
                                pass
                    conn.execute("DELETE FROM documents WHERE user_id = ?", (user["id"],))
            conn.commit()
        finally:
            conn.close()

        cp_path = get_checkpoint_db_path()
        if os.path.exists(cp_path):
            cp_conn = sqlite3.connect(cp_path)
            try:
                for tbl in ("checkpoints", "writes"):
                    try:
                        cp_conn.execute(f"DELETE FROM {tbl} WHERE thread_id = ?", (thread_id,))
                    except sqlite3.Error:
                        pass
                cp_conn.commit()
            finally:
                cp_conn.close()

    await asyncio.to_thread(_delete_db)
    return {"status": "success", "thread_id": thread_id}
