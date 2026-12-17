"""本地回归用例。工具和数据库真实执行，模型返回由测试替身控制。"""

import asyncio
import json

import pytest
from langchain_core.messages import AIMessage, AIMessageChunk

from backend.agents import automind_agent as agent
from backend.agents.profile_extractor import extract_requirement_profile
from backend.config import settings
from backend.tools.car_tools import search_cars

QUESTION = "30万以内，纯电续航500公里以上的纯电车，推荐三款"
BAD = "纯电续航500km以上普遍28万以上，30万以内没有符合条件的车型，海豹620km版26.98万。"


@pytest.fixture(autouse=True)
def offline_planner(monkeypatch):
    # 此组用例专门验证规划模型不可用时的确定性保护，正常规划由 test_dialogue 覆盖。
    monkeypatch.setattr(agent, "_plan_turn", lambda *a: None)


def install(monkeypatch, answer=BAD, correction="还是没有车型"):
    calls = []

    class Fake:
        def invoke(self, *args, **kwargs):
            calls.append("review")
            return AIMessage(content=correction)

        async def ainvoke(self, *args, **kwargs):
            return self.invoke()

    class Planner:
        def invoke(self, *args, **kwargs):
            return {"messages": [AIMessage(content=answer)]}

        async def astream(self, *args, **kwargs):
            yield "messages", (AIMessageChunk(content=answer), {})
            yield "updates", {"model": {"messages": [AIMessage(content=answer)]}}

    monkeypatch.setattr(settings, "api_key", "test-only-placeholder")
    monkeypatch.setattr(agent, "get_agent", lambda **kw: Planner())
    monkeypatch.setattr(agent, "build_llm", lambda **kw: Fake())
    return calls


def test_30w_conflict(monkeypatch):
    calls = install(monkeypatch)
    results = agent.run_agent_sync(QUESTION)
    assert "22 个版本" in results["answer"] and "16 个车系" in results["answer"]
    assert "海豹" not in results["answer"] and "没有符合" not in results["answer"]
    assert calls == ["review"]
    assert len(results["recommended_vehicles"]) == 3
    for v in results["recommended_vehicles"]:
        assert v["powertrain_type"] == "纯电" and v["msrp_wan"] <= 30 and v["range_km"] >= 500
        assert v["series"] in results["answer"] and f"{v['msrp_wan']:.2f}" in results["answer"]
        assert f"{v['range_km']:g}" in results["answer"]


def test_stream_never_exposes_bad_draft(monkeypatch):
    install(monkeypatch)

    async def run():
        return [e async for e in agent.stream_agent_events(QUESTION)]

    events = asyncio.run(run())
    assert events[-1]["type"] == "done"
    assert BAD not in str(events)
    assert "".join(e["content"] for e in events if e["type"] == "token") == events[-1]["answer"]
    assert "22 个版本" in events[-1]["answer"]


def profile(*turns):
    return extract_requirement_profile([dict(role="user", content=t) for t in turns])


@pytest.mark.parametrize(
    "question,expected",
    [
        ("纯电，预算30万，500公里以上，推荐3款", 22),
        ("30万元以内，纯电续航≥500km的车有哪些", 22),
        ("预算5万元，购买一辆全新七座纯电SUV，续航超过800公里。", 0),
        ("20到30万，纯电，续航至少500km", 15),
        ("推荐纯电，预算119800元，续航515公里以上", 1),
        ("预算11.98万，纯电，续航超过515km，推荐3款", 0),
        ("预算低于11.98万，纯电，续航至少515km", 0),
        ("预算11.98万以内，纯电续航不低于515km", 1),
    ],
)
def test_hard_limits(question, expected):
    selection = agent._prepare(question, [], None)[-1]
    assert selection is not None
    assert len(selection.rows) == expected


def test_real_count_and_cap():
    r = json.loads(
        search_cars.invoke(
            {"price_max": 30, "min_range_km": 500, "powertrain_type": "纯电", "limit": 10}
        )
    )
    assert (r["total_matched"], r["returned"]) == (22, 10)
    s = agent._prepare(QUESTION, [], None)[-1]
    assert (len(s.rows), s.distinct) == (22, 16)
    assert sum(v["msrp_wan"] < 28 for v in s.rows) == 18
    assert all(v["msrp_wan"] <= 30 and v["range_km"] >= 500 for v in s.rows)


def test_missing_and_wrong_range():
    from backend.agents.selection import eligible

    s = agent._prepare(QUESTION, [], None)[-1]
    for changes in [
        dict(msrp_wan=30.01),
        dict(range_km=499, comprehensive_range_km=1200),
        dict(range_km=None),
        dict(powertrain_type="增程"),
    ]:
        assert not eligible(dict(s.rows[0], **changes), s.state)
    assert eligible(dict(s.rows[0], msrp_wan=30, range_km=500), s.state)
    assert s.validate('{"ids":["bad"]}') is None
    ids = [v["vehicle_id"] for v in s.fallback()]
    assert s.validate(json.dumps(dict(ids=[ids[0]] * 3))) is None
    assert s.validate(json.dumps(dict(ids=ids, price=11))) is None


def test_no_hits(monkeypatch):
    calls = install(monkeypatch, answer="可以购买虚构车型")
    r = agent.run_agent_sync("预算5万元，购买一辆全新七座纯电SUV，续航超过800公里。")
    assert not r["recommended_vehicles"] and "0 个版本" in r["answer"]
    assert "市场" not in r["answer"] and not calls


def test_review_replaces_conflict_once(monkeypatch):
    selection = agent._prepare(QUESTION, [], None)[-1]
    ids = [v["vehicle_id"] for v in reversed(selection.fallback())]
    calls = install(monkeypatch, correction=json.dumps({"ids": ids}))
    r = agent.run_agent_sync(QUESTION)
    assert r["verification"]["review"] == "regenerated"
    assert [v["vehicle_id"] for v in r["recommended_vehicles"]] == ids
    assert calls == ["review"] and BAD not in r["answer"]


def test_valid_first_pass_no_extra_request(monkeypatch):
    ids = [v["vehicle_id"] for v in agent._prepare(QUESTION, [], None)[-1].fallback()]
    calls = install(monkeypatch, answer=json.dumps({"ids": ids}))
    r = agent.run_agent_sync(QUESTION)
    assert not calls and r["verification"]["review"] == "passed"


def test_reviewer_timeout_falls_back(monkeypatch):
    install(monkeypatch)

    def fail(**kwargs):
        raise TimeoutError

    monkeypatch.setattr(agent, "build_llm", fail)
    r = agent.run_agent_sync(QUESTION)
    assert r["verification"]["review"] == "database"
    assert "22 个版本" in r["answer"] and BAD not in r["answer"]


def test_secondary_check_uses_actual_tool_ids(monkeypatch):
    install(monkeypatch)
    entry = {"name": "search_cars"}
    agent._capture_evidence(entry, search_cars.invoke(dict(brand="小米", price_max=30, limit=2)))
    assert len(entry["candidate_ids"]) == 2
    monkeypatch.setattr(agent, "_draft_sync", lambda *a: dict(answer=BAD, tool_calls=[entry]))
    r = agent.run_agent_sync("具体参数如何？")
    assert r["recommended_vehicles"] and all(
        v["vehicle_id"] in entry["candidate_ids"] for v in r["recommended_vehicles"]
    )
    assert BAD not in r["answer"]


def test_history_override_and_clear():
    p = profile(
        "预算30万，纯电SUV，续航至少500公里，必须快充，有充电桩", "预算再降低2万元，其他条件不变"
    )
    assert p["raw"]["price_max"] == 28 and p["raw"]["min_range_km"] == 500
    assert p["raw"]["body"] == ["SUV"] and p["raw"]["直流快充"]
    p = profile(QUESTION, "预算降到12万，换成插混，续航不限，不需要快充")
    assert p["raw"]["price_max"] == 12 and p["raw"]["powertrain"] == ["插电混动"]
    assert "min_range_km" not in p["raw"] and not p["raw"].get("直流快充")
    h = [dict(role="user", content=QUESTION), dict(role="assistant", content="只选小米，轴距3000以上")]
    _, p, _, s = agent._prepare("重新开始，预算15万，推荐燃油车", h, None)
    assert not p["raw"].get("brands") and not p["raw"].get("min_range_km")
    assert s.rows and all(v["powertrain_type"] == "燃油" for v in s.rows)


def test_budget_followup_keeps_other_conditions(monkeypatch):
    install(monkeypatch)
    h = [
        dict(role="user", content=QUESTION),
        dict(role="assistant", content="推荐 30 万 SUV，轴距至少3000"),
    ]
    r = agent.run_agent_sync("如果预算变成12万元呢？", h)
    assert len(r["recommended_vehicles"]) == 1
    assert r["recommended_vehicles"][0]["msrp_wan"] == 11.98
    assert "SUV" not in r["verification"]["filters"]


def test_other_questions_do_not_turn_into_shortlists(monkeypatch):
    install(monkeypatch, answer="根据车型手册，需确认具体版本。")
    for q in (
        "比亚迪海豹06纯电续航多少？",
        "纯电车的保养周期是多少？",
        "每年行驶20000公里，百公里油耗7升，油价8元，每年燃油费用是多少？",
    ):
        assert agent._prepare(q, [dict(role="user", content=QUESTION)], None)[-1] is None
        assert "matched" not in agent.run_agent_sync(q).get("verification", {})


def test_cost_uses_calculator_and_keeps_distance(monkeypatch):
    install(monkeypatch)
    from backend.tools.car_tools import compute_ownership_cost

    r = agent.run_agent_sync("预算15万，每天通勤60公里，推荐三款车并计算五年用车成本")
    assert len(r["recommended_vehicles"]) == 3
    for v in r["recommended_vehicles"]:
        c = compute_ownership_cost(vehicle_id=v["vehicle_id"], annual_km=18000)
        assert f"{c['multi_year_summary_yuan']['target_net_holding_cost']:,.0f}" in r["answer"]


def test_model_routing(monkeypatch):
    monkeypatch.setattr(settings, "deep_thinking_enabled", True)
    assert agent._prepare("你好", [], None)[2] is False
    assert agent._prepare(QUESTION, [], None)[2] is True
    assert agent._prepare("请结合手册详细分析充电时间", [], None)[2] is True
    assert agent._prepare("你好", [], True)[2] is True
    assert agent._prepare(QUESTION, [], False)[2] is False
    monkeypatch.setattr(settings, "deep_thinking_enabled", False)
    assert agent._prepare(QUESTION, [], None)[2] is False


def test_glm_preset_does_not_change_default(monkeypatch):
    from backend.router.configRouter import MODEL_PRESETS

    cfg = next(p for p in MODEL_PRESETS if p["id"] == "glm_review")
    monkeypatch.setattr(settings, "api_key", "fake-local-test-key")
    monkeypatch.setattr(settings, "thinking_model", cfg["thinking_model"])
    deep = agent.build_llm(deep_thinking=True)
    fast = agent.build_llm()
    assert deep.model_name == "Pro/zai-org/GLM-5.1"
    assert not deep.extra_body and fast.model_name == settings.llm_model


def test_full_http_flow_uses_isolated_history(monkeypatch, tmp_path):
    import sqlite3
    from fastapi.testclient import TestClient
    from backend.main import app

    db = tmp_path / "isolated.db"
    with (
        sqlite3.connect(settings.db_path.as_uri() + "?mode=ro", uri=True) as source,
        sqlite3.connect(db) as target,
    ):
        source.backup(target)
    monkeypatch.setattr(settings, "db_path", db)
    install(monkeypatch)
    with TestClient(app) as client:
        response = client.post("/api/chat", json=dict(question=QUESTION, deep_thinking=False)).json()[
            "data"
        ]
        assert response["model_used"] == settings.llm_model
        sid = response["session_id"]
        assert response["verification"]["matched"] == 22
        result = client.post(
            "/api/chat/stream",
            json=dict(session_id=sid, question="预算降到12万元呢？", deep_thinking=True),
        )
        events = [json.loads(l[6:]) for l in result.text.splitlines() if l.startswith("data: ")]
        last = events[-1]
        assert last["type"] == "done" and last["verification"]["matched"] == 1
        assert last["model_used"] == settings.thinking_model
        history = client.get("/api/history/" + sid).json()["data"]
        assert len(history["messages"]) == 4
        assert history["messages"][-1]["content"] == last["answer"]
        assert history["messages"][-1]["recommended_vehicles"] == last["recommended_vehicles"]
        assert BAD not in str(history)
        assert (
            client.get("/chat", params=dict(question=QUESTION)).json()["data"]["verification"]["matched"]
            == 22
        )


def test_topic_and_reset():
    p = profile(
        QUESTION, "比亚迪海豹06手册第几页？", "每年行驶2万公里燃油费用多少？", "把预算改为15万元"
    )
    assert p["raw"]["powertrain"] == ["纯电"] and not p["raw"].get("brands")
    assert p["raw"]["min_range_km"] == 500 and p["raw"]["price_max"] == 15
    p = profile("只看纯电，续航600km以上，必须支持快充", "改为燃油车")
    assert "min_range_km" not in p["raw"] and not p["raw"].get("直流快充")


def test_model_explicitly_selected():
    s = agent._prepare("预算30万，推荐小米SU7纯电车型", [], None)[-1]
    assert s.rows and all(v["series"] == "SU7" for v in s.rows)


def test_specific_model_not_ignored_when_too_expensive():
    s = agent._prepare("预算18万，推荐小鹏G6", [], None)[-1]
    assert s.rows and all(v["series"] == "G6" for v in s.rows)
    s = agent._prepare("预算15万，推荐小鹏G6", [], None)[-1]
    assert not s.rows
