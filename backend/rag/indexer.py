"""3.4–3.5 文档向量化、进度管理、重复检测与 ChromaDB 本地持久化模块。"""

from __future__ import annotations

import hashlib
import json
import threading
import uuid
from pathlib import Path
from typing import Any

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings

from backend.config import settings
from backend.database.db import db_session
from backend.rag.cleaner import CleaningResult, clean_pages
from backend.rag.loader import load_document
from backend.rag.splitter import TextChunk, split_cleaned_pages

_INDEX_LOCK = threading.Lock()
_EMBEDDINGS: OpenAIEmbeddings | None = None
_VECTOR_STORE: Chroma | None = None


def get_embeddings() -> OpenAIEmbeddings:
    global _EMBEDDINGS
    if _EMBEDDINGS is None:
        _EMBEDDINGS = OpenAIEmbeddings(
            base_url=settings.base_url,
            api_key=settings.api_key or ("ollama" if settings.is_local_provider else ""),
            model=settings.embedding_model,
            check_embedding_ctx_length=False,
        )
    return _EMBEDDINGS


def get_vector_store() -> Chroma:
    global _VECTOR_STORE
    if _VECTOR_STORE is None:
        settings.vector_dir.mkdir(parents=True, exist_ok=True)
        _VECTOR_STORE = Chroma(
            collection_name=settings.chroma_collection,
            embedding_function=get_embeddings(),
            persist_directory=str(settings.vector_dir),
            collection_metadata={"hnsw:space": "cosine"},
        )
    return _VECTOR_STORE


def reset_vector_store_handle() -> None:
    """用于测试、服务重载或运行时切换模型配置，释放 Embedding 与 Chroma 句柄后重新挂载。"""
    global _VECTOR_STORE, _EMBEDDINGS
    _VECTOR_STORE = None
    _EMBEDDINGS = None


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def register_document(
    file_path: Path,
    *,
    source: str | None = None,
    explicit_meta: dict[str, Any] | None = None,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
    split_strategy: str = "table_aware",
    allow_duplicate: bool = False,
) -> dict[str, Any]:
    """加载并清洗文档，登记至 SQLite（自动执行 SHA-256 重复检测），返回文档记录。"""
    explicit_meta = explicit_meta or {}
    file_hash = compute_sha256(file_path)

    if not allow_duplicate:
        with db_session() as conn:
            existing = conn.execute(
                "SELECT * FROM documents WHERE file_hash = ?", (file_hash,)
            ).fetchone()
            if existing:
                rec = dict(existing)
                rec["duplicate"] = True
                return rec

    file_type, raw_pages = load_document(file_path)
    raw_preview = "\n\n".join(
        f"--- 第 {p.page} 页 ---\n{p.text[:900]}" for p in raw_pages[:3]
    )[:3000]

    clean_res: CleaningResult = clean_pages(raw_pages, file_path.name, explicit_meta)
    cleaned_preview = "\n\n".join(
        f"--- 第 {p.page} 页 ---\n{p.text[:900]}" for p in clean_res.pages[:3]
    )[:3000]

    c_size = int(chunk_size or settings.default_chunk_size)
    c_overlap = int(chunk_overlap if chunk_overlap is not None else settings.default_chunk_overlap)
    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    source_label = source or file_path.name
    inferred = clean_res.inferred_meta

    chunks = split_cleaned_pages(
        clean_res.pages,
        doc_id=doc_id,
        source=source_label,
        doc_meta={**inferred, "vehicle_id": explicit_meta.get("vehicle_id")},
        chunk_size=c_size,
        chunk_overlap=c_overlap,
        split_strategy=split_strategy,
    )

    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO documents (
                doc_id, filename, file_path, file_type, file_size_bytes, file_hash,
                vehicle_id, brand, model, year, trim, category, source,
                status, progress, error_message, page_count, chunk_count,
                chunk_size, chunk_overlap, split_strategy,
                raw_preview, cleaned_preview, cleaning_stats_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                doc_id,
                file_path.name,
                str(file_path),
                file_type,
                file_path.stat().st_size,
                file_hash,
                explicit_meta.get("vehicle_id"),
                inferred.get("brand"),
                inferred.get("model"),
                inferred.get("year"),
                inferred.get("trim"),
                inferred.get("category") or "综合资料",
                source_label,
                "chunked",
                15,
                None,
                len(clean_res.pages),
                len(chunks),
                c_size,
                c_overlap,
                split_strategy,
                raw_preview,
                cleaned_preview,
                json.dumps(clean_res.stats, ensure_ascii=False),
            ),
        )
        _save_chunks_in_tx(conn, doc_id, chunks)

    rec = get_document_record(doc_id)
    assert rec is not None
    rec["duplicate"] = False
    return rec


def _save_chunks_in_tx(conn, doc_id: str, chunks: list[TextChunk]) -> None:
    conn.execute("DELETE FROM document_chunks WHERE doc_id = ?", (doc_id,))
    conn.executemany(
        """
        INSERT INTO document_chunks (chunk_id, doc_id, chunk_index, page, content, char_count, metadata_json)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                c.chunk_id,
                doc_id,
                c.chunk_index,
                c.page,
                c.content,
                len(c.content),
                json.dumps(c.metadata, ensure_ascii=False),
            )
            for c in chunks
        ],
    )


def get_document_record(doc_id: str) -> dict[str, Any] | None:
    with db_session() as conn:
        row = conn.execute("SELECT * FROM documents WHERE doc_id = ?", (doc_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        d["cleaning_stats"] = json.loads(d.get("cleaning_stats_json") or "{}")
    except Exception:
        d["cleaning_stats"] = {}
    return d


def preview_chunking(
    doc_id: str,
    chunk_size: int = 500,
    chunk_overlap: int = 80,
    split_strategy: str = "table_aware",
    apply_changes: bool = False,
) -> dict[str, Any]:
    """按前端自定义参数实时预览文档切分结果；apply_changes=True 时落库保存待向量化。"""
    rec = get_document_record(doc_id)
    if not rec:
        raise ValueError(f"文档不存在: {doc_id}")
    file_path = Path(rec["file_path"])
    if not file_path.exists():
        raise FileNotFoundError(f"原始文件已丢失: {file_path}")

    _, raw_pages = load_document(file_path)
    explicit_meta = {
        "brand": rec.get("brand"),
        "model": rec.get("model"),
        "year": rec.get("year"),
        "trim": rec.get("trim"),
        "category": rec.get("category"),
        "vehicle_id": rec.get("vehicle_id"),
    }
    clean_res = clean_pages(raw_pages, file_path.name, explicit_meta)
    chunks = split_cleaned_pages(
        clean_res.pages,
        doc_id=doc_id,
        source=rec["source"],
        doc_meta={**clean_res.inferred_meta, **explicit_meta},
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        split_strategy=split_strategy,
    )

    if apply_changes:
        with db_session() as conn:
            _save_chunks_in_tx(conn, doc_id, chunks)
            conn.execute(
                """
                UPDATE documents
                SET chunk_size = ?, chunk_overlap = ?, split_strategy = ?,
                    chunk_count = ?, status = 'chunked', progress = 15,
                    error_message = NULL, updated_at = datetime('now', 'localtime')
                WHERE doc_id = ?
                """,
                (chunk_size, chunk_overlap, split_strategy, len(chunks), doc_id),
            )

    return {
        "doc_id": doc_id,
        "filename": rec["filename"],
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
        "split_strategy": split_strategy,
        "total_chunks": len(chunks),
        "cleaning_stats": clean_res.stats,
        "chunks": [
            {
                "chunk_id": c.chunk_id,
                "chunk_index": c.chunk_index,
                "page": c.page,
                "char_count": len(c.content),
                "content": c.content,
                "metadata": c.metadata,
            }
            for c in chunks[:80]
        ],
    }


def _update_doc_status(
    doc_id: str,
    status: str,
    progress: int,
    error_message: str | None = None,
) -> None:
    with db_session() as conn:
        conn.execute(
            """
            UPDATE documents
            SET status = ?, progress = ?, error_message = ?, updated_at = datetime('now', 'localtime')
            WHERE doc_id = ?
            """,
            (status, progress, error_message, doc_id),
        )


def vectorize_document(doc_id: str, batch_size: int = 16) -> dict[str, Any]:
    """将文档分块调用真实 Embedding 模型向量化并持久化到 ChromaDB（增量覆盖同 doc_id 片段）。"""
    from backend.rag.retriever import invalidate_bm25_cache

    rec = get_document_record(doc_id)
    if not rec:
        raise ValueError(f"文档不存在: {doc_id}")

    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM document_chunks WHERE doc_id = ? ORDER BY chunk_index ASC",
            (doc_id,),
        ).fetchall()

    if not rows:
        _update_doc_status(doc_id, "failed", 0, "文档无有效切分片段，无法向量化")
        raise ValueError("文档无有效切分片段")

    _update_doc_status(doc_id, "indexing", 20, None)

    try:
        with _INDEX_LOCK:
            vs = get_vector_store()
            # 增量更新前先清除该文档旧向量，避免重复片段
            try:
                existing_ids = vs.get(where={"document_id": doc_id}).get("ids", [])
                if existing_ids:
                    vs.delete(ids=existing_ids)
            except Exception:
                pass

            total = len(rows)
            docs_all: list[Document] = []
            ids_all: list[str] = []
            for r in rows:
                meta = json.loads(r["metadata_json"])
                # Chroma metadata 仅接受 str/int/float/bool
                clean_meta = {
                    k: (v if isinstance(v, (str, int, float, bool)) else str(v or ""))
                    for k, v in meta.items()
                }
                docs_all.append(Document(page_content=r["content"], metadata=clean_meta))
                ids_all.append(r["chunk_id"])

            for start in range(0, total, batch_size):
                end = min(start + batch_size, total)
                vs.add_documents(documents=docs_all[start:end], ids=ids_all[start:end])
                pct = 20 + int((end / total) * 75)
                _update_doc_status(doc_id, "indexing", min(pct, 95), None)

        invalidate_bm25_cache()
        _update_doc_status(doc_id, "indexed", 100, None)
        return get_document_record(doc_id) or {"doc_id": doc_id, "status": "indexed"}
    except Exception as exc:
        _update_doc_status(doc_id, "failed", 0, f"向量化失败: {exc}")
        raise


def vectorize_document_async(doc_id: str) -> None:
    """后台线程启动向量化，前端通过轮询实时查看进度。"""
    def _runner():
        try:
            vectorize_document(doc_id)
        except Exception:
            pass

    t = threading.Thread(target=_runner, daemon=True)
    t.start()


def delete_document(doc_id: str) -> bool:
    """同步删除 SQLite 记录、分块、ChromaDB 向量与 BM25 缓存。"""
    from backend.rag.retriever import invalidate_bm25_cache

    rec = get_document_record(doc_id)
    if not rec:
        return False

    with _INDEX_LOCK:
        try:
            vs = get_vector_store()
            existing_ids = vs.get(where={"document_id": doc_id}).get("ids", [])
            if existing_ids:
                vs.delete(ids=existing_ids)
        except Exception:
            pass

    with db_session() as conn:
        conn.execute("DELETE FROM document_chunks WHERE doc_id = ?", (doc_id,))
        conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))

    invalidate_bm25_cache()
    return True


def get_vector_count() -> int:
    try:
        vs = get_vector_store()
        return vs._collection.count()
    except Exception:
        return 0
