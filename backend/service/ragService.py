"""RAG 统一服务层（ragService）：对外封装文档加载、清洗、表格感知切分、向量化入库、混合检索+Rerank 重排与消融评测。"""

from __future__ import annotations

from backend.rag.cleaner import clean_pages, extract_auto_metadata, normalize_units
from backend.rag.eval_benchmark import BENCHMARK_CASES, run_rag_ablation_benchmark
from backend.rag.indexer import (
    delete_document,
    get_document_record,
    get_vector_count,
    preview_chunking,
    register_document,
    vectorize_document,
    vectorize_document_async,
)
from backend.rag.loader import SUPPORTED_EXTENSIONS, load_document
from backend.rag.retriever import (
    assemble_context,
    batch_hybrid_search_and_rerank,
    hybrid_search_and_rerank,
    invalidate_bm25_cache,
    preprocess_query,
)
from backend.rag.splitter import split_cleaned_pages

__all__ = [
    "BENCHMARK_CASES",
    "SUPPORTED_EXTENSIONS",
    "assemble_context",
    "batch_hybrid_search_and_rerank",
    "clean_pages",
    "extract_auto_metadata",
    "normalize_units",
    "delete_document",
    "get_document_record",
    "get_vector_count",
    "hybrid_search_and_rerank",
    "invalidate_bm25_cache",
    "load_document",
    "preprocess_query",
    "preview_chunking",
    "register_document",
    "run_rag_ablation_benchmark",
    "split_cleaned_pages",
    "vectorize_document",
    "vectorize_document_async",
]
