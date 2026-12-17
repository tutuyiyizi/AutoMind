"""多轮对话会话与消息持久化服务（SQLite）。"""

from __future__ import annotations

import json
import uuid
from typing import Any

from backend.database.db import db_session
from backend.tools.car_tools import fetch_vehicle_by_id


def ensure_conversation(session_id: str | None = None, first_question: str | None = None) -> str:
    sid = (session_id or "").strip() or f"sess_{uuid.uuid4().hex[:12]}"
    title = (first_question or "新选车对话").strip()[:36] or "新选车对话"
    with db_session() as conn:
        row = conn.execute(
            "SELECT session_id FROM conversations WHERE session_id = ?", (sid,)
        ).fetchone()
        if not row:
            conn.execute(
                "INSERT INTO conversations (session_id, title) VALUES (?, ?)",
                (sid, title),
            )
    return sid


def _session_meta(row):
    try:
        value = json.loads(row[0]) if row and row[0] else {}
        return value if isinstance(value, dict) else {}
    except ValueError:
        return {}


def get_conversation_history(session_id: str) -> list[dict[str, Any]]:
    with db_session() as conn:
        profile_row = conn.execute(
            "SELECT user_profile_json FROM conversations WHERE session_id=?", (session_id,)
        ).fetchone()
        turns = _session_meta(profile_row).get("turns", {})
        rows = conn.execute(
            "SELECT * FROM messages WHERE session_id = ? ORDER BY id ASC",
            (session_id,),
        ).fetchall()

    results: list[dict[str, Any]] = []
    for r in rows:
        item = dict(r)
        item.update(turns.get(str(r["id"]), {}))
        for jkey, outkey in (
            ("tool_calls_json", "tool_calls"),
            ("rag_trace_json", "rag_traces"),
            ("citations_json", "citations"),
            ("recommended_vehicle_ids_json", "recommended_vehicle_ids"),
        ):
            try:
                item[outkey] = json.loads(item.get(jkey) or "[]")
            except Exception:
                item[outkey] = []
        vids = item.get("recommended_vehicle_ids") or []
        item["recommended_vehicles"] = [v for vid in vids if (v := fetch_vehicle_by_id(vid)) is not None]
        results.append(item)
    return results


def append_message(
    session_id: str,
    role: str,
    content: str,
    *,
    tool_calls: list[dict[str, Any]] | None = None,
    rag_traces: list[dict[str, Any]] | None = None,
    citations: list[dict[str, Any]] | None = None,
    recommended_vehicle_ids: list[str] | None = None,
    latency_ms: int = 0,
    turn_meta: dict | None = None,
) -> int:
    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO messages (
                session_id, role, content, tool_calls_json, rag_trace_json,
                citations_json, recommended_vehicle_ids_json, latency_ms
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                role,
                content,
                json.dumps(tool_calls or [], ensure_ascii=False),
                json.dumps(rag_traces or [], ensure_ascii=False),
                json.dumps(citations or [], ensure_ascii=False),
                json.dumps(recommended_vehicle_ids or [], ensure_ascii=False),
                int(latency_ms),
            ),
        )
        if turn_meta and role == "assistant":
            row = conn.execute(
                "SELECT user_profile_json FROM conversations WHERE session_id=?", (session_id,)
            ).fetchone()
            meta = _session_meta(row)
            meta.setdefault("turns", {})[str(cur.lastrowid)] = {
                k: turn_meta[k]
                for k in ("verification", "model_used", "context_scope")
                if k in turn_meta
            }
            conn.execute(
                "UPDATE conversations SET user_profile_json=? WHERE session_id=?",
                (json.dumps(meta, ensure_ascii=False), session_id),
            )
        conn.execute(
            "UPDATE conversations SET updated_at = datetime('now', 'localtime') WHERE session_id = ?",
            (session_id,),
        )
        return int(cur.lastrowid)


def list_conversations(limit: int = 30) -> list[dict[str, Any]]:
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT c.session_id, c.title, c.created_at, c.updated_at,
                   COUNT(m.id) AS message_count
            FROM conversations c
            LEFT JOIN messages m ON m.session_id = c.session_id
            GROUP BY c.session_id
            ORDER BY c.updated_at DESC
            LIMIT ?
            """,
            (int(limit),),
        ).fetchall()
    return [dict(r) for r in rows]


def delete_conversation(session_id: str) -> bool:
    with db_session() as conn:
        cur = conn.execute("DELETE FROM conversations WHERE session_id = ?", (session_id,))
        return cur.rowcount > 0
