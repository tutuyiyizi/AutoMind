"""3.2 文档清洗与汽车元信息提取模块。

针对汽车技术资料特点执行清洗：
- 繁体转简体（OpenCC t2s）
- 清除不可见控制字符与噪声符号
- 跨页重复页眉页脚检测与剔除
- 清理多余空格与空行，同时完整保留 Markdown 表格结构
- 统一汽车常用技术单位（kW / kWh / km / L/100km / mm / N·m）
- 自动提取品牌、车型、年款、具体配置版本与文档分类
- 保留原始页码与来源信息
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

from opencc import OpenCC

from backend.rag.loader import RawPage

_CONVERTER = OpenCC("t2s")

KNOWN_BRANDS = [
    "比亚迪", "吉利", "奇瑞", "长安", "长城", "哈弗", "深蓝", "腾势",
    "小鹏", "理想", "蔚来", "小米", "特斯拉",
    "大众", "丰田", "本田", "日产", "奥迪", "宝马", "奔驰",
]

BRAND_ALIAS = {
    "哈弗": "长城",
    "深蓝": "长安",
    "腾势": "比亚迪",
}

KNOWN_MODELS = [
    "秦PLUS DM-i", "海豹06 DM-i", "宋PLUS DM-i", "宋Pro DM-i", "元PLUS", "海豚", "腾势D9 DM-i",
    "银河E5", "星越L", "风云T9", "深蓝S07", "哈弗猛龙",
    "MONA M03", "G6", "L6", "ET5T", "SU7", "Model 3", "Model Y",
    "朗逸", "帕萨特", "ID.4 CROZZ", "凯美瑞", "RAV4荣放", "赛那SIENNA",
    "CR-V", "轩逸", "3系", "C级", "A4L",
]

UNIT_REPLACEMENTS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"(?i)(\d+(?:\.\d+)?)\s*kwh"), r"\1kWh"),
    (re.compile(r"(?i)(\d+(?:\.\d+)?)\s*kw(?![a-z])"), r"\1kW"),
    (re.compile(r"(?i)(\d+(?:\.\d+)?)\s*km(?![a-z/])"), r"\1km"),
    (re.compile(r"(?i)(\d+(?:\.\d+)?)\s*l\s*/\s*100\s*km"), r"\1L/100km"),
    (re.compile(r"(?i)(\d+(?:\.\d+)?)\s*kwh\s*/\s*100\s*km"), r"\1kWh/100km"),
    (re.compile(r"(?i)(\d+(?:\.\d+)?)\s*mm(?![a-z])"), r"\1mm"),
    (re.compile(r"(?i)(\d+(?:\.\d+)?)\s*n[\.\*·]?\s*m"), r"\1N·m"),
]

PAGE_FOOTER_RE = re.compile(
    r"^\s*(?:第\s*\d+\s*页(?:\s*/\s*共\s*\d+\s*页)?|Page\s*\d+(?:\s*of\s*\d+)?|AutoMind\s*汽车技术资料库\s*·\s*第\s*\d+\s*页)\s*$",
    re.IGNORECASE,
)


@dataclass
class CleanedPage:
    page: int
    text: str
    brand: str | None
    model: str | None
    year: int | None
    trim: str | None


@dataclass
class CleaningResult:
    pages: list[CleanedPage]
    inferred_meta: dict[str, Any]
    stats: dict[str, Any]


def normalize_units(text: str) -> tuple[str, int]:
    count = 0
    for pattern, repl in UNIT_REPLACEMENTS:
        text, n = pattern.subn(repl, text)
        count += n
    return text, count


def extract_auto_metadata(filename: str, text: str) -> dict[str, Any]:
    sample = f"{filename}\n{text[:2500]}"
    brand = None
    for b in KNOWN_BRANDS:
        if b in sample:
            brand = BRAND_ALIAS.get(b, b)
            break

    model = None
    for m in KNOWN_MODELS:
        if m.lower() in sample.lower():
            model = m
            break

    years = [int(y) for y in re.findall(r"(202[0-7])\s*款?", sample)]
    year = max(years) if years else None

    trim_match = re.search(
        r"(\d{2,3}\s*(?:KM|km)\s*[\u4e00-\u9fa5A-Za-z\+]{2,8}|(?:Pro|Max|Plus|标准版|尊荣型|豪华型|领先型|超越型|探索\+版|启航版|舒适型|尊贵型|运动轿车|精英版))",
        sample,
    )
    trim = trim_match.group(1).strip() if trim_match else None

    category = "综合资料"
    if any(k in sample for k in ("充电", "快充", "慢充", "充电桩", "补能")):
        category = "充电资料"
    if any(k in sample for k in ("保养", "机油", "首保", "用车成本", "持有成本")):
        category = "保养资料"
    if any(k in sample for k in ("配置对比", "参数总表", "配置表")):
        category = "配置表"
    if any(k in sample for k in ("说明书", "用户技术手册", "用户手册")):
        category = "说明书"
    elif any(k in sample for k in ("白皮书", "技术手册", "技术资料")):
        category = "技术手册"

    return {
        "brand": brand,
        "model": model,
        "year": year,
        "trim": trim,
        "category": category,
    }


def _detect_repeated_headers_footers(pages: list[RawPage]) -> set[str]:
    """多页文档中若某首行/末行在 >=50% 页面重复出现，识别为页眉/页脚。"""
    if len(pages) < 3:
        return set()
    edge_counter: Counter[str] = Counter()
    for p in pages:
        lines = [ln.strip() for ln in p.text.splitlines() if ln.strip()]
        if not lines:
            continue
        candidates = set(lines[:2] + lines[-2:])
        for c in candidates:
            if len(c) <= 80 and not c.startswith("|"):
                edge_counter[c] += 1
    threshold = max(2, int(len(pages) * 0.5))
    return {line for line, cnt in edge_counter.items() if cnt >= threshold}


def clean_pages(
    pages: list[RawPage],
    filename: str,
    explicit_meta: dict[str, Any] | None = None,
) -> CleaningResult:
    explicit_meta = explicit_meta or {}
    repeated_edges = _detect_repeated_headers_footers(pages)

    raw_chars = 0
    cleaned_chars = 0
    removed_headers = 0
    unit_normalizations = 0

    cleaned_pages: list[CleanedPage] = []
    full_sample_parts: list[str] = []

    for p in pages:
        raw_text = p.text or ""
        raw_chars += len(raw_text)

        # 1. 移除不可见控制字符（保留换行与制表符）
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufeff\u200b-\u200d]", "", raw_text)
        # 2. 繁转简
        text = _CONVERTER.convert(text)

        out_lines: list[str] = []
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                if out_lines and out_lines[-1] != "":
                    out_lines.append("")
                continue
            if line in repeated_edges or PAGE_FOOTER_RE.match(line):
                removed_headers += 1
                continue
            # 保留 Markdown 表格行结构
            if line.startswith("|") and line.endswith("|"):
                out_lines.append(re.sub(r"[ \t]{2,}", " ", line))
            else:
                out_lines.append(re.sub(r"[ \t]{2,}", " ", line))

        joined = "\n".join(out_lines).strip()
        joined, n_units = normalize_units(joined)
        unit_normalizations += n_units
        cleaned_chars += len(joined)

        page_meta = extract_auto_metadata(filename, joined)
        cleaned_pages.append(
            CleanedPage(
                page=p.page,
                text=joined,
                brand=explicit_meta.get("brand") or page_meta["brand"],
                model=explicit_meta.get("model") or page_meta["model"],
                year=explicit_meta.get("year") or page_meta["year"],
                trim=explicit_meta.get("trim") or page_meta["trim"],
            )
        )
        if len(full_sample_parts) < 3:
            full_sample_parts.append(joined[:1000])

    doc_inferred = extract_auto_metadata(filename, "\n".join(full_sample_parts))
    for k in ("brand", "model", "year", "trim", "category"):
        if explicit_meta.get(k):
            doc_inferred[k] = explicit_meta[k]

    stats = {
        "page_count": len(cleaned_pages),
        "raw_chars": raw_chars,
        "cleaned_chars": cleaned_chars,
        "removed_header_footer_lines": removed_headers,
        "unit_normalizations": unit_normalizations,
        "detected_repeated_edges": sorted(repeated_edges)[:5],
    }
    return CleaningResult(pages=cleaned_pages, inferred_meta=doc_inferred, stats=stats)
