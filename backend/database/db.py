"""SQLite 数据库连接与基础操作封装。"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from backend.config import settings

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    target = db_path or settings.db_path
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with db_session(db_path) as conn:
        conn.executescript(schema_sql)
        cols = {r[1] for r in conn.execute("PRAGMA table_info(vehicles)").fetchall()}
        if "gallery_json" not in cols:
            conn.execute("ALTER TABLE vehicles ADD COLUMN gallery_json TEXT DEFAULT '[]'")


def parse_vehicle_row(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    """将数据库记录转换为带反序列化配置列表的车型字典。"""
    item = dict(row)
    for key in ("highlights_json", "comfort_features_json", "adas_features_json", "pros_json", "cons_json"):
        short_key = key.replace("_json", "")
        raw = item.get(key)
        try:
            item[short_key] = json.loads(raw) if raw else []
        except (TypeError, ValueError):
            item[short_key] = []
    item["fast_charge_supported"] = bool(item.get("fast_charge_supported"))
    item["is_test_data"] = bool(item.get("is_test_data"))

    # 解析多角度/多配色图库；若为空则自动回退到主图
    raw_gallery = item.get("gallery_json")
    try:
        gallery = json.loads(raw_gallery) if raw_gallery else []
    except (TypeError, ValueError):
        gallery = []
    if not isinstance(gallery, list) or not gallery:
        if item.get("image_url"):
            gallery = [
                {
                    "url": item["image_url"],
                    "label": "主图 · 外观实拍",
                    "attribution": item.get("image_attribution") or "AutoMind 核验实拍图",
                }
            ]
        else:
            gallery = []
    item["gallery"] = gallery
    return item
