"""初始化知识库脚本：将 AutoMind/data/documents/ 下全部真实文档加载、清洗、切分并向量化至独立 ChromaDB。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import settings
from backend.database.db import init_db
from backend.rag.indexer import get_vector_count, register_document, vectorize_document
from backend.rag.loader import SUPPORTED_EXTENSIONS


def build_knowledge_base() -> None:
    settings.ensure_dirs()
    init_db()

    files = sorted(
        p for p in settings.documents_dir.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    print(f"Found {len(files)} knowledge base files in {settings.documents_dir}")

    for fp in files:
        rec = register_document(
            fp,
            source=fp.name,
            chunk_size=settings.default_chunk_size,
            chunk_overlap=settings.default_chunk_overlap,
            split_strategy="table_aware",
            allow_duplicate=False,
        )
        if rec.get("duplicate") and rec.get("status") == "indexed":
            print(f"[SKIP] {fp.name} already indexed ({rec['chunk_count']} chunks)")
            continue
        done = vectorize_document(rec["doc_id"])
        print(
            f"[INDEXED] {fp.name} | doc_id={done['doc_id']} | pages={done['page_count']} | chunks={done['chunk_count']}"
        )

    print(f"TOTAL_CHROMA_VECTORS={get_vector_count()}")


if __name__ == "__main__":
    build_knowledge_base()
