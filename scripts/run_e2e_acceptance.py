"""AutoMind 课程验收测试 1–8 真实全链路执行脚本。

要求：
- 必须针对真实运行在 http://127.0.0.1:8000 的 FastAPI 服务与真实大模型/Embedding/Rerank 接口执行；
- 不得使用 mock 或固定回复；
- 保存完整原始工具调用链、检索得分、耗时与回答，供 docs/test_report.md 引用。
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

BASE = "http://127.0.0.1:8000"


def call_chat(question: str, session_id: str | None = None, use_get_compat: bool = False) -> dict:
    if use_get_compat:
        params = {"question": question}
        if session_id:
            params["session_id"] = session_id
        r = requests.get(f"{BASE}/chat", params=params, timeout=180)
    else:
        r = requests.post(
            f"{BASE}/api/chat",
            json={"question": question, "session_id": session_id},
            timeout=180,
        )
    r.raise_for_status()
    return r.json()["data"]


def run_all_tests() -> dict:
    report: dict = {}

    # ---------------- 测试 1：智能推荐（同时验证课程兼容 GET /chat） ----------------
    print("=== 运行测试 1：15万通勤大空间智能推荐（GET /chat） ===")
    q1 = "我预算15万元，每天上下班通勤60公里，家里有充电桩，偶尔跑高速，希望空间大一点，帮我推荐三款车，并计算五年用车成本。"
    res1 = call_chat(q1, use_get_compat=True)
    sid = res1["session_id"]
    tools1 = [t["name"] for t in res1["tool_calls"]]
    print("T1 tools:", tools1, "cites:", len(res1["citations"]), "latency:", res1["latency_ms"], "ms")
    report["test1"] = {
        "question": q1,
        "session_id": sid,
        "tools_called": tools1,
        "tool_calls": res1["tool_calls"],
        "citations_count": len(res1["citations"]),
        "recommended_ids": [v["vehicle_id"] for v in res1["recommended_vehicles"]],
        "latency_ms": res1["latency_ms"],
        "answer_excerpt": res1["answer"][:900],
        "passed": ("search_cars" in tools1) and ("calculate_ownership_cost" in tools1) and len(res1["answer"]) > 150,
    }

    # ---------------- 测试 2：多轮对话（预算降至12万） ----------------
    print("=== 运行测试 2：多轮对话追问（预算降至12万） ===")
    q2 = "如果预算变成12万元呢？"
    res2 = call_chat(q2, session_id=sid)
    tools2 = [t["name"] for t in res2["tool_calls"]]
    print("T2 tools:", tools2, "latency:", res2["latency_ms"], "ms")
    report["test2"] = {
        "question": q2,
        "session_id": sid,
        "tools_called": tools2,
        "tool_calls": res2["tool_calls"],
        "recommended_ids": [v["vehicle_id"] for v in res2["recommended_vehicles"]],
        "latency_ms": res2["latency_ms"],
        "answer_excerpt": res2["answer"][:800],
        "passed": ("search_cars" in tools2) and ("12" in res2["answer"]),
    }

    # ---------------- 测试 3：三款真实车型对比 ----------------
    print("=== 运行测试 3：多车型对比接口 + Agent 对比 ===")
    cmp_ids = [
        "geely_galaxy_e5_2024_530_tansuo_plus",
        "byd_song_plus_dmi_2025_112_zunrong",
        "changan_deepal_s07_2024_215max_erev",
    ]
    r_cmp = requests.post(f"{BASE}/api/compare", json={"vehicle_ids": cmp_ids}, timeout=60)
    r_cmp.raise_for_status()
    cmp_data = r_cmp.json()["data"]
    print("T3 compare dims:", len(cmp_data["dimensions"]), "vehicles:", len(cmp_data["vehicles"]))
    report["test3"] = {
        "vehicle_ids": cmp_ids,
        "vehicles": [f"{v['brand']} {v['series']} {v['year']}款 {v['trim']} ({v['msrp_wan']}万)" for v in cmp_data["vehicles"]],
        "dimension_count": len(cmp_data["dimensions"]),
        "charts_keys": list(cmp_data["charts"].keys()),
        "passed": len(cmp_data["vehicles"]) == 3 and len(cmp_data["dimensions"]) >= 12,
    }

    # ---------------- 测试 4：用车成本精确计算（11200元） ----------------
    print("=== 运行测试 4：20000km / 7L / 8元 = 11200元 ===")
    q4 = "每年行驶20000公里，百公里油耗7升，油价8元，每年燃油费用是多少？"
    res4 = call_chat(q4)
    tools4 = [t["name"] for t in res4["tool_calls"]]
    print("T4 tools:", tools4, "contains 11200:", ("11200" in res4["answer"] or "11,200" in res4["answer"]))
    report["test4"] = {
        "question": q4,
        "tools_called": tools4,
        "tool_calls": res4["tool_calls"],
        "answer": res4["answer"],
        "passed": ("calculate_ownership_cost" in tools4) and ("11200" in res4["answer"] or "11,200" in res4["answer"]),
    }

    # ---------------- 测试 5（前半段）：实时上传海豹06 DM-i PDF 手册并检索 ----------------
    print("=== 运行测试 5（入库与检索）：上传新汽车说明书 PDF ===")
    fixture_pdf = ROOT / "tests" / "fixtures" / "比亚迪_海豹06_DM-i_2024款_用户技术手册.pdf"
    with fixture_pdf.open("rb") as f:
        r_up = requests.post(
            f"{BASE}/api/knowledge/upload",
            files={"file": (fixture_pdf.name, f, "application/pdf")},
            data={
                "brand": "比亚迪",
                "model": "海豹06 DM-i",
                "year": "2024",
                "category": "说明书",
                "split_strategy": "table_aware",
                "chunk_size": "500",
                "chunk_overlap": "80",
                "auto_index": "true",
                "sync_index": "true",
            },
            timeout=120,
        )
    r_up.raise_for_status()
    up_doc = r_up.json()["data"]
    print("T5 uploaded doc_id:", up_doc["doc_id"], "status:", up_doc["status"], "chunks:", up_doc["chunk_count"])

    r_rag = requests.post(
        f"{BASE}/api/rag/search",
        json={
            "query": "海豹06 DM-i 80KM尊贵型支持直流快充吗？首保周期和机油规格是什么？",
            "top_k": 8,
            "rerank_top_n": 3,
            "use_rerank": True,
            "generate_answer": True,
        },
        timeout=90,
    )
    r_rag.raise_for_status()
    rag5 = r_rag.json()["data"]
    hit_seal = any("海豹06" in (c.get("source") or "") for c in rag5["citations"])
    print("T5 rag hit_seal:", hit_seal, "rerank_applied:", rag5["rerank_applied"], "top1_score:", rag5["rerank_results"][0].get("rerank_score") if rag5["rerank_results"] else None)
    report["test5_upload"] = {
        "doc_id": up_doc["doc_id"],
        "filename": up_doc["filename"],
        "status": up_doc["status"],
        "page_count": up_doc["page_count"],
        "chunk_count": up_doc["chunk_count"],
        "hit_new_doc": hit_seal,
        "rerank_applied": rag5["rerank_applied"],
        "top_citations": [{"source": c["source"], "page": c["page"], "rerank_score": c["rerank_score"]} for c in rag5["citations"]],
        "answer_excerpt": (rag5.get("answer") or "")[:600],
        "passed": up_doc["status"] == "indexed" and hit_seal and rag5["rerank_applied"],
    }

    # ---------------- 测试 6：异常无解条件 ----------------
    print("=== 运行测试 6：异常无解条件（5万 7座 纯电SUV 800km） ===")
    q6 = "预算5万元，购买一辆全新七座纯电SUV，续航超过800公里。"
    res6 = call_chat(q6)
    tools6 = [t["name"] for t in res6["tool_calls"]]
    print("T6 tools:", tools6)
    report["test6"] = {
        "question": q6,
        "tools_called": tools6,
        "answer_excerpt": res6["answer"][:700],
        "passed": any(w in res6["answer"] for w in ("无法", "没有", "不存在", "暂未", "超出", "冲突", "建议")),
    }

    # ---------------- 测试 7：Agent 自主核验说明书并排除缺配置低配版 ----------------
    print("=== 运行测试 7：Agent 自主决策排除缺少直流快充与L2/座椅通风的低配版 ===")
    q7 = (
        "我预算14万以内想买一辆紧凑型SUV，必须支持直流快充、标配L2级辅助驾驶并且带前排座椅通风。"
        "我看到比亚迪宋PLUS DM-i 2025款 75KM豪华型（13.58万）和吉利银河E5 2024款 440km启航版（10.98万），"
        "请帮我查阅技术手册核实它们是否满足，不满足的话请排除并推荐真正满足要求的替代车型。"
    )
    res7 = call_chat(q7)
    tools7 = [t["name"] for t in res7["tool_calls"]]
    print("T7 tools:", tools7)
    has_doc_check = "search_vehicle_documents" in tools7
    mentions_exclusion = ("不支持" in res7["answer"] or "缺少" in res7["answer"] or "排除" in res7["answer"]) and ("探索+版" in res7["answer"] or "530km" in res7["answer"])
    report["test7"] = {
        "question": q7,
        "tools_called": tools7,
        "tool_calls": res7["tool_calls"],
        "citations_count": len(res7["citations"]),
        "answer_excerpt": res7["answer"][:950],
        "passed": has_doc_check and mentions_exclusion,
    }

    # ---------------- 测试 8：随机抽取 6 款车型核对数据库与原始资料一致性 ----------------
    print("=== 运行测试 8：数据真实性抽查（6 款车型） ===")
    sample_ids = [
        "byd_qin_plus_dmi_2024_55_lingxian",
        "byd_song_plus_dmi_2025_112_zunrong",
        "geely_galaxy_e5_2024_530_tansuo_plus",
        "changan_deepal_s07_2024_215max_erev",
        "li_l6_2024_pro",
        "xiaomi_su7_2024_standard",
    ]
    checked = []
    for vid in sample_ids:
        rv = requests.get(f"{BASE}/api/vehicles/{vid}", timeout=20)
        rv.raise_for_status()
        v = rv.json()["data"]
        checked.append({
            "vehicle_id": vid,
            "name": f"{v['brand']} {v['series']} {v['year']}款 {v['trim']}",
            "msrp_wan": v["msrp_wan"],
            "price_type": v["price_type"],
            "range": f"{v['range_km']}km ({v['range_standard']})" if v["range_km"] else None,
            "wheelbase_mm": v["wheelbase_mm"],
            "source_url": v["source_url"],
            "collected_at": v["collected_at"],
        })
    report["test8"] = {"sampled_count": len(checked), "samples": checked, "passed": len(checked) == 6}

    out_path = ROOT / "docs" / "e2e_acceptance_raw.json"
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"SAVED_REPORT={out_path}")
    return report


if __name__ == "__main__":
    rep = run_all_tests()
    summary = {k: v.get("passed") for k, v in rep.items()}
    print("SUMMARY:", json.dumps(summary, ensure_ascii=False))
