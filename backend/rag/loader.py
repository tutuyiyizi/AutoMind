"""3.1 文档加载模块。

支持：PDF（含 PyMuPDF 表格提取与页码保留）、Markdown、TXT、CSV、Excel (.xlsx/.xls)、SQLite (.db/.sqlite)。
返回统一的 RawPage 列表，保留页码与来源信息，供清洗与切分模块使用。
"""

from __future__ import annotations

import csv
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
import pymupdf


@dataclass
class RawPage:
    page: int
    text: str
    tables_md: list[str] = field(default_factory=list)
    extra_meta: dict[str, Any] = field(default_factory=dict)


def _rows_to_markdown_table(rows: list[list[Any]]) -> str:
    cleaned = []
    for row in rows:
        if not row:
            continue
        cells = [str(c if c is not None else "").replace("\n", " ").replace("|", "\\|").strip() for c in row]
        if any(cells):
            cleaned.append(cells)
    if len(cleaned) < 2:
        return ""
    col_cnt = max(len(r) for r in cleaned)
    norm = [r + [""] * (col_cnt - len(r)) for r in cleaned]
    header = "| " + " | ".join(norm[0]) + " |"
    sep = "| " + " | ".join(["---"] * col_cnt) + " |"
    body = ["| " + " | ".join(r) + " |" for r in norm[1:]]
    return "\n".join([header, sep] + body)


def load_pdf(file_path: Path) -> list[RawPage]:
    pages: list[RawPage] = []
    with pymupdf.open(str(file_path)) as doc:
        for idx, page in enumerate(doc, start=1):
            text = page.get_text("text") or ""
            tables_md: list[str] = []
            try:
                tf = page.find_tables()
                for tbl in getattr(tf, "tables", []):
                    data = tbl.extract()
                    md = _rows_to_markdown_table(data)
                    if md:
                        tables_md.append(md)
            except Exception:
                pass
            combined = text.strip()
            if tables_md:
                combined = combined + "\n\n" + "\n\n".join(tables_md)
            pages.append(RawPage(page=idx, text=combined, tables_md=tables_md))
    return pages


def load_text_or_markdown(file_path: Path) -> list[RawPage]:
    content = ""
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            content = file_path.read_text(encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    return [RawPage(page=1, text=content)]


def load_csv(file_path: Path) -> list[RawPage]:
    rows: list[list[str]] = []
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            with file_path.open("r", encoding=enc, newline="") as f:
                rows = list(csv.reader(f))
            break
        except UnicodeDecodeError:
            continue
    if not rows:
        return [RawPage(page=1, text="")]
    header = rows[0]
    pages: list[RawPage] = []
    # 每 15 行分一逻辑页，同时保留完整 Markdown 表头，便于精准切分与引用
    batch_size = 15
    for start in range(1, max(2, len(rows)), batch_size):
        chunk_rows = [header] + rows[start : start + batch_size]
        md_tbl = _rows_to_markdown_table(chunk_rows)
        # 同时生成可读行摘要，提升语义检索召回
        row_lines = []
        for r in rows[start : start + batch_size]:
            pairs = [f"{h}: {val}" for h, val in zip(header, r) if str(val).strip()]
            if pairs:
                row_lines.append("；".join(pairs))
        text = f"配置表（{file_path.name}）：\n\n{md_tbl}\n\n" + "\n".join(row_lines)
        pages.append(RawPage(page=len(pages) + 1, text=text, tables_md=[md_tbl]))
    return pages


def load_excel(file_path: Path) -> list[RawPage]:
    xl = pd.ExcelFile(file_path)
    pages: list[RawPage] = []
    for sheet_idx, sheet_name in enumerate(xl.sheet_names, start=1):
        df = xl.parse(sheet_name).fillna("")
        if df.empty:
            continue
        header = [str(c) for c in df.columns.tolist()]
        rows = [[str(v) for v in row] for row in df.values.tolist()]
        batch_size = 15
        for start in range(0, len(rows), batch_size):
            batch = rows[start : start + batch_size]
            md_tbl = _rows_to_markdown_table([header] + batch)
            row_lines = [
                "；".join(f"{h}: {val}" for h, val in zip(header, r) if val.strip())
                for r in batch
            ]
            text = f"工作表《{sheet_name}》参数配置：\n\n{md_tbl}\n\n" + "\n".join(row_lines)
            pages.append(
                RawPage(
                    page=len(pages) + 1,
                    text=text,
                    tables_md=[md_tbl],
                    extra_meta={"sheet": sheet_name},
                )
            )
    return pages


def load_sqlite(file_path: Path) -> list[RawPage]:
    """加载外部 SQLite 数据库表内容作为可读文档页。"""
    pages: list[RawPage] = []
    conn = sqlite3.connect(str(file_path))
    try:
        tables = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        ]
        for tname in tables:
            cur = conn.execute(f'SELECT * FROM "{tname}" LIMIT 500')
            cols = [d[0] for d in cur.description]
            rows = [[str(v) if v is not None else "" for v in r] for r in cur.fetchall()]
            if not rows:
                continue
            for start in range(0, len(rows), 15):
                batch = rows[start : start + 15]
                md_tbl = _rows_to_markdown_table([cols] + batch)
                pages.append(
                    RawPage(
                        page=len(pages) + 1,
                        text=f"SQLite 数据表《{tname}》记录：\n\n{md_tbl}",
                        tables_md=[md_tbl],
                        extra_meta={"table": tname},
                    )
                )
    finally:
        conn.close()
    return pages


SUPPORTED_EXTENSIONS = {".pdf", ".md", ".markdown", ".txt", ".csv", ".xlsx", ".xls", ".db", ".sqlite"}


def load_document(file_path: Path) -> tuple[str, list[RawPage]]:
    """根据扩展名自动分发加载器，返回 (file_type, pages)。"""
    ext = file_path.suffix.lower()
    if ext == ".pdf":
        return "pdf", load_pdf(file_path)
    if ext in (".md", ".markdown"):
        return "md", load_text_or_markdown(file_path)
    if ext == ".txt":
        return "txt", load_text_or_markdown(file_path)
    if ext == ".csv":
        return "csv", load_csv(file_path)
    if ext in (".xlsx", ".xls"):
        return "xlsx", load_excel(file_path)
    if ext in (".db", ".sqlite"):
        return "sqlite", load_sqlite(file_path)
    raise ValueError(f"不支持的文件格式: {ext}，支持格式: {sorted(SUPPORTED_EXTENSIONS)}")
