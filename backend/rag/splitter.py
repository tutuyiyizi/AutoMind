"""3.3 文档切分模块（支持表格感知切分与多种可配置策略）。

支持前端配置参数：
- chunk_size: 片段目标长度（默认 500）
- chunk_overlap: 片段重叠长度（默认 80）
- split_strategy: table_aware | recursive | markdown_header | sentence

核心特性：table_aware 模式自动识别 Markdown 表格区块；当表格超出 chunk_size 时按行切分，
并在每个子片段顶部自动保留表头与章节标题，确保汽车配置表中的车型与参数关系不被割裂。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from langchain_text_splitters import RecursiveCharacterTextSplitter

from backend.rag.cleaner import CleanedPage


@dataclass
class TextChunk:
    chunk_id: str
    chunk_index: int
    page: int
    content: str
    metadata: dict[str, Any]


def _split_markdown_table_block(
    table_lines: list[str],
    context_heading: str,
    chunk_size: int,
) -> list[str]:
    if len(table_lines) <= 2:
        return ["\n".join(table_lines)]

    header = table_lines[:2]
    body_rows = table_lines[2:]
    prefix = f"{context_heading}\n" if context_heading else ""
    header_block = prefix + "\n".join(header)

    chunks: list[str] = []
    current_rows: list[str] = []
    current_len = len(header_block)

    for row in body_rows:
        if current_rows and current_len + len(row) + 1 > max(chunk_size, 260):
            chunks.append(header_block + "\n" + "\n".join(current_rows))
            current_rows = [row]
            current_len = len(header_block) + len(row) + 1
        else:
            current_rows.append(row)
            current_len += len(row) + 1

    if current_rows:
        chunks.append(header_block + "\n" + "\n".join(current_rows))
    return chunks


def _table_aware_split_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    lines = text.splitlines()
    blocks: list[tuple[str, str, str]] = []  # (kind: 'table'|'text', heading, body)
    current_heading = ""
    buf: list[str] = []
    in_table = False

    def flush():
        nonlocal buf
        if not buf:
            return
        kind = "table" if in_table else "text"
        blocks.append((kind, current_heading, "\n".join(buf).strip()))
        buf = []

    for line in lines:
        stripped = line.strip()
        is_tbl = stripped.startswith("|") and stripped.endswith("|")
        if not is_tbl and (stripped.startswith("#") or re.match(r"^(?:[一二三四五六七八九十]+、|\d+\.\s)", stripped)):
            flush()
            in_table = False
            current_heading = stripped
            buf.append(line)
            continue
        if is_tbl != in_table:
            flush()
            in_table = is_tbl
        buf.append(line)
    flush()

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=min(chunk_overlap, max(0, chunk_size // 3)),
        separators=["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""],
        keep_separator="end",
    )

    output: list[str] = []
    for kind, heading, body in blocks:
        if not body:
            continue
        if kind == "table":
            tbl_lines = [l.strip() for l in body.splitlines() if l.strip()]
            output.extend(_split_markdown_table_block(tbl_lines, heading, chunk_size))
        else:
            if len(body) <= chunk_size:
                output.append(body)
            else:
                parts = text_splitter.split_text(body)
                for p in parts:
                    if heading and heading not in p and len(heading) < 80:
                        output.append(f"{heading}\n{p}")
                    else:
                        output.append(p)
    return [c.strip() for c in output if c and c.strip()]


def _split_single_page(text: str, chunk_size: int, chunk_overlap: int, strategy: str) -> list[str]:
    if not text.strip():
        return []
    safe_overlap = max(0, min(chunk_overlap, chunk_size // 2))
    if strategy == "table_aware":
        return _table_aware_split_text(text, chunk_size, safe_overlap)
    if strategy == "sentence":
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=safe_overlap,
            separators=["。", "！", "？", "\n\n", "\n", "；"],
            keep_separator="end",
        )
        return [c.strip() for c in splitter.split_text(text) if c.strip()]
    if strategy == "markdown_header":
        sections = re.split(r"(?m)(?=^#{1,3}\s+)", text)
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=safe_overlap,
            separators=["\n\n", "\n", "。", "；", " "],
        )
        res: list[str] = []
        for sec in sections:
            sec = sec.strip()
            if not sec:
                continue
            if len(sec) <= chunk_size:
                res.append(sec)
            else:
                res.extend([c.strip() for c in splitter.split_text(sec) if c.strip()])
        return res
    # recursive default
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=safe_overlap,
        separators=["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""],
    )
    return [c.strip() for c in splitter.split_text(text) if c.strip()]


def split_cleaned_pages(
    pages: list[CleanedPage],
    doc_id: str,
    source: str,
    doc_meta: dict[str, Any],
    chunk_size: int = 500,
    chunk_overlap: int = 80,
    split_strategy: str = "table_aware",
) -> list[TextChunk]:
    chunks: list[TextChunk] = []
    idx = 0
    for p in pages:
        pieces = _split_single_page(p.text, chunk_size, chunk_overlap, split_strategy)
        for piece in pieces:
            chunk_id = f"{doc_id}_c{idx:04d}"
            meta = {
                "document_id": doc_id,
                "chunk_id": chunk_id,
                "vehicle_id": doc_meta.get("vehicle_id") or "",
                "brand": p.brand or doc_meta.get("brand") or "",
                "model": p.model or doc_meta.get("model") or "",
                "year": int(p.year or doc_meta.get("year") or 0),
                "trim": p.trim or doc_meta.get("trim") or "",
                "source": source,
                "page": int(p.page),
                "category": doc_meta.get("category") or "综合资料",
            }
            chunks.append(
                TextChunk(
                    chunk_id=chunk_id,
                    chunk_index=idx,
                    page=int(p.page),
                    content=piece,
                    metadata=meta,
                )
            )
            idx += 1
    return chunks
