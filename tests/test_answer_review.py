"""非选车问答的回归测试。模型调用使用固定响应，车辆和计算工具使用项目代码。"""

import asyncio
import json
from types import SimpleNamespace

import pytest
from backend.agents import automind_agent as agent
from backend.agents.answer_review import Review
from backend.tools.car_tools import (
    calculate_ownership_cost,
    calculate_purchase_budget,
    compare_vehicles,
    get_vehicle_details,
    get_knowledge_base_status,
    query_cars_db,
)


@pytest.fixture(autouse=True)
def offline_planner(monkeypatch):
    # 此组用例专门验证规划模型不可用时的确定性保护，正常规划由 test_dialogue 覆盖。
    monkeypatch.setattr(agent, "_plan_turn", lambda *a: None)


def draft(answer, *tools, citations=None):
    calls = []
    for tool, params in tools:
        event = {"name": tool.name, "args": params}
        agent._capture_evidence(event, tool.invoke(params))
        calls.append(event)
    return dict(
        answer=answer,
        tool_calls=calls,
        citations=citations or [],
        rag_traces=[],
        recommended_vehicles=[],
    )


def reviewer(monkeypatch, verdict="ok", answer=""):
    class Reviewer:
        def invoke(self, prompt):
            assert "本轮问题" in prompt
            return SimpleNamespace(content=json.dumps(dict(verdict=verdict, answer=answer)))

    monkeypatch.setattr(agent, "_repair_model", lambda deep: Reviewer())


def test_cost_conflict_even_when_model_approves(monkeypatch):
    reviewer(monkeypatch)
    q = "每年行驶20000公里，百公里油耗7升，油价8元，每年燃油费用是多少？"
    r = draft(
        "年燃油费用约为 18,900 元。",
        (
            calculate_ownership_cost,
            dict(annual_km=20000, fuel_consumption_l_100km=7, fuel_price_per_l=8),
        ),
    )
    monkeypatch.setattr(agent, "_draft_sync", lambda *a: r)
    result = agent.run_agent_sync(q)
    assert "11,200.00" in result["answer"] and "18,900" not in result["answer"]
    assert "_evidence" not in str(result) and result["verification"]["review"] == "limited"


def test_missing_tool_requeries_once(monkeypatch):
    calls = []

    def first(*args):
        calls.append(args[0])
        if len(calls) == 1:
            return draft("月供800元")
        return draft(
            "月供1元", (calculate_purchase_budget, dict(total_budget_wan=15, bare_car_price_wan=13.58))
        )

    monkeypatch.setattr(agent, "_draft_sync", first)
    result = agent.run_agent_sync("13.58万元，首付30%，分36期，年利率3.5%，月供多少？")
    assert len(calls) == 2 and "补查" in calls[1]
    assert "月供1元" not in result["answer"] and "元，总利息" in result["answer"]
    assert "_evidence" not in str(result)


def test_price_range_and_comparison():
    vehicles = query_cars_db(powertrain_type="纯电", limit=2)[0]
    a, b = vehicles
    assert a["series"] != b["series"]
    r = draft("数据", (compare_vehicles, dict(vehicle_ids=[a["vehicle_id"], b["vehicle_id"]])))
    review = Review("对比指导价", [], r)
    assert review.conflicts(f"{a['series']}指导价{b['msrp_wan']}万元")
    assert not review.conflicts(f"{a['series']}指导价{a['msrp_wan']}万元")
    single = Review("续航", [], draft("", (get_vehicle_details, dict(vehicle_id=a["vehicle_id"]))))
    assert single.conflicts("续航为9900公里")
    assert not single.conflicts(f"续航 {a['range_km']} km")


def test_kb_count_and_no_fabricated_reference():
    review = Review("有多少资料", [], draft("", (get_knowledge_base_status, {})))
    assert review.conflicts("知识库有999份文档")
    assert review.conflicts("详见《用户手册》第1页")
    assert not review.conflicts("知识库有18份文档")


def test_reference_must_match_file_and_page(monkeypatch):
    reviewer(monkeypatch, "rewrite", "《手册甲》第8页 [参考2]")
    r = draft(
        "详见《手册甲》第9页",
        citations=[
            dict(source="手册甲.pdf", page=2, ref_index=1, excerpt="支持交流慢充"),
            dict(source="手册乙.pdf", page=8, ref_index=2, excerpt="版本不同"),
        ],
    )
    review = Review("请查手册", [], r)
    assert review.conflicts("《手册甲》第8页")
    assert review.conflicts("参考 [3]") and not review.conflicts("《手册甲》第2页 [参考1]")
    agent._finish_qa(review, False)
    assert "第9页" not in r["answer"] and "支持交流慢充" in r["answer"]


@pytest.mark.parametrize(
    "question",
    ["纯电和插混有什么区别？", "什么是动能回收？", "家里没有充电桩，冬天短途开车要注意什么？"],
)
def test_general_qa_reviewed_before_stream(monkeypatch, question):
    reviewer(monkeypatch, "rewrite", "这是经过复核的概念解释。")

    async def events(*a, **k):
        yield dict(type="token", content="错误草稿")
        yield dict(type="done", **draft("错误草稿"))

    monkeypatch.setattr(agent, "_draft_events", events)

    async def run():
        return [ev async for ev in agent.stream_agent_events(question)]

    output = asyncio.run(run())
    assert "错误草稿" not in str(output)
    assert output[-1]["verification"]["kind"] == "qa"
    assert output[-1]["answer"] == "这是经过复核的概念解释。"


def test_insufficient_evidence_never_fabricates_source(monkeypatch):
    monkeypatch.setattr(agent, "_draft_sync", lambda *a: draft("见第55页"))
    result = agent.run_agent_sync("说明书里怎么写的？")
    assert "第55页" not in result["answer"]
    assert "没有检索到" in result["answer"]


def test_greeting_skips_extra_call(monkeypatch):
    monkeypatch.setattr(agent, "_draft_sync", lambda *a: draft("你好！"))
    monkeypatch.setattr(agent, "_repair_model", lambda *a: pytest.fail("寒暄不应复核"))
    assert agent.run_agent_sync("你好")["answer"] == "你好！"


@pytest.mark.parametrize(
    "q",
    [
        "冬天纯电车续航会打几折？",
        "插混和纯电哪种更适合我？",
        "纯电车没有充电桩可以买吗？",
        "SUV和轿车各有哪些优缺点？",
        "家里装不了充电桩，EV有什么风险？",
        "我想了解纯电车的保养周期",
    ],
)
def test_concept_not_treated_as_purchase(q):
    history = [dict(role="user", content="预算18万，推荐纯电SUV")]
    assert agent._prepare(q, history, None)[-1] is None


def test_wrong_table_and_mismatched_wheelbase():
    v = query_cars_db(powertrain_type="纯电", limit=1)[0][0]
    r = Review("参数", [], draft("", (get_vehicle_details, dict(vehicle_id=v["vehicle_id"]))))
    assert r.conflicts(f"|车型|指导价|续航|\n|---|---|---|\n|{v['series']}|36万|928km|")
    assert r.conflicts(f"{v['series']} 轴距为 9999 mm")


def test_semantic_review_failure_is_not_marked_verified(monkeypatch):
    monkeypatch.setattr(agent, "_draft_sync", lambda *a: draft("用制动过程中的部分能量给电池充电。"))

    def timeout(*args):
        raise TimeoutError

    monkeypatch.setattr(agent, "_repair_model", timeout)
    r = agent.run_agent_sync("动能回收是怎么工作的？")
    assert r["verification"]["review"] == "unchecked"


@pytest.mark.parametrize(
    "q,tool,args",
    [
        (
            "每年行驶2万公里，百公里油耗7升，油价8元，每年油费是多少？",
            calculate_ownership_cost,
            dict(annual_km=10000, fuel_consumption_l_100km=7, fuel_price_per_l=8),
        ),
        (
            "裸车价13.58万，分24期月供多少？",
            calculate_purchase_budget,
            dict(total_budget_wan=15, bare_car_price_wan=13.58, loan_term_months=36),
        ),
        (
            "年利率4.2%，36期，月供多少？",
            calculate_purchase_budget,
            dict(total_budget_wan=15, bare_car_price_wan=13.58, annual_interest_rate=0.035),
        ),
    ],
)
def test_tool_received_wrong_numbers(q, tool, args):
    review = Review(q, [], draft("", (tool, args)))
    assert "不一致" in review.missing() and "复查未通过" in review.fallback()


def test_verdict_parses_think_and_wrapped_json():
    review = Review("什么是动能回收？", [], draft("动能回收是在减速时将动能转化为电能存回电池。"))
    status, ans = review.verdict('<think>检查无事实冲突</think>\n复核结果：\n```json\n{"verdict":"ok"}\n```', [])
    assert status == "reviewed" and "动能回收" in ans


def test_review_model_disables_thinking_for_qwen32b(monkeypatch):
    from backend.config import settings

    monkeypatch.setattr(settings, "api_key", "local-test-key")
    monkeypatch.setattr(settings, "thinking_model", "Qwen/Qwen3-32B")
    normal = agent.build_llm(deep_thinking=True, review=False)
    rev = agent.build_llm(deep_thinking=True, review=True)
    assert normal.extra_body == {"enable_thinking": True, "thinking_budget": 1024}
    assert rev.extra_body == {"enable_thinking": False}
    assert rev.model_name == "Qwen/Qwen3-32B"
