"""知识库管理中心与 RAG 检索实验室接口路由。"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from backend.config import settings
from backend.database.db import db_session
from backend.service.ragService import (
    SUPPORTED_EXTENSIONS,
    delete_document,
    get_document_record,
    hybrid_search_and_rerank,
    preview_chunking,
    register_document,
    run_rag_ablation_benchmark,
    vectorize_document,
    vectorize_document_async,
)
from backend.tools.car_tools import fetch_kb_status

router = APIRouter(tags=["知识库管理与 RAG 检索实验室"])


@router.get("/api/knowledge/status", summary="获取知识库与双数据库实时状态")
def kb_status():
    return {"code": 200, "msg": "ok", "data": fetch_kb_status()}


@router.get("/api/knowledge/documents", summary="获取知识库文档列表")
def list_documents():
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT doc_id, filename, file_type, file_size_bytes, vehicle_id, brand, model,
                   year, trim, category, source, status, progress, error_message,
                   page_count, chunk_count, chunk_size, chunk_overlap, split_strategy,
                   cleaning_stats_json, created_at, updated_at
            FROM documents
            ORDER BY updated_at DESC
            """
        ).fetchall()
    items = []
    for r in rows:
        d = dict(r)
        try:
            d["cleaning_stats"] = json.loads(d.pop("cleaning_stats_json") or "{}")
        except Exception:
            d["cleaning_stats"] = {}
        items.append(d)
    return {"code": 200, "msg": "ok", "data": items}


@router.get("/api/knowledge/documents/{doc_id}/preview", summary="预览文档原文、清洗结果与当前分块")
def document_preview(doc_id: str):
    rec = get_document_record(doc_id)
    if not rec:
        raise HTTPException(status_code=404, detail="文档不存在")
    with db_session() as conn:
        chunks = [
            {
                "chunk_id": r["chunk_id"],
                "chunk_index": r["chunk_index"],
                "page": r["page"],
                "char_count": r["char_count"],
                "content": r["content"],
                "metadata": json.loads(r["metadata_json"]),
            }
            for r in conn.execute(
                "SELECT * FROM document_chunks WHERE doc_id = ? ORDER BY chunk_index ASC LIMIT 100",
                (doc_id,),
            ).fetchall()
        ]
    return {
        "code": 200,
        "msg": "ok",
        "data": {
            "document": rec,
            "raw_preview": rec.get("raw_preview") or "",
            "cleaned_preview": rec.get("cleaned_preview") or "",
            "cleaning_stats": rec.get("cleaning_stats") or {},
            "chunks": chunks,
        },
    }


class ChunkPreviewRequest(BaseModel):
    chunk_size: int = Field(default=500, ge=100, le=2000)
    chunk_overlap: int = Field(default=80, ge=0, le=500)
    split_strategy: str = Field(default="table_aware")
    apply_changes: bool = False


@router.post("/api/knowledge/documents/{doc_id}/chunk-preview", summary="自定义参数预览或应用文档切分")
def document_chunk_preview(doc_id: str, req: ChunkPreviewRequest):
    try:
        res = preview_chunking(
            doc_id=doc_id,
            chunk_size=req.chunk_size,
            chunk_overlap=req.chunk_overlap,
            split_strategy=req.split_strategy,
            apply_changes=req.apply_changes,
        )
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"code": 200, "msg": "ok", "data": res}


@router.post("/api/knowledge/upload", summary="上传汽车资料文档（支持 PDF/MD/TXT/CSV/XLSX/SQLite）")
async def upload_document(
    file: UploadFile = File(...),
    source: Optional[str] = Form(default=None),
    brand: Optional[str] = Form(default=None),
    model: Optional[str] = Form(default=None),
    year: Optional[int] = Form(default=None),
    trim: Optional[str] = Form(default=None),
    category: Optional[str] = Form(default=None),
    vehicle_id: Optional[str] = Form(default=None),
    chunk_size: int = Form(default=500),
    chunk_overlap: int = Form(default=80),
    split_strategy: str = Form(default="table_aware"),
    auto_index: bool = Form(default=True),
    sync_index: bool = Form(default=False),
):
    filename = Path(file.filename or "uploaded.txt").name
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式 {ext}，支持：{', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        )

    settings.documents_dir.mkdir(parents=True, exist_ok=True)
    target = settings.documents_dir / filename
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="上传文件为空")

    # 避免覆写同名但不同内容的既有文件
    if target.exists():
        import hashlib
        if hashlib.sha256(target.read_bytes()).hexdigest() != hashlib.sha256(content).hexdigest():
            stem = target.stem
            target = settings.documents_dir / f"{stem}_{hashlib.md5(content).hexdigest()[:6]}{ext}"

    target.write_bytes(content)

    explicit_meta = {
        k: v
        for k, v in {
            "brand": brand,
            "model": model,
            "year": year,
            "trim": trim,
            "category": category,
            "vehicle_id": vehicle_id,
        }.items()
        if v not in (None, "")
    }

    try:
        rec = register_document(
            target,
            source=source or filename,
            explicit_meta=explicit_meta,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            split_strategy=split_strategy,
            allow_duplicate=False,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"文档解析或清洗失败：{e}")

    if rec.get("duplicate"):
        return {
            "code": 200,
            "msg": "检测到相同内容文档已存在（SHA-256 去重）",
            "data": rec,
        }

    if auto_index:
        if sync_index:
            rec = vectorize_document(rec["doc_id"])
        else:
            vectorize_document_async(rec["doc_id"])

    return {"code": 200, "msg": "ok", "data": rec}


class IndexRequest(BaseModel):
    doc_id: Optional[str] = Field(default=None, description="指定文档 ID；省略则对所有待向量化/失败文档执行增量更新")
    sync: bool = Field(default=False, description="是否同步等待向量化完成")


@router.post("/api/knowledge/index", summary="手动启动文档向量化或增量索引更新")
def trigger_index(req: IndexRequest):
    if req.doc_id:
        if not get_document_record(req.doc_id):
            raise HTTPException(status_code=404, detail="文档不存在")
        if req.sync:
            done = vectorize_document(req.doc_id)
            return {"code": 200, "msg": "indexed", "data": done}
        vectorize_document_async(req.doc_id)
        return {"code": 200, "msg": "向量化任务已启动", "data": {"doc_id": req.doc_id, "status": "indexing"}}

    with db_session() as conn:
        pending = [
            r[0]
            for r in conn.execute(
                "SELECT doc_id FROM documents WHERE status != 'indexed'"
            ).fetchall()
        ]
    for did in pending:
        if req.sync:
            vectorize_document(did)
        else:
            vectorize_document_async(did)
    return {
        "code": 200,
        "msg": f"已触发 {len(pending)} 份文档的向量化更新",
        "data": {"doc_ids": pending},
    }


@router.post("/api/knowledge/documents/{doc_id}/retry", summary="重试失败文档向量化")
def retry_document(doc_id: str, sync: bool = False):
    if not get_document_record(doc_id):
        raise HTTPException(status_code=404, detail="文档不存在")
    if sync:
        done = vectorize_document(doc_id)
        return {"code": 200, "msg": "reindexed", "data": done}
    vectorize_document_async(doc_id)
    return {"code": 200, "msg": "已启动重新向量化", "data": {"doc_id": doc_id, "status": "indexing"}}


@router.delete("/api/knowledge/documents/{doc_id}", summary="删除文档及其向量与分块")
def remove_document(doc_id: str):
    ok = delete_document(doc_id)
    if not ok:
        raise HTTPException(status_code=404, detail="文档不存在")
    return {"code": 200, "msg": "deleted", "data": {"doc_id": doc_id}}


@router.post("/api/knowledge/import-db", summary="外部汽车结构化数据导入（支持 CSV / JSON / SQLite）")
async def import_external_vehicles(file: UploadFile = File(...), is_test_data: bool = Form(default=False)):
    """支持从外部 CSV / JSON / SQLite 导入结构化汽车数据到 SQLite，严格校验字段并可选标记测试集隔离。"""
    import csv as _csv
    import io

    filename = Path(file.filename or "import.csv").name
    ext = Path(filename).suffix.lower()
    raw = await file.read()
    records: list[dict[str, Any]] = []

    if ext == ".json":
        data = json.loads(raw.decode("utf-8-sig"))
        records = data if isinstance(data, list) else data.get("vehicles", [])
    elif ext == ".csv":
        reader = _csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        records = list(reader)
    elif ext in (".db", ".sqlite"):
        tmp = settings.database_dir / f"_import_{filename}"
        tmp.write_bytes(raw)
        try:
            src_conn = sqlite3.connect(str(tmp))
            src_conn.row_factory = sqlite3.Row
            rows = src_conn.execute("SELECT * FROM vehicles").fetchall()
            records = [dict(r) for r in rows]
            src_conn.close()
        finally:
            if tmp.exists():
                tmp.unlink()
    else:
        raise HTTPException(status_code=400, detail="外部结构化导入仅支持 .csv / .json / .sqlite / .db")

    required_cols = {"vehicle_id", "brand", "series", "trim", "year", "msrp_wan", "powertrain_type", "body_type", "segment", "seats"}
    imported = 0
    skipped = 0

    with db_session() as conn:
        valid_cols = {r[1] for r in conn.execute("PRAGMA table_info(vehicles)").fetchall()}
        for rec in records:
            if not required_cols.issubset(rec.keys()) or not rec.get("vehicle_id"):
                skipped += 1
                continue
            item = {k: (v if v != "" else None) for k, v in rec.items() if k in valid_cols}
            item.setdefault("model_name", f"{item['brand']} {item['series']}")
            item.setdefault("price_type", "官方指导价")
            item.setdefault("source_url", f"外部导入:{filename}")
            item.setdefault("collected_at", "2026-12-17")
            item["is_test_data"] = 1 if is_test_data else int(item.get("is_test_data") or 0)

            cols = list(item.keys())
            sql = f"""
                INSERT INTO vehicles ({', '.join(cols)})
                VALUES ({', '.join(['?'] * len(cols))})
                ON CONFLICT(vehicle_id) DO UPDATE SET
                    {', '.join(f'{c}=excluded.{c}' for c in cols if c != 'vehicle_id')},
                    updated_at = datetime('now', 'localtime')
            """
            conn.execute(sql, [item[c] for c in cols])
            imported += 1

    return {
        "code": 200,
        "msg": f"导入完成：成功 {imported} 条，跳过 {skipped} 条",
        "data": {"imported": imported, "skipped": skipped, "is_test_data": is_test_data},
    }


class RagSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="待调试的检索问题")
    top_k: int = Field(default=10, ge=1, le=20, description="向量/BM25/混合检索 Top-K")
    rerank_top_n: int = Field(default=4, ge=1, le=10, description="Rerank 重排输出条数")
    alpha: float = Field(default=0.6, ge=0.0, le=1.0, description="混合检索向量权重（0=纯BM25，1=纯向量）")
    brand: Optional[str] = None
    year: Optional[int] = None
    category: Optional[str] = None
    use_rerank: bool = True
    generate_answer: bool = True


@router.post("/api/rag/search", summary="RAG 检索实验室：全阶段可视化调试接口")
def rag_lab_search(req: RagSearchRequest):
    filters = {}
    if req.brand:
        filters["brand"] = req.brand
    if req.year:
        filters["year"] = req.year
    if req.category:
        filters["category"] = req.category

    result = hybrid_search_and_rerank(
        query=req.query,
        top_k=req.top_k,
        rerank_top_n=req.rerank_top_n,
        alpha=req.alpha,
        filters=filters or None,
        use_rerank=req.use_rerank,
        generate_answer=req.generate_answer,
    )
    return {"code": 200, "msg": "ok", "data": result}


class RagEvalRequest(BaseModel):
    top_k: int = Field(default=5, ge=1, le=10, description="评测截断位置 K（Hit@1 / Hit@K / MRR@K）")
    alpha: float = Field(default=0.6, ge=0.0, le=1.0, description="混合检索向量权重")


@router.post("/api/rag/evaluate", summary="RAG 检索策略消融评测：纯向量 vs BM25 vs 混合 RRF vs 混合+Rerank")
def rag_lab_evaluate(req: RagEvalRequest):
    result = run_rag_ablation_benchmark(top_k=req.top_k, alpha=req.alpha)
    return {"code": 200, "msg": "ok", "data": result}
