"""RAG 检索策略消融评测引擎（真实对比：纯向量 vs 纯 BM25 vs 混合 RRF vs 混合+Rerank）。

所有指标均基于当前持久化 ChromaDB 向量库、BM25 词法索引与真实 Rerank 模型实时运行得出，
用于课程答辩量化验证混合检索与重排模块的有效性。
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

from backend.rag.retriever import hybrid_search_and_rerank

BENCHMARK_CASES: list[dict[str, Any]] = [
    {
        "id": "eval_01",
        "category": "精确版本配置差异",
        "query": "比亚迪宋PLUS DM-i 2025款 75KM豪华型支持直流快充和L2辅助驾驶吗？",
        "expected_sources": ["比亚迪_新能源主力车型", "2024_2025热门家用新能源SUV"],
        "expected_keywords": ["75KM", "直流快充"],
    },
    {
        "id": "eval_02",
        "category": "高低配核验",
        "query": "吉利银河E5 440km启航版和530km探索+版在座椅通风和L2辅助驾驶上有什么区别？",
        "expected_sources": ["吉利奇瑞长安长城", "2024_2025热门家用新能源SUV"],
        "expected_keywords": ["银河E5", "440", "启航"],
    },
    {
        "id": "eval_03",
        "category": "混动电池与快充",
        "query": "比亚迪海豹06 DM-i 80KM尊贵型与120KM尊荣型在快充能力和纯电续航上有什么差异？",
        "expected_sources": ["海豹06", "比亚迪_新能源主力车型"],
        "expected_keywords": ["海豹06", "80"],
    },
    {
        "id": "eval_04",
        "category": "新势力三电架构",
        "query": "小米SU7 标准版和Max版在电压平台和续航上有哪些核心差异？",
        "expected_sources": ["新势力与特斯拉", "中国市场主流在售车型"],
        "expected_keywords": ["SU7", "800V"],
    },
    {
        "id": "eval_05",
        "category": "充电补能指南",
        "query": "家里安装7kW交流充电桩充满70度电池大概需要多长时间？",
        "expected_sources": ["充电补能及家用充电桩"],
        "expected_keywords": ["7kW", "充电"],
    },
    {
        "id": "eval_06",
        "category": "保养与用车成本",
        "query": "纯电动车、插电混动车和传统燃油车在五年保养周期和主要保养项目上有什么区别？",
        "expected_sources": ["保养周期与五年用车成本"],
        "expected_keywords": ["保养", "燃油"],
    },
    {
        "id": "eval_07",
        "category": "豪华品牌BBA配置",
        "query": "宝马5系 525Li、奔驰E 300 L和奥迪A6L在轴距、燃油标号和常规保养周期上有什么要求？",
        "expected_sources": ["BBA_豪华品牌"],
        "expected_keywords": ["95", "保养"],
    },
    {
        "id": "eval_08",
        "category": "二线豪华与新豪华",
        "query": "雷克萨斯ES和RX的免费保修保养政策分别是多少年多少万公里？",
        "expected_sources": ["豪华与热门新能源"],
        "expected_keywords": ["雷克萨斯", "免费"],
    },
    {
        "id": "eval_09",
        "category": "家庭空间与动力选型",
        "query": "家里有私桩且偶尔跑高速，选择纯电还是插电混动/增程更合适？",
        "expected_sources": ["家庭购车动力类型与空间尺寸"],
        "expected_keywords": ["纯电", "混动"],
    },
    {
        "id": "eval_10",
        "category": "合资与豪华技术参数",
        "query": "极氪001和极氪7X的800V超充最快从10%充到80%需要几分钟？",
        "expected_sources": ["豪华与热门新能源"],
        "expected_keywords": ["极氪", "800V"],
    },
]


def _is_hit(item: dict[str, Any], case: dict[str, Any]) -> bool:
    meta = item.get("metadata") or {}
    source = str(meta.get("source") or "").lower()
    content = str(item.get("content") or "").lower()
    combined = source + "\n" + content

    source_match = any(s.lower() in source for s in case["expected_sources"])
    kw_hits = sum(1 for kw in case["expected_keywords"] if kw.lower() in combined)
    need_kw = min(len(case["expected_keywords"]), 2)
    return (source_match and kw_hits >= 1) or (kw_hits >= need_kw)


def _first_hit_rank(items: list[dict[str, Any]], case: dict[str, Any], k: int) -> int | None:
    for idx, item in enumerate(items[:k], start=1):
        if _is_hit(item, case):
            return idx
    return None


def _eval_one(case: dict[str, Any], top_k: int, alpha: float) -> dict[str, Any]:
    recall_k = max(top_k * 2, 12)
    res = hybrid_search_and_rerank(
        query=case["query"],
        top_k=recall_k,
        rerank_top_n=top_k,
        alpha=alpha,
        use_rerank=True,
        generate_answer=False,
    )
    timings = res.get("timings") or {}
    vec_ms = float(timings.get("embedding_ms", 0)) + float(timings.get("vector_search_ms", 0))
    bm25_ms = float(timings.get("preprocess_ms", 0)) + float(timings.get("bm25_search_ms", 0))
    hyb_ms = vec_ms + float(timings.get("bm25_search_ms", 0))
    rr_ms = hyb_ms + float(timings.get("rerank_ms", 0))

    vec_rank = _first_hit_rank(res.get("vector_results") or [], case, top_k)
    bm25_rank = _first_hit_rank(res.get("bm25_results") or [], case, top_k)
    hyb_rank = _first_hit_rank(res.get("hybrid_results") or [], case, top_k)
    rr_rank = _first_hit_rank(res.get("rerank_results") or [], case, top_k)

    top_item = (res.get("rerank_results") or [{}])[0]
    top_meta = top_item.get("metadata") or {}

    return {
        "id": case["id"],
        "category": case["category"],
        "query": case["query"],
        "expected_sources": case["expected_sources"],
        "vector_rank": vec_rank,
        "bm25_rank": bm25_rank,
        "hybrid_rank": hyb_rank,
        "rerank_rank": rr_rank,
        "top_rerank_score": top_item.get("rerank_score"),
        "top_source": top_meta.get("source"),
        "top_page": top_meta.get("page"),
        "rerank_applied": bool(res.get("rerank_applied")),
        "timings": {
            "vector_only": round(vec_ms, 1),
            "bm25_only": round(bm25_ms, 1),
            "hybrid_rrf": round(hyb_ms, 1),
            "hybrid_rerank": round(rr_ms, 1),
        },
        "improved_over_vector": (
            rr_rank is not None and (vec_rank is None or rr_rank < vec_rank)
        ),
    }


def _aggregate(rows: list[dict[str, Any]], key: str, timing_key: str, label: str) -> dict[str, Any]:
    n = max(len(rows), 1)
    hit1 = sum(1 for r in rows if r[key] == 1)
    hitk = sum(1 for r in rows if r[key] is not None)
    mrr = sum((1.0 / r[key]) if r[key] else 0.0 for r in rows) / n
    avg_ms = sum(r["timings"][timing_key] for r in rows) / n
    return {
        "strategy": timing_key,
        "label": label,
        "hit_at_1_pct": round(hit1 * 100.0 / n, 1),
        "hit_at_k_pct": round(hitk * 100.0 / n, 1),
        "mrr": round(mrr, 4),
        "avg_latency_ms": round(avg_ms, 1),
    }


def run_rag_ablation_benchmark(top_k: int = 5, alpha: float = 0.6) -> dict[str, Any]:
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(_eval_one, case, top_k, alpha) for case in BENCHMARK_CASES]
        per_query = [f.result() for f in futures]

    summary = [
        _aggregate(per_query, "vector_rank", "vector_only", "纯向量检索 (bge-m3)"),
        _aggregate(per_query, "bm25_rank", "bm25_only", "纯 BM25 词法检索"),
        _aggregate(per_query, "hybrid_rank", "hybrid_rrf", "向量 + BM25 混合 (RRF)"),
        _aggregate(per_query, "rerank_rank", "hybrid_rerank", "混合检索 + Rerank 重排"),
    ]

    improved_count = sum(1 for r in per_query if r["improved_over_vector"])
    return {
        "top_k": top_k,
        "alpha": alpha,
        "case_count": len(per_query),
        "improved_over_vector_count": improved_count,
        "summary": summary,
        "cases": per_query,
    }
