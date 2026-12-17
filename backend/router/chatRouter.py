"""对话与智能体接口路由（含课程要求的 GET /chat 及流式 SSE 接口）。"""

from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.agents.automind_agent import run_agent_sync, stream_agent_events
from backend.agents.dialogue import active_turns
from backend.agents.profile_extractor import extract_requirement_profile
from backend.service.conversationService import (
    append_message,
    delete_conversation,
    ensure_conversation,
    get_conversation_history,
    list_conversations,
)

router = APIRouter(tags=["AI 智能体对话"])


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, description="用户自然语言购车问题")
    session_id: Optional[str] = Field(default=None, description="多轮会话 ID，不传则新建会话")
    deep_thinking: Optional[bool] = Field(
        default=None, description="是否开启大模型原生深度思考过程流式展示"
    )


@router.get("/chat", summary="课程兼容接口：GET 方式向智能体提问")
def chat_get_compat(
    question: str = Query(..., min_length=1, description="用户问题"),
    session_id: Optional[str] = Query(default=None, description="可选会话 ID"),
):
    return _chat(question, session_id, None)


def _chat(question, session_id, deep_thinking):
    """严格保留 web/note.md 与 day3/main.py 约定的 GET /chat?question=... 接口格式。"""
    sid = ensure_conversation(session_id, question)
    history = get_conversation_history(sid)
    append_message(sid, "user", question)

    result = run_agent_sync(question, history=history, deep_thinking=deep_thinking)
    append_message(
        sid,
        "assistant",
        result["answer"],
        tool_calls=result["tool_calls"],
        rag_traces=result["rag_traces"],
        citations=result["citations"],
        recommended_vehicle_ids=[v["vehicle_id"] for v in result["recommended_vehicles"]],
        latency_ms=result["latency_ms"],
        turn_meta=result,
    )
    return {
        "code": 200,
        "msg": "ok",
        "data": {
            "session_id": sid,
            "answer": result["answer"],
            "verification": result.get("verification"),
            "model_used": result.get("model_used"),
            "tool_calls": result["tool_calls"],
            "rag_traces": result["rag_traces"],
            "citations": result["citations"],
            "recommended_vehicles": result["recommended_vehicles"],
            "latency_ms": result["latency_ms"],
        },
    }


@router.post("/api/chat", summary="同步多轮智能体对话接口")
def chat_post(req: ChatRequest):
    return _chat(req.question, req.session_id, req.deep_thinking)


async def _sse_generator(
    question: str,
    session_id: Optional[str],
    deep_thinking: Optional[bool] = None,
):
    sid = ensure_conversation(session_id, question)
    history = get_conversation_history(sid)
    append_message(sid, "user", question)

    yield f"data: {json.dumps({'type': 'session', 'session_id': sid}, ensure_ascii=False)}\n\n"
    async for event in stream_agent_events(
        question,
        history=history,
        deep_thinking=deep_thinking,
    ):
        if event.get("type") == "done":
            append_message(
                sid,
                "assistant",
                event.get("answer", ""),
                tool_calls=event.get("tool_calls", []),
                rag_traces=event.get("rag_traces", []),
                citations=event.get("citations", []),
                recommended_vehicle_ids=[v["vehicle_id"] for v in event.get("recommended_vehicles", [])],
                latency_ms=event.get("latency_ms", 0),
                turn_meta=event,
            )
            event["session_id"] = sid
        yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@router.get("/api/chat/stream", summary="SSE 流式智能体对话（GET）")
async def chat_stream_get(
    question: str = Query(..., min_length=1),
    session_id: Optional[str] = Query(default=None),
    deep_thinking: Optional[bool] = Query(default=None),
):
    return StreamingResponse(
        _sse_generator(question, session_id, deep_thinking=deep_thinking),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/api/chat/stream", summary="SSE 流式智能体对话（POST）")
async def chat_stream_post(req: ChatRequest):
    return StreamingResponse(
        _sse_generator(req.question, req.session_id, deep_thinking=req.deep_thinking),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/api/history", summary="获取历史对话会话列表")
def history_list(limit: int = Query(default=30, ge=1, le=100)):
    return {"code": 200, "msg": "ok", "data": list_conversations(limit=limit)}


@router.get("/api/history/{session_id}", summary="获取单个会话的完整历史消息")
def history_detail(session_id: str):
    msgs = get_conversation_history(session_id)
    profile = extract_requirement_profile(active_turns(msgs))
    return {
        "code": 200,
        "msg": "ok",
        "data": {"session_id": session_id, "messages": msgs, "profile": profile},
    }


@router.delete("/api/history/{session_id}", summary="删除指定历史会话")
def history_delete(session_id: str):
    ok = delete_conversation(session_id)
    if not ok:
        raise HTTPException(status_code=404, detail="会话不存在")
    return {"code": 200, "msg": "deleted", "data": {"session_id": session_id}}
