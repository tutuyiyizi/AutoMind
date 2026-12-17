"""Agent 工具调用与 RAG 执行轨迹收集器（基于 contextvars，含防重复调用与步数上限熔断）。"""

from __future__ import annotations

import json
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any

# 单轮工具安全预算（防止 LLM 在缺失字段场景陷入重复调用死循环）
MAX_TOTAL_TOOL_CALLS = 7
PER_TOOL_MAX_CALLS: dict[str, int] = {
    "search_cars": 3,
    "search_vehicle_documents": 3,
    "get_vehicle_details": 2,
    "calculate_ownership_cost": 3,
    "compare_vehicles": 2,
    "calculate_purchase_budget": 3,
    "rank_vehicles": 2,
    "get_knowledge_base_status": 2,
}


def _normalize_call_signature(tool_name: str, args: dict[str, Any]) -> str:
    clean: dict[str, Any] = {}
    for k, v in (args or {}).items():
        if v is None or v == "" or v == 0 or v is False:
            continue
        if isinstance(v, str):
            clean[k] = " ".join(v.strip().lower().split())
        else:
            clean[k] = v
    return f"{tool_name}::{json.dumps(clean, sort_keys=True, ensure_ascii=False)}"


@dataclass
class AgentRunTrace:
    citations: list[dict[str, Any]] = field(default_factory=list)
    rag_traces: list[dict[str, Any]] = field(default_factory=list)
    referenced_vehicle_ids: list[str] = field(default_factory=list)
    tool_events: list[dict[str, Any]] = field(default_factory=list)
    call_signatures: dict[str, int] = field(default_factory=dict)
    tool_type_counts: dict[str, int] = field(default_factory=dict)
    total_tool_calls: int = 0
    blocked_calls: int = 0

    def add_vehicle_ids(self, vids: list[str]) -> None:
        for v in vids:
            if v and v not in self.referenced_vehicle_ids:
                self.referenced_vehicle_ids.append(v)

    def add_citations(self, cites: list[dict[str, Any]]) -> None:
        seen = {c.get("chunk_id") for c in self.citations}
        for c in cites:
            cid = c.get("chunk_id")
            if cid not in seen:
                self.citations.append(c)
                seen.add(cid)

    def check_and_record_call(self, tool_name: str, args: dict[str, Any]) -> str | None:
        """检查是否重复调用或超出单轮工具上限；若命中熔断则返回 JSON 止损指令，否则放行并登记。"""
        sig = _normalize_call_signature(tool_name, args)
        if self.call_signatures.get(sig, 0) >= 1:
            self.blocked_calls += 1
            return json.dumps(
                {
                    "blocked_duplicate": True,
                    "tool": tool_name,
                    "notice": (
                        "该工具已使用相同参数查询过，重复调用不会产生新信息。"
                        "请立即停止继续调用工具，直接基于已获取的结果回复用户；"
                        "若数据库与知识库均未收录用户询问的细分属性（如完整车身配色清单等），请如实告知用户。"
                    ),
                },
                ensure_ascii=False,
            )

        per_limit = PER_TOOL_MAX_CALLS.get(tool_name, 3)
        if self.tool_type_counts.get(tool_name, 0) >= per_limit or self.total_tool_calls >= MAX_TOTAL_TOOL_CALLS:
            self.blocked_calls += 1
            return json.dumps(
                {
                    "budget_reached": True,
                    "tool": tool_name,
                    "total_calls": self.total_tool_calls,
                    "notice": (
                        "本轮工具调用次数已达到安全上限。请立即停止调用任何工具，"
                        "直接基于已检索到的全部真实信息总结回答用户，并对暂未收录的数据如实说明。"
                    ),
                },
                ensure_ascii=False,
            )

        self.call_signatures[sig] = self.call_signatures.get(sig, 0) + 1
        self.tool_type_counts[tool_name] = self.tool_type_counts.get(tool_name, 0) + 1
        self.total_tool_calls += 1
        return None


_CURRENT_TRACE: ContextVar[AgentRunTrace | None] = ContextVar("automind_agent_trace", default=None)


def start_trace() -> AgentRunTrace:
    t = AgentRunTrace()
    _CURRENT_TRACE.set(t)
    return t


def get_trace() -> AgentRunTrace | None:
    return _CURRENT_TRACE.get()


def guard_tool_call(tool_name: str, args: dict[str, Any]) -> str | None:
    """在工具执行前检查当前 Agent 会话轨迹，防止重复调用与死循环。"""
    trace = get_trace()
    if trace is None:
        return None
    return trace.check_and_record_call(tool_name, args)


def clear_trace() -> None:
    _CURRENT_TRACE.set(None)
