"""从 Wikimedia Commons 与 Wikipedia 公开 API 获取合法 CC 协议实车图片并本地缓存。

改进特性：
1. 严格遵守 Wikimedia 限流策略（合规 User-Agent + 429/503 指数退避重试 + 礼貌请求间隔）。
2. 双通道检索：优先 Wikipedia 词条主图（en/zh `prop=pageimages`，画质与车型匹配度最高），
   其次 Wikimedia Commons 文件检索（过滤内饰/车标/竖图，自动挑选横向外观实拍图）。
3. 成功后自动清理旧 SVG 占位图并更新 SQLite `image_url` 与 `image_attribution`。
"""

from __future__ import annotations

import hashlib
import re
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import settings
from backend.database.db import db_session

SESSION = requests.Session()
SESSION.headers.update(
    {
        "User-Agent": "AutoMindCourseProject/1.0 (https://github.com/automind-academic; academic-demo@localhost) python-requests",
        "Accept": "application/json",
    }
)

# 每个车系精准对应的 (英文Wikipedia词条列表, 中文Wikipedia词条列表, Commons搜索词列表)
SERIES_SOURCES: dict[tuple[str, str], tuple[list[str], list[str], list[str]]] = {
    ("比亚迪", "秦PLUS DM-i"): (["BYD Qin"], ["比亚迪秦"], ["BYD Qin Plus DM-i", "BYD Qin Plus"]),
    ("比亚迪", "海豹06 DM-i"): (["BYD Seal 06 DM-i", "BYD Seal 06"], ["比亚迪海豹06 DM-i"], ["BYD Seal 06 DM-i", "BYD Seal 06", "BYD Seal 06 GT"]),
    ("比亚迪", "宋Pro DM-i"): (["BYD Song Pro"], ["比亚迪宋Pro"], ["BYD Song Pro DM-i", "BYD Song Pro"]),
    ("比亚迪", "宋PLUS DM-i"): (["BYD Song Plus"], ["比亚迪宋PLUS"], ["BYD Song Plus DM-i", "BYD Seal U"]),
    ("比亚迪", "元PLUS"): (["BYD Atto 3"], ["比亚迪元PLUS"], ["BYD Yuan Plus", "BYD Atto 3"]),
    ("比亚迪", "海豚"): (["BYD Dolphin"], ["比亚迪海豚"], ["BYD Dolphin"]),
    ("比亚迪", "腾势D9 DM-i"): (["Denza D9"], ["腾势D9"], ["Denza D9"]),
    ("吉利", "银河E5"): (["Geely Galaxy E5", "Geely EX5"], ["吉利银河E5"], ["Geely Galaxy E5", "Geely EX5"]),
    ("吉利", "星越L"): (["Geely Xingyue L", "Geely Monjaro"], ["吉利星越L"], ["Geely Xingyue L", "Geely Monjaro"]),
    ("吉利", "星越L 智擎"): (["Geely Xingyue L", "Geely Monjaro"], ["吉利星越L"], ["Geely Monjaro", "Geely Xingyue L"]),
    ("奇瑞", "风云T9"): (["Chery Fulwin T9", "Chery Tiggo 9"], ["奇瑞风云T9", "奇瑞瑞虎9"], ["Chery Fulwin T9", "Chery Tiggo 9"]),
    ("长安", "深蓝S07"): (["Deepal S07", "Deepal S7"], ["深蓝S07"], ["Deepal S07", "Deepal S7"]),
    ("长城", "哈弗猛龙"): (["Haval Raptor"], ["哈弗猛龙"], ["Haval Raptor", "Haval Menglong"]),
    ("小鹏", "MONA M03"): (["XPeng Mona M03"], ["小鹏MONA M03"], ["XPeng Mona M03", "Xpeng Mona M03"]),
    ("小鹏", "G6"): (["XPeng G6"], ["小鹏G6"], ["XPeng G6", "Xpeng G6"]),
    ("理想", "L6"): (["Li L6", "Li Auto L6"], ["理想L6"], ["Li Auto L6", "Li L6", "Li Xiang L6"]),
    ("蔚来", "ET5T"): (["Nio ET5"], ["蔚来ET5"], ["NIO ET5T", "NIO ET5 Touring", "Nio ET5"]),
    ("小米", "SU7"): (["Xiaomi SU7"], ["小米SU7"], ["Xiaomi SU7"]),
    ("特斯拉", "Model 3"): (["Tesla Model 3"], ["特斯拉Model 3"], ["Tesla Model 3 Highland", "Tesla Model 3 2024", "Tesla Model 3"]),
    ("特斯拉", "Model Y"): (["Tesla Model Y"], ["特斯拉Model Y"], ["Tesla Model Y"]),
    ("大众", "朗逸"): (["Volkswagen Lavida"], ["大众朗逸"], ["Volkswagen Lavida Plus", "Volkswagen Lavida"]),
    ("大众", "帕萨特"): (["Volkswagen Passat (NMS)", "Volkswagen Passat"], ["大众帕萨特"], ["Volkswagen Passat China", "Volkswagen Passat B8"]),
    ("大众", "ID.4 CROZZ"): (["Volkswagen ID.4"], ["大众ID.4"], ["Volkswagen ID.4 Crozz", "Volkswagen ID.4"]),
    ("丰田", "凯美瑞"): (["Toyota Camry (XV80)", "Toyota Camry"], ["丰田凯美瑞"], ["Toyota Camry XV80", "Toyota Camry 2024", "Toyota Camry XV70"]),
    ("丰田", "RAV4荣放"): (["Toyota RAV4"], ["丰田RAV4"], ["Toyota RAV4 XA50", "Toyota RAV4 Hybrid"]),
    ("丰田", "赛那SIENNA"): (["Toyota Sienna"], ["丰田Sienna"], ["Toyota Sienna XL40", "Toyota Sienna"]),
    ("本田", "CR-V"): (["Honda CR-V"], ["本田CR-V"], ["Honda CR-V sixth generation", "Honda CR-V 2023", "Honda CR-V Hybrid"]),
    ("日产", "轩逸"): (["Nissan Sentra", "Nissan Sylphy"], ["日产轩逸"], ["Nissan Sylphy B18", "Nissan Sentra B18"]),
    ("宝马", "3系"): (["BMW 3 Series (G20)"], ["宝马3系"], ["BMW G20 3 Series", "BMW 325Li", "BMW G20"]),
    ("奔驰", "C级"): (["Mercedes-Benz C-Class (W206)"], ["梅赛德斯-奔驰C级"], ["Mercedes-Benz W206", "Mercedes-Benz C-Class W206"]),
    ("奥迪", "A4L"): (["Audi A4"], ["奥迪A4"], ["Audi A4L B9", "Audi A4 B9 facelift", "Audi A4 B9"]),
}

BAD_TITLE_WORDS = (
    "interior", "logo", "badge", "wheel", "emblem", "dashboard", "engine",
    "seat", "cockpit", "chassis", "diagram", "svg", "icon", "flag", "cabin",
    "steering", "trunk", "boot", "headlight", "taillight", "charge", "plug",
    "motor", "battery", "rim", "key", "screen", "console", "door", "mirror",
    "taxi", "cab", "police", "ambulance", "fire", "wreck", "crash",
)


def fetch_commons_candidates(queries: list[str], limit_per_query: int = 12) -> list[tuple[str, str, str]]:
    """返回 Wikimedia Commons 候选横向外观实拍图列表：[(thumb_url, attribution, clean_title), ...]。"""
    api = "https://commons.wikimedia.org/w/api.php"
    candidates: list[tuple[str, str, str]] = []
    seen_titles: set[str] = set()
    for q in queries:
        resp = _get_with_retry(
            api,
            params={
                "action": "query",
                "format": "json",
                "generator": "search",
                "gsrnamespace": 6,
                "gsrsearch": f"{q} filetype:bitmap",
                "gsrlimit": limit_per_query,
                "prop": "imageinfo",
                "iiprop": "url|extmetadata|mime|size",
                "iiurlwidth": 800,
            },
        )
        if not resp or resp.status_code != 200:
            continue
        pages = resp.json().get("query", {}).get("pages", {})
        # 优先按标题含 front / 001 / 2024 / 2025 等排前面，把 rear 排后面
        def _rank(item: tuple[str, dict]) -> tuple[int, int]:
            t = (item[1].get("title") or "").lower()
            is_rear = 1 if ("rear" in t or "back" in t or "_02" in t) else 0
            is_front = 0 if ("front" in t or "001" in t or "2024" in t or "2025" in t) else 1
            return (is_rear, is_front)

        for _, page in sorted(pages.items(), key=_rank):
            title = page.get("title", "")
            norm_title = title.replace("File:", "").strip()
            if not norm_title or norm_title.lower() in seen_titles:
                continue
            if any(bad in norm_title.lower() for bad in BAD_TITLE_WORDS):
                continue
            infos = page.get("imageinfo") or []
            if not infos:
                continue
            info = infos[0]
            mime = info.get("mime", "")
            if mime not in ("image/jpeg", "image/png", "image/webp"):
                continue
            w, h = info.get("width", 0), info.get("height", 0)
            if w < 480 or h < 260 or h > w * 0.92:
                continue
            thumb_url = info.get("thumburl") or info.get("url")
            meta = info.get("extmetadata", {})
            lic = meta.get("LicenseShortName", {}).get("value", "CC")
            artist = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "Wikimedia Contributor")).strip()
            if len(artist) > 45:
                artist = artist[:45] + "..."
            seen_titles.add(norm_title.lower())
            candidates.append((thumb_url, f"Wikimedia Commons ({lic}, {artist}; {norm_title[:60]})", norm_title))
        time.sleep(0.8)
    return candidates


def fetch_distinct_trim_images() -> tuple[int, int]:
    """为同一车系下不同配置版本拉取各自独立、不同颜色/角度的真实外观照片，确保 49 款车型无重复配图。"""
    settings.ensure_dirs()
    with db_session() as conn:
        rows = conn.execute(
            "SELECT vehicle_id, brand, series, year, trim, image_url, image_attribution "
            "FROM vehicles WHERE is_test_data = 0 ORDER BY brand, series, msrp_wan, vehicle_id"
        ).fetchall()

    # 按当前 image_url 找出共用图片的分组
    by_img: dict[str, list] = {}
    for r in rows:
        by_img.setdefault(r["image_url"] or "", []).append(r)

    updated = 0
    remaining_dups = 0

    for img_url, group in sorted(by_img.items()):
        if len(group) <= 1:
            continue

        # 第 1 个配置保留原图，其余配置各拉取 1 张不同外观实拍图
        first = group[0]
        brand, series = first["brand"], first["series"]
        existing_file = settings.images_dir / Path(img_url).name
        used_hashes: set[str] = set()
        if existing_file.exists():
            used_hashes.add(hashlib.md5(existing_file.read_bytes()).hexdigest())
        used_titles: set[str] = set()
        first_attr = (first["image_attribution"] or "").lower()
        m_paren = re.search(r"\(([^()]+)\)\s*$", first_attr)
        if m_paren:
            used_titles.add(m_paren.group(1).strip().replace("_", " "))

        _, _, commons_qs = SERIES_SOURCES.get(
            (brand, series), ([f"{brand} {series}"], [f"{brand}{series}"], [f"{brand} {series}"])
        )
        # 扩展搜索词以获得更多不同车漆颜色的实车照片
        extra_qs = list(commons_qs)
        if (brand, series) == ("比亚迪", "海豹06 DM-i"):
            extra_qs += ["BYD Seal 06", "BYD Seal 06 DM-i", "BYD Seal"]
        elif (brand, series) == ("奇瑞", "风云T9"):
            extra_qs += ["Chery Fulwin T9", "Chery Tiggo 9", "Jaecoo J8"]
        elif (brand, series) == ("吉利", "银河E5"):
            extra_qs += ["Geely Galaxy E5", "Geely EX5", "Proton e.MAS 7"]
        elif (brand, series) == ("长城", "哈弗猛龙"):
            extra_qs += ["Haval Raptor", "Haval Menglong", "Haval Big Dog"]
        elif (brand, series) == ("小鹏", "MONA M03"):
            extra_qs += ["XPeng MONA M03", "Xpeng M03", "MONA M03"]
        elif (brand, series) == ("长安", "深蓝S07"):
            extra_qs += ["Deepal S07", "Deepal S7", "Shenlan S7"]
        elif (brand, series) == ("比亚迪", "宋PLUS DM-i"):
            extra_qs += ["BYD Song Plus", "BYD Seal U", "BYD Sealion 6"]
        elif (brand, series) == ("比亚迪", "宋Pro DM-i"):
            extra_qs += ["BYD Song Pro", "BYD Song Pro DM-i"]
        elif (brand, series) == ("比亚迪", "秦PLUS DM-i"):
            extra_qs += ["BYD Qin Plus", "BYD Qin Plus DM-i", "BYD Qin Plus EV"]
        elif (brand, series) == ("比亚迪", "元PLUS"):
            extra_qs += ["BYD Atto 3", "BYD Yuan Plus"]
        elif (brand, series) == ("小米", "SU7"):
            extra_qs += ["Xiaomi SU7", "Xiaomi SU7 Max", "Xiaomi SU7 Ultra"]
        elif (brand, series) == ("理想", "L6"):
            extra_qs += ["Li L6", "Li Auto L6", "Li Xiang L6"]

        print(f"\n[DISTINCT] {brand} {series}: need {len(group) - 1} distinct photo(s)...")
        candidates = fetch_commons_candidates(extra_qs, limit_per_query=15)
        print(f"  Found {len(candidates)} candidate exterior photos")

        for sibling in group[1:]:
            vid = sibling["vehicle_id"]
            target_path = settings.images_dir / f"{vid}.jpg"
            saved = False
            for thumb_url, attr, clean_title in candidates:
                norm = clean_title.lower().replace("_", " ")
                if any(norm == u or norm in u or u in norm for u in used_titles if len(u) > 6):
                    continue
                time.sleep(1.1)
                if not download_image(thumb_url, target_path):
                    continue
                h = hashlib.md5(target_path.read_bytes()).hexdigest()
                if h in used_hashes:
                    target_path.unlink(missing_ok=True)
                    continue
                used_hashes.add(h)
                used_titles.add(norm)
                with db_session() as conn:
                    conn.execute(
                        "UPDATE vehicles SET image_url = ?, image_attribution = ? WHERE vehicle_id = ?",
                        (f"/static/images/{target_path.name}", attr, vid),
                    )
                print(f"  [OK] {vid} -> {target_path.name} ({target_path.stat().st_size} bytes) | {clean_title[:55]}")
                updated += 1
                saved = True
                break
            if not saved:
                remaining_dups += 1
                print(f"  [WARN] Could not find distinct photo for {vid}")

    return updated, remaining_dups


def slugify(text: str) -> str:
    h = hashlib.md5(text.encode("utf-8")).hexdigest()[:8]
    ascii_part = re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()
    return f"{ascii_part}_{h}" if ascii_part else f"car_{h}"


def _get_with_retry(url: str, params: dict | None = None, timeout: int = 18) -> requests.Response | None:
    delay = 1.5
    for attempt in range(4):
        try:
            resp = SESSION.get(url, params=params, timeout=timeout)
            if resp.status_code == 200:
                return resp
            if resp.status_code in (429, 503, 502):
                retry_after = float(resp.headers.get("Retry-After", delay))
                wait_s = min(12.0, max(delay, retry_after))
                print(f"    [RATE-LIMIT {resp.status_code}] waiting {wait_s:.1f}s (attempt {attempt + 1})...")
                time.sleep(wait_s)
                delay *= 2.0
                continue
            return resp
        except Exception as e:
            print(f"    [NET-ERR] {e}, retry in {delay:.1f}s")
            time.sleep(delay)
            delay *= 2.0
    return None


def fetch_from_wikipedia(lang: str, titles: list[str]) -> tuple[str, str] | None:
    """从 Wikipedia API 拉取词条主图（带原图链接与署名）。"""
    api = f"https://{lang}.wikipedia.org/w/api.php"
    for title in titles:
        resp = _get_with_retry(
            api,
            params={
                "action": "query",
                "format": "json",
                "titles": title,
                "redirects": 1,
                "prop": "pageimages",
                "pithumbsize": 800,
                "pilicense": "free",
            },
        )
        if not resp or resp.status_code != 200:
            continue
        pages = resp.json().get("query", {}).get("pages", {})
        for page in pages.values():
            thumb = page.get("thumbnail")
            pageimage = page.get("pageimage", "")
            if not thumb or not thumb.get("source"):
                continue
            if any(bad in pageimage.lower() for bad in BAD_TITLE_WORDS):
                continue
            w, h = thumb.get("width", 0), thumb.get("height", 0)
            if w < 350 or h < 200 or h > w:
                continue
            return thumb["source"], f"Wikimedia Commons / {lang}.wikipedia.org ({pageimage})"
        time.sleep(0.6)
    return None


def fetch_from_commons(queries: list[str]) -> tuple[str, str] | None:
    """从 Wikimedia Commons 搜索横向外观实车图。"""
    api = "https://commons.wikimedia.org/w/api.php"
    for q in queries:
        resp = _get_with_retry(
            api,
            params={
                "action": "query",
                "format": "json",
                "generator": "search",
                "gsrnamespace": 6,
                "gsrsearch": f"{q} filetype:bitmap",
                "gsrlimit": 6,
                "prop": "imageinfo",
                "iiprop": "url|extmetadata|mime|size",
                "iiurlwidth": 800,
            },
        )
        if not resp or resp.status_code != 200:
            continue
        pages = resp.json().get("query", {}).get("pages", {})
        for page in pages.values():
            infos = page.get("imageinfo") or []
            if not infos:
                continue
            info = infos[0]
            mime = info.get("mime", "")
            if mime not in ("image/jpeg", "image/png", "image/webp"):
                continue
            w, h = info.get("width", 0), info.get("height", 0)
            if w < 450 or h < 240 or h > w:
                continue
            title = page.get("title", "")
            if any(bad in title.lower() for bad in BAD_TITLE_WORDS):
                continue
            thumb_url = info.get("thumburl") or info.get("url")
            meta = info.get("extmetadata", {})
            lic = meta.get("LicenseShortName", {}).get("value", "CC")
            artist = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "Wikimedia Contributor")).strip()
            if len(artist) > 45:
                artist = artist[:45] + "..."
            return thumb_url, f"Wikimedia Commons ({lic}, {artist})"
        time.sleep(0.8)
    return None


def download_image(url: str, target_path: Path) -> bool:
    resp = _get_with_retry(url, timeout=25)
    if resp and resp.status_code == 200 and len(resp.content) > 4000:
        ct = resp.headers.get("Content-Type", "").lower()
        if "image" in ct or resp.content[:3] in (b"\xff\xd8\xff", b"\x89PN", b"RIF"):
            target_path.write_bytes(resp.content)
            return True
    return False


def fetch_all_images(force_retry_svg: bool = True) -> tuple[int, int]:
    settings.ensure_dirs()
    with db_session() as conn:
        rows = conn.execute(
            "SELECT DISTINCT brand, series, body_type, image_url, image_attribution FROM vehicles WHERE is_test_data = 0 ORDER BY brand, series"
        ).fetchall()

    real_count = 0
    svg_count = 0

    for row in rows:
        brand, series, body_type = row["brand"], row["series"], row["body_type"]
        slug = slugify(f"{brand}_{series}")
        jpg_path = settings.images_dir / f"{slug}.jpg"
        svg_path = settings.images_dir / f"{slug}.svg"

        # 已有有效实拍图则直接保留
        if jpg_path.exists() and jpg_path.stat().st_size > 4000:
            real_count += 1
            if not (row["image_url"] or "").endswith(".jpg"):
                with db_session() as conn:
                    conn.execute(
                        "UPDATE vehicles SET image_url = ? WHERE brand = ? AND series = ?",
                        (f"/static/images/{jpg_path.name}", brand, series),
                    )
            continue

        if not force_retry_svg and svg_path.exists():
            svg_count += 1
            continue

        en_titles, zh_titles, commons_qs = SERIES_SOURCES.get(
            (brand, series), ([f"{brand} {series}"], [f"{brand}{series}"], [f"{brand} {series}"])
        )

        print(f"[FETCH] {brand} {series}...")
        found = fetch_from_wikipedia("en", en_titles)
        if not found:
            found = fetch_from_commons(commons_qs)
        if not found:
            found = fetch_from_wikipedia("zh", zh_titles)

        ok = False
        attr = None
        if found:
            img_url, attr = found
            time.sleep(1.2)
            ok = download_image(img_url, jpg_path)
            # 若缩略图限流失败，再等 2s 重试 Commons 搜索结果
            if not ok:
                time.sleep(2.0)
                alt = fetch_from_commons(commons_qs)
                if alt and alt[0] != img_url:
                    time.sleep(1.2)
                    ok = download_image(alt[0], jpg_path)
                    if ok:
                        attr = alt[1]

        if ok:
            real_count += 1
            if svg_path.exists():
                svg_path.unlink(missing_ok=True)
            with db_session() as conn:
                conn.execute(
                    "UPDATE vehicles SET image_url = ?, image_attribution = ? WHERE brand = ? AND series = ?",
                    (f"/static/images/{jpg_path.name}", attr, brand, series),
                )
            print(f"  [OK] {brand} {series} -> {jpg_path.name} ({jpg_path.stat().st_size} bytes)")
        else:
            svg_count += 1
            print(f"  [MISS] {brand} {series} kept SVG fallback")

        # 礼貌间隔，防止触发 Wikimedia 限流
        time.sleep(1.2)

    return real_count, svg_count


if __name__ == "__main__":
    r, s = fetch_all_images(force_retry_svg=True)
    u, dup = fetch_distinct_trim_images()
    print(f"IMAGES_UPGRADE_DONE real_photos={r} svg_fallbacks={s} distinct_trims_updated={u} remaining_dups={dup}")
