"""语义规划契约。模拟兼容模型的输入输出，不调用外部接口。"""

import asyncio
import json
import sqlite3
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.agents import automind_agent as agent
from backend.agents.dialogue import Plan, active_turns, decode_plan
from backend.config import settings
from backend.main import app


@pytest.fixture(autouse=True)
def isolate(monkeypatch, tmp_path):
    dst = tmp_path / "sandbox.db"
    with (
        sqlite3.connect(settings.db_path.as_uri() + "?mode=ro", uri=True) as c,
        sqlite3.connect(dst) as o,
    ):
        c.backup(o)
    monkeypatch.setattr(settings, "api_key", "local-fixture-token")
    monkeypatch.setattr(settings, "db_path", dst)
    monkeypatch.setattr(settings, "deep_thinking_enabled", True)
    monkeypatch.setattr(agent, "build_llm", lambda **kwargs: pytest.fail("未模拟模型，禁止外部请求"))


def mock(monkeypatch, plans):
    calls = []

    class LLM:
        def invoke(self, messages):
            if isinstance(messages, list):
                request = json.loads(messages[-1].content)
                calls.append(request)
                response = plans.pop(0)
            else:
                response = {"verdict": "ok"}
            return SimpleNamespace(content=json.dumps(response, ensure_ascii=False))

    monkeypatch.setattr(agent, "build_llm", lambda **kwargs: LLM())
    return calls


def simple(text):
    return dict(
        answer=text, recommended_vehicles=[], tool_calls=[], citations=[], rag_traces=[], latency_ms=0
    )


def test_advice_beats_filter_pattern(monkeypatch):
    q = "预算20万，推荐我现在买还是先等一等？"
    mock(
        monkeypatch,
        [dict(task="advise", context="independent", goal="判断是否需要马上买车", complex=True)],
    )

    def draft(question, history, selection, deep):
        assert selection is None and deep and not history
        assert "判断是否需要马上买车" in question
        return simple("如果现在没有固定通勤需求，可以先等。若通勤方式很快要变，再比较租车和购车的支出。")

    monkeypatch.setattr(agent, "_draft_sync", draft)
    result = agent.run_agent_sync(q, [dict(role="user", content="只看纯电SUV")])
    assert result["verification"]["kind"] == "qa"
    assert "固定通勤" in result["answer"]


def test_clarification_one_call_then_answer(monkeypatch):
    plans = [
        dict(task="clarify", goal="确认谁使用", reply="主要是你自己开，还是经常接送家人？"),
        dict(
            task="explain",
            goal="解释概念",
            reply="轴距是前后车轴中心之间的距离。",
            context="independent",
        ),
    ]
    calls = mock(monkeypatch, plans)
    with TestClient(app) as client:
        assert client.get("/api/config/model").json()["data"]["agent_revision"]=="dialogue-review-v2"
        a = client.post("/api/chat", json={"question": "这俩哪个更适合我？"}).json()["data"]
        assert "经常接送" in a["answer"]
        sid = a["session_id"]
        b = client.post("/api/chat/stream", json={"question": "轴距是什么意思？", "session_id": sid})
        done = [json.loads(l[6:]) for l in b.text.splitlines() if l.startswith("data: ")][-1]
        assert "前后车轴" in done["answer"] and calls[1]["history"][-1]["text"] == a["answer"]
        history = client.get("/api/history/" + sid).json()["data"]["messages"]
        assert (
            history[-1]["context_scope"] == "independent"
            and history[-1]["verification"] == done["verification"]
        )
        assert len(active_turns(history)) == 2
        assert done["thought_steps"][0]["title"] == "本轮任务"


def test_followup_focus_and_reset(monkeypatch):
    history = [
        dict(role="user", content="给我几款15万元内的纯电车"),
        dict(role="assistant", content="共两款", recommended_vehicle_ids=["a", "b"]),
    ]
    mock(
        monkeypatch,
        [dict(task="research", goal="核对第二款", focus=["b", "invented"], needs=["vehicles"])],
    )
    plan = agent._plan_turn("第二款有快充吗？", history)
    assert plan.focus == ["b"] and plan.needs == ["vehicles"]
    other = Plan(task="select", goal="给家人买燃油车", context="reset")
    hist, profile, _, s = agent._prepare("换给父母买燃油车，25万", history, None, other)
    assert not hist and profile["raw"]["price_max"] == 25
    assert s.rows and all(v["powertrain_type"] == "燃油" for v in s.rows)
    history += [
        dict(role="user", content="换给父母买燃油车，25万"),
        dict(role="assistant", context_scope="reset", content="好的"),
    ]
    assert len(active_turns(history)) == 2


def test_malformed_plan_falls_back_to_rules(monkeypatch):
    mock(monkeypatch, [dict(task="other", goal="bad")])
    assert agent._plan_turn("帮我选车", []) is None


def test_clarification_no_question_is_not_sent():
    p = decode_plan(json.dumps(dict(task="clarify", goal="预算", reply="你应该买车")), set())
    assert not p.direct


def test_answer_understands_latest_goal_in_stream(monkeypatch):
    mock(monkeypatch, [dict(task="advise", goal="判断能否依靠单位充电", complex=True)])

    async def draft(message, history, **kw):
        assert kw["selection"] is None and "单位充电" in message
        yield dict(type="done", **simple("如果单位充电位稳定，家里没有桩也可以考虑纯电。"))

    monkeypatch.setattr(agent, "_draft_events", draft)

    async def run():
        return [
            e
            async for e in agent.stream_agent_events(
                "那要是公司能充呢？", [dict(role="user", content="家里无法安装充电桩")]
            )
        ]

    result = asyncio.run(run())[-1]
    assert "单位充电位" in result["answer"]
    assert result["verification"]["review"] == "reviewed"


def test_reasons_cannot_replace_catalog_numbers():
    s = agent._prepare("推荐15万元以下的纯电车", [], None)[-1]
    ids = [v["vehicle_id"] for v in s.fallback()]
    draft = json.dumps({"ids": ids, "reasons": ["指导价999万元"] * len(ids)})
    rows = s.validate(draft)
    assert "999万" not in s.render(rows, "passed", [])[0]
    reasons = ["通勤可在单位补电，长途前需确认补能点。"] * len(ids)
    r = s.validate(json.dumps(dict(ids=ids, reasons=reasons)))
    assert reasons[0] in s.render(r, "passed", [])[0]


def test_independent_turn_preserves_ui_profile_while_isolating_history(monkeypatch):
    history = [
        dict(role="user", content="我预算15万元，每天通勤60公里，家里有充电桩，推荐三款车"),
        dict(role="assistant", content="已推荐3款车型"),
    ]
    mock(
        monkeypatch,
        [
            dict(
                task="explain",
                context="independent",
                goal="解释轴距概念",
                reply="轴距是指汽车前轴中心到后轴中心的距离。",
            )
        ],
    )

    async def run():
        return [e async for e in agent.stream_agent_events("轴距是什么意思？", history)]

    events = asyncio.run(run())
    prof = next(e["profile"] for e in events if e["type"] == "profile")
    assert prof["has_profile"] is True
    assert prof["raw"]["price_max"] == 15
    assert prof["raw"]["charging"] == "有家用充电桩"
    assert events[-1]["context_scope"] == "independent"


def test_decode_plan_strips_prose_and_think():
    raw = '<think>判断这是独立概念问句</think>\n规划如下：{"task":"explain","context":"independent","goal":"解释轴距","reply":"轴距是前后轮中心距。"} 完毕'
    p = decode_plan(raw, set())
    assert p is not None and p.task == "explain" and p.context == "independent" and p.direct


def test_select_plan_never_marked_independent():
    raw = json.dumps(
        dict(task="select", context="independent", goal="15万内通勤大空间推荐三款车", needs=["vehicles", "cost"])
    )
    p = decode_plan(raw, set())
    assert p is not None and p.task == "select" and p.context == "continue"


def test_busy_thinking_model_falls_back_to_llm_model(monkeypatch):
    from langchain_core.messages import AIMessage

    called_deep = []

    class FakeAgent:
        def __init__(self, deep):
            self.deep = deep

        def invoke(self, *args, **kwargs):
            called_deep.append(self.deep)
            if self.deep:
                raise RuntimeError("Error code: 429 - System is too busy now.")
            return {"messages": [AIMessage(content="按主力模型完成回答。")]}

    monkeypatch.setattr(agent, "get_agent", lambda **kw: FakeAgent(kw.get("deep_thinking", False)))
    out = agent._draft_sync("对比两套方案", [], None, deep_thinking=True)
    assert called_deep == [True, False]
    assert out["model_used"] == settings.llm_model
    assert "主力模型" in out["answer"]
