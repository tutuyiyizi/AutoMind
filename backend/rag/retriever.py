"""3.7–3.11 混合检索（Chroma 向量 + BM25 词法）、Rerank 重排、防混淆上下文组装与 RAG 实验室追踪模块。

明确区分并输出不同阶段的真实得分：
- vector_score: 向量余弦相似度（由 ChromaDB 余弦距离换算 1 - distance）
- bm25_score: BM25Okapi 词法匹配得分（结合 jieba 汽车专词分词）
- hybrid_rrf_score: 加权 Reciprocal Rank Fusion 混合融合得分
- rerank_score: 真实调用 Rerank 模型（BAAI/bge-reranker-v2-m3）返回的相关性重排得分
"""

from __future__ import annotations

import json
import re
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import jieba
import requests
from langchain_openai import ChatOpenAI
from rank_bm25 import BM25Okapi

from backend.config import settings
from backend.database.db import db_session
from backend.rag.cleaner import BRAND_ALIAS, KNOWN_BRANDS, KNOWN_MODELS
from backend.rag.indexer import get_embeddings, get_vector_store

# 向 jieba 注入汽车专业术语，避免型号、动力术语和数字参数被切碎
_AUTO_TERMS = [
    "DM-i", "Hi4", "CLTC", "WLTC", "NEDC", "800V", "400V", "VTOL", "DiPilot", "DiLink",
    "Flyme", "XNGP", "XPILOT", "Autopilot", "NOA", "NGP", "HUD", "AR-HUD", "CDC",
    "磷酸铁锂", "三元锂", "刀片电池", "神盾短刀", "直流快充", "交流慢充", "对外放电",
    "插电混动", "油电混动", "增程", "纯电", "热泵空调", "座椅通风", "座椅加热",
    "秦PLUS", "海豹06", "宋PLUS", "宋Pro", "元PLUS", "银河E5", "星越L", "风云T9",
    "深蓝S07", "哈弗猛龙", "MONA", "M03", "Model3", "ModelY", "SU7", "ET5T", "ID.4",
    "CROZZ", "凯美瑞", "荣放", "RAV4", "赛那", "CR-V", "轩逸", "帕萨特", "朗逸",
    "325Li", "C260L", "A4L", "腾势D9", "75KM", "112KM", "115KM", "120KM", "55KM",
    "440km", "530km", "领先型", "超越型", "豪华型", "尊荣型", "启航版", "探索+版",
]
for _term in _AUTO_TERMS:
    jieba.add_word(_term)

_BM25_LOCK = threading.Lock()
_BM25_CACHE: dict[str, Any] = {"ready": False, "bm25": None, "records": []}
_EMBED_LOCK = threading.Lock()
_EMBED_CACHE: OrderedDict[str, list[float]] = OrderedDict()
_EMBED_CACHE_MAX = 128


def _get_query_embedding_cached(text: str) -> list[float]:
    with _EMBED_LOCK:
        if text in _EMBED_CACHE:
            _EMBED_CACHE.move_to_end(text)
            return _EMBED_CACHE[text]
    vec = get_embeddings().embed_query(text)
    with _EMBED_LOCK:
        _EMBED_CACHE[text] = vec
        if len(_EMBED_CACHE) > _EMBED_CACHE_MAX:
            _EMBED_CACHE.popitem(last=False)
    return vec


def invalidate_bm25_cache() -> None:
    with _BM25_LOCK:
        _BM25_CACHE["ready"] = False
        _BM25_CACHE["bm25"] = None
        _BM25_CACHE["records"] = []


def clear_embedding_cache() -> None:
    with _EMBED_LOCK:
        _EMBED_CACHE.clear()


def _tokenize(text: str) -> list[str]:
    text = text.lower()
    raw_tokens = jieba.lcut_for_search(text)
    tokens: list[str] = []
    for t in raw_tokens:
        t = t.strip()
        if not t or re.fullmatch(r"[\W_]+", t):
            continue
        tokens.append(t)
    # 额外保留字母数字型号片段（如 75km / 530km / 800v / dm-i）
    for m in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+|\.[a-z0-9]+)?", text):
        if len(m) >= 2 and m not in tokens:
            tokens.append(m)
    return tokens


def _ensure_bm25() -> tuple[BM25Okapi | None, list[dict[str, Any]]]:
    with _BM25_LOCK:
        if _BM25_CACHE["ready"]:
            return _BM25_CACHE["bm25"], _BM25_CACHE["records"]

        with db_session() as conn:
            rows = conn.execute(
                """
                SELECT c.chunk_id, c.doc_id, c.page, c.content, c.metadata_json
                FROM document_chunks c
                JOIN documents d ON d.doc_id = c.doc_id
                WHERE d.status = 'indexed'
                ORDER BY c.doc_id, c.chunk_index
                """
            ).fetchall()

        records: list[dict[str, Any]] = []
        corpus: list[list[str]] = []
        for r in rows:
            meta = json.loads(r["metadata_json"])
            rec = {
                "chunk_id": r["chunk_id"],
                "doc_id": r["doc_id"],
                "page": r["page"],
                "content": r["content"],
                "metadata": meta,
            }
            records.append(rec)
            # 将品牌/车型/版本与正文联合索引，提升精确型号召回
            header_hint = f"{meta.get('brand', '')} {meta.get('model', '')} {meta.get('trim', '')} {meta.get('source', '')}"
            corpus.append(_tokenize(header_hint + " " + r["content"]))

        bm25 = BM25Okapi(corpus) if corpus else None
        _BM25_CACHE["ready"] = True
        _BM25_CACHE["bm25"] = bm25
        _BM25_CACHE["records"] = records
        return bm25, records


def preprocess_query(question: str) -> dict[str, Any]:
    cleaned = re.sub(r"\s+", " ", (question or "").strip())
    detected_brands = []
    for b in KNOWN_BRANDS:
        if b in cleaned:
            norm = BRAND_ALIAS.get(b, b)
            if norm not in detected_brands:
                detected_brands.append(norm)
    detected_models = [m for m in KNOWN_MODELS if m.lower() in cleaned.lower()]
    years = [int(y) for y in re.findall(r"(202[0-7])", cleaned)]
    tokens = _tokenize(cleaned)
    return {
        "original_query": question,
        "cleaned_query": cleaned,
        "detected_brands": detected_brands,
        "detected_models": detected_models,
        "detected_years": years,
        "tokens": tokens,
    }


def _match_filters(meta: dict[str, Any], filters: dict[str, Any] | None) -> bool:
    if not filters:
        return True
    for k, v in filters.items():
        if v is None or v == "" or v == 0:
            continue
        mv = meta.get(k)
        if k == "year":
            if int(mv or 0) != int(v):
                return False
        else:
            if str(v).lower() not in str(mv or "").lower():
                return False
    return True


def _build_chroma_where(filters: dict[str, Any] | None) -> dict[str, Any] | None:
    if not filters:
        return None
    clauses = []
    for k in ("brand", "category", "document_id"):
        v = filters.get(k)
        if v:
            clauses.append({k: v})
    if filters.get("year"):
        clauses.append({"year": int(filters["year"])})
    if not clauses:
        return None
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


def _call_rerank(query: str, texts: list[str], top_n: int) -> tuple[list[dict[str, Any]], str | None]:
    """真实调用硅基流动 /rerank 模型接口，返回重排结果列表与错误提示（如有）。"""
    if not texts:
        return [], None
    if not settings.rerank_model:
        return [], "未配置 Rerank 模型（已自动回退混合 RRF 排序）"
    try:
        resp = requests.post(
            url=f"{settings.base_url}/rerank",
            headers={
                "Authorization": f"Bearer {settings.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.rerank_model,
                "query": query,
                "documents": texts,
                "top_n": min(top_n, len(texts)),
                "return_documents": False,
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("results", []), None
    except Exception as exc:
        return [], str(exc)


def assemble_context(items: list[dict[str, Any]], max_chars: int | None = None) -> tuple[str, list[dict[str, Any]]]:
    """3.10 上下文组装：去重、控长、强制携带品牌/车型/年款/版本与来源页码锚头防止配置混淆。"""
    budget = max_chars or settings.max_context_chars
    seen_sigs: set[str] = set()
    blocks: list[str] = []
    citations: list[dict[str, Any]] = []
    used = 0

    for idx, item in enumerate(items, start=1):
        text = (item.get("content") or "").strip()
        sig = re.sub(r"\s+", "", text)[:120]
        if not text or sig in seen_sigs:
            continue
        seen_sigs.add(sig)

        meta = item.get("metadata") or {}
        source = meta.get("source") or "未知来源"
        page = meta.get("page") or 1
        brand = meta.get("brand") or ""
        model = meta.get("model") or ""
        year = meta.get("year") or ""
        trim = meta.get("trim") or ""
        category = meta.get("category") or "综合资料"

        car_label = " ".join(
            p for p in [str(brand), str(model), f"{year}款" if year else "", str(trim)] if p
        ).strip() or "通用汽车资料"

        header = f"[参考{idx}] 来源：《{source}》第 {page} 页 | 车型版本：{car_label} | 类别：{category}"
        block = f"{header}\n{text}"

        if used + len(block) > budget and blocks:
            remain = budget - used
            if remain > 220:
                block = block[:remain] + "..."
            else:
                break

        blocks.append(block)
        used += len(block) + 2
        citations.append(
            {
                "ref_index": idx,
                "chunk_id": item.get("chunk_id"),
                "document_id": meta.get("document_id"),
                "source": source,
                "page": page,
                "brand": brand,
                "model": model,
                "year": year or None,
                "trim": trim,
                "category": category,
                "rerank_score": item.get("rerank_score"),
                "hybrid_rrf_score": item.get("hybrid_rrf_score"),
                "vector_score": item.get("vector_score"),
                "bm25_score": item.get("bm25_score"),
                "excerpt": text[:360] + ("..." if len(text) > 360 else ""),
                "full_content": text,
            }
        )

    return "\n\n---\n\n".join(blocks), citations


def hybrid_search_and_rerank(
    query: str,
    *,
    top_k: int = 10,
    rerank_top_n: int = 4,
    alpha: float = 0.6,
    filters: dict[str, Any] | None = None,
    use_rerank: bool = True,
    generate_answer: bool = False,
) -> dict[str, Any]:
    """执行完整 RAG 检索流水线并返回全阶段可观测数据（供 Agent 工具与 RAG 实验室复用）。"""
    timings: dict[str, float] = {}
    t_total_start = time.perf_counter()

    # 1. 问题预处理
    t0 = time.perf_counter()
    prep = preprocess_query(query)
    cleaned_query = prep["cleaned_query"]
    timings["preprocess_ms"] = round((time.perf_counter() - t0) * 1000, 1)

    if not cleaned_query:
        return {
            "query_info": prep,
            "embedding_dim": 0,
            "vector_results": [],
            "bm25_results": [],
            "hybrid_results": [],
            "rerank_results": [],
            "rerank_applied": False,
            "rerank_error": "问题为空",
            "assembled_context": "",
            "citations": [],
            "answer": None,
            "timings": timings,
        }

    # 2. 问题向量化（带线程安全 LRU 缓存）
    t0 = time.perf_counter()
    query_vec = _get_query_embedding_cached(cleaned_query)
    embedding_dim = len(query_vec)
    timings["embedding_ms"] = round((time.perf_counter() - t0) * 1000, 1)

    # 3 & 4. 并发执行向量相似度检索与 BM25 关键词检索
    chroma_where = _build_chroma_where(filters)

    def _run_vector():
        ts = time.perf_counter()
        vs = get_vector_store()
        hits: list[dict[str, Any]] = []
        try:
            raw_hits = vs._collection.query(
                query_embeddings=[query_vec],
                n_results=max(1, min(top_k, max(1, vs._collection.count()))),
                where=chroma_where,
                include=["documents", "metadatas", "distances"],
            )
            ids_list = (raw_hits.get("ids") or [[]])[0]
            docs_list = (raw_hits.get("documents") or [[]])[0]
            metas_list = (raw_hits.get("metadatas") or [[]])[0]
            dists_list = (raw_hits.get("distances") or [[]])[0]

            for rank, (cid, doc_txt, meta, dist) in enumerate(
                zip(ids_list, docs_list, metas_list, dists_list), start=1
            ):
                meta = meta or {}
                if not _match_filters(meta, filters):
                    continue
                sim_score = round(max(0.0, min(1.0, 1.0 - float(dist))), 4)
                hits.append(
                    {
                        "rank": rank,
                        "chunk_id": cid,
                        "content": doc_txt,
                        "metadata": meta,
                        "score_type": "vector_cosine_similarity",
                        "vector_score": sim_score,
                    }
                )
        except Exception:
            hits = []
        return hits, round((time.perf_counter() - ts) * 1000, 1)

    def _run_bm25():
        ts = time.perf_counter()
        bm25, bm25_records = _ensure_bm25()
        hits: list[dict[str, Any]] = []
        if bm25 is not None and bm25_records and prep["tokens"]:
            scores = bm25.get_scores(prep["tokens"])
            scored_indices = sorted(
                range(len(scores)), key=lambda i: float(scores[i]), reverse=True
            )
            for i in scored_indices:
                sc = float(scores[i])
                if sc <= 0:
                    break
                rec = bm25_records[i]
                if not _match_filters(rec["metadata"], filters):
                    continue
                hits.append(
                    {
                        "rank": len(hits) + 1,
                        "chunk_id": rec["chunk_id"],
                        "content": rec["content"],
                        "metadata": rec["metadata"],
                        "score_type": "bm25_okapi",
                        "bm25_score": round(sc, 4),
                    }
                )
                if len(hits) >= top_k:
                    break
        return hits, round((time.perf_counter() - ts) * 1000, 1)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_vec = pool.submit(_run_vector)
        f_bm = pool.submit(_run_bm25)
        vector_results, timings["vector_search_ms"] = f_vec.result()
        bm25_results, timings["bm25_search_ms"] = f_bm.result()

    # 5. 混合检索融合（Weighted RRF）
    t0 = time.perf_counter()
    rrf_k = 60.0
    alpha = max(0.0, min(1.0, float(alpha)))
    merged: dict[str, dict[str, Any]] = {}

    for item in vector_results:
        cid = item["chunk_id"]
        merged[cid] = {
            "chunk_id": cid,
            "content": item["content"],
            "metadata": item["metadata"],
            "vector_score": item["vector_score"],
            "vector_rank": item["rank"],
            "bm25_score": None,
            "bm25_rank": None,
            "channels": ["vector"],
            "hybrid_rrf_score": alpha * (1.0 / (rrf_k + item["rank"])),
        }

    for item in bm25_results:
        cid = item["chunk_id"]
        add_score = (1.0 - alpha) * (1.0 / (rrf_k + item["rank"]))
        if cid in merged:
            merged[cid]["bm25_score"] = item["bm25_score"]
            merged[cid]["bm25_rank"] = item["rank"]
            merged[cid]["channels"].append("bm25")
            merged[cid]["hybrid_rrf_score"] += add_score
        else:
            merged[cid] = {
                "chunk_id": cid,
                "content": item["content"],
                "metadata": item["metadata"],
                "vector_score": None,
                "vector_rank": None,
                "bm25_score": item["bm25_score"],
                "bm25_rank": item["rank"],
                "channels": ["bm25"],
                "hybrid_rrf_score": add_score,
            }

    hybrid_list = sorted(
        merged.values(), key=lambda x: x["hybrid_rrf_score"], reverse=True
    )[:top_k]
    for rank, item in enumerate(hybrid_list, start=1):
        item["rank_before_rerank"] = rank
        item["hybrid_rrf_score"] = round(item["hybrid_rrf_score"], 5)
        item["score_type"] = "hybrid_rrf"
    timings["hybrid_fusion_ms"] = round((time.perf_counter() - t0) * 1000, 1)

    # 6. Rerank 二次重排
    t0 = time.perf_counter()
    rerank_results: list[dict[str, Any]] = []
    rerank_applied = False
    rerank_error: str | None = None

    if use_rerank and hybrid_list:
        texts = [item["content"] for item in hybrid_list]
        rr_raw, rerank_error = _call_rerank(cleaned_query, texts, rerank_top_n)
        if rr_raw:
            rerank_applied = True
            for new_rank, rr in enumerate(rr_raw, start=1):
                orig_idx = int(rr["index"])
                if 0 <= orig_idx < len(hybrid_list):
                    base = dict(hybrid_list[orig_idx])
                    base["rank_after_rerank"] = new_rank
                    base["rank_delta"] = base["rank_before_rerank"] - new_rank
                    base["rerank_score"] = round(float(rr.get("relevance_score", 0.0)), 4)
                    base["score_type"] = "rerank_relevance_score"
                    rerank_results.append(base)

    if not rerank_results:
        for new_rank, item in enumerate(hybrid_list[:rerank_top_n], start=1):
            base = dict(item)
            base["rank_after_rerank"] = new_rank
            base["rank_delta"] = 0
            base["rerank_score"] = None
            rerank_results.append(base)
    timings["rerank_ms"] = round((time.perf_counter() - t0) * 1000, 1)

    # 7. 上下文组装
    t0 = time.perf_counter()
    assembled_context, citations = assemble_context(rerank_results)
    timings["context_assembly_ms"] = round((time.perf_counter() - t0) * 1000, 1)

    # 8. 可选：RAG 实验室直接基于组装上下文生成大模型回答
    answer: str | None = None
    if generate_answer:
        t0 = time.perf_counter()
        if not assembled_context:
            answer = "当前知识库中未检索到与该问题直接相关的汽车技术资料。"
        else:
            llm = ChatOpenAI(
                api_key=settings.api_key or ("ollama" if settings.is_local_provider else ""),
                base_url=settings.base_url,
                model=settings.llm_model,
                temperature=0.2,
            )
            prompt = (
                "你是 AutoMind 汽车知识库问答助手。请严格根据下方检索到的参考资料回答问题：\n"
                "1. 只依据参考资料作答，严禁编造参数或来源。\n"
                "2. 明确区分具体品牌、车系、年款与配置版本，防止混淆。\n"
                "3. 在关键结论后标注引用编号如 [参考1]。\n"
                "4. 若资料不足以回答，请如实说明。\n\n"
                f"参考资料：\n{assembled_context}\n\n"
                f"用户问题：{cleaned_query}"
            )
            resp = llm.invoke(prompt)
            answer = resp.content if hasattr(resp, "content") else str(resp)
        timings["llm_answer_ms"] = round((time.perf_counter() - t0) * 1000, 1)

    timings["total_ms"] = round((time.perf_counter() - t_total_start) * 1000, 1)

    return {
        "query_info": prep,
        "embedding_model": settings.embedding_model,
        "rerank_model": settings.rerank_model,
        "embedding_dim": embedding_dim,
        "params": {
            "top_k": top_k,
            "rerank_top_n": rerank_top_n,
            "alpha": alpha,
            "filters": filters or {},
            "use_rerank": use_rerank,
        },
        "vector_results": vector_results,
        "bm25_results": bm25_results,
        "hybrid_results": hybrid_list,
        "rerank_results": rerank_results,
        "rerank_applied": rerank_applied,
        "rerank_error": rerank_error,
        "assembled_context": assembled_context,
        "citations": citations,
        "answer": answer,
        "timings": timings,
    }


def batch_hybrid_search_and_rerank(
    queries: list[str],
    *,
    top_k: int = 8,
    rerank_top_n: int = 3,
    filters: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """多线程并发执行多条 RAG 混合检索+重排子查询，显著压缩多车资料核查耗时。"""
    clean_qs = [q.strip() for q in queries if q and q.strip()][:3]
    if not clean_qs:
        return []
    if len(clean_qs) == 1:
        return [
            hybrid_search_and_rerank(
                clean_qs[0], top_k=top_k, rerank_top_n=rerank_top_n, filters=filters, use_rerank=True, generate_answer=False
            )
        ]

    def _one(q: str) -> dict[str, Any]:
        res = hybrid_search_and_rerank(
            q, top_k=top_k, rerank_top_n=rerank_top_n, filters=filters, use_rerank=True, generate_answer=False
        )
        if not res.get("citations") and filters:
            res = hybrid_search_and_rerank(
                q, top_k=top_k, rerank_top_n=rerank_top_n, filters=None, use_rerank=True, generate_answer=False
            )
        return res

    with ThreadPoolExecutor(max_workers=len(clean_qs)) as pool:
        return list(pool.map(_one, clean_qs))
