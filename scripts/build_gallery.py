"""为 AutoMind 全部 100 款车型（67 个车系）构建多角度、多车漆颜色实拍图库（gallery_json）。

策略：
1. 先复用同品牌同车系已有不同配置版本的实拍图（确保每款配置自身的 image_url 排在首位），零浪费。
2. 对图库不足 target_per_series（默认 4 张）的车系，从 Wikimedia Commons 拉取同款车型不同颜色/角度的合法 CC 协议外观实拍图，
   严格执行品牌/型号关键词校验、警车/出租车/内饰黑名单过滤与 MD5 文件哈希去重。
3. 自动从文件名识别车漆颜色或视角标签（如 白色外观 / 黑色外观 / 尾部视角），存入 SQLite `gallery_json`。
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import settings
from backend.database.db import db_session, init_db
from scripts.fetch_images import BAD_TITLE_WORDS, _get_with_retry, download_image

EXTRA_BAD = BAD_TITLE_WORDS + (
    "polizei", "politie", "policia", "gendarmerie", "notarzt", "feuerwehr",
    "p28", "mk1", "first generation", "crash", "damaged", "accident",
)

# 67 个车系对应的精准 (Commons 搜索词列表, 必须命中的品牌/车系关键词列表)
SERIES_GALLERY_QUERIES: dict[tuple[str, str], tuple[list[str], list[str]]] = {
    ("比亚迪", "秦PLUS DM-i"): (["BYD Qin Plus DM-i", "BYD Qin Plus"], ["byd", "qin"]),
    ("比亚迪", "海豹06 DM-i"): (["BYD Seal 06 DM-i", "BYD Seal 06"], ["byd", "seal"]),
    ("比亚迪", "宋Pro DM-i"): (["BYD Song Pro DM-i", "BYD Song Pro"], ["byd", "song"]),
    ("比亚迪", "宋PLUS DM-i"): (["BYD Song Plus DM-i", "BYD Seal U", "BYD Song Plus"], ["byd", "song", "seal u"]),
    ("比亚迪", "元PLUS"): (["BYD Atto 3", "BYD Yuan Plus"], ["byd", "atto", "yuan"]),
    ("比亚迪", "海豚"): (["BYD Dolphin"], ["byd", "dolphin"]),
    ("比亚迪", "海鸥"): (["BYD Seagull", "BYD Dolphin Mini"], ["byd", "seagull", "dolphin mini"]),
    ("比亚迪", "汉 DM-i"): (["BYD Han DM-i", "BYD Han EV", "BYD Han"], ["byd", "han"]),
    ("比亚迪", "唐 DM-i"): (["BYD Tang EV", "BYD Tang DM-i", "BYD Tang"], ["byd", "tang"]),
    ("比亚迪", "腾势D9 DM-i"): (["Denza D9"], ["denza", "d9"]),
    ("吉利", "银河E5"): (["Geely Galaxy E5", "Geely EX5"], ["geely", "galaxy e5", "ex5"]),
    ("吉利", "星越L"): (["Geely Xingyue L", "Geely Monjaro"], ["geely", "xingyue", "monjaro"]),
    ("吉利", "星越L 智擎"): (["Geely Monjaro", "Geely Xingyue L"], ["geely", "xingyue", "monjaro"]),
    ("奇瑞", "风云T9"): (["Chery Fulwin T9", "Chery Tiggo 9"], ["chery", "fulwin", "tiggo 9"]),
    ("长安", "深蓝S07"): (["Deepal S07", "Deepal S7"], ["deepal", "s07", "s7"]),
    ("长安", "CS75 PLUS"): (["Changan CS75 Plus", "Changan CS75"], ["changan", "cs75"]),
    ("长城", "哈弗猛龙"): (["Haval Menglong", "Haval Raptor"], ["haval", "menglong"]),
    ("小鹏", "MONA M03"): (["XPeng Mona M03", "Xpeng Mona M03"], ["xpeng", "mona", "m03"]),
    ("小鹏", "G6"): (["XPeng G6", "Xpeng G6"], ["xpeng", "g6"]),
    ("小鹏", "P7+"): (["XPeng P7+", "Xpeng P7 Plus", "XPeng P7"], ["xpeng", "p7"]),
    ("小鹏", "X9"): (["XPeng X9", "Xpeng X9"], ["xpeng", "x9"]),
    ("理想", "L6"): (["Li Auto L6", "Li L6", "Li Xiang L6"], ["li", "l6"]),
    ("理想", "L7"): (["Li Auto L7", "Li L7", "Li Xiang L7"], ["li", "l7"]),
    ("理想", "L9"): (["Li Auto L9", "Li L9", "Li Xiang L9"], ["li", "l9"]),
    ("蔚来", "ET5T"): (["NIO ET5T", "NIO ET5 Touring", "Nio ET5"], ["nio", "et5"]),
    ("蔚来", "ES6"): (["NIO ES6", "NIO EL6"], ["nio", "es6", "el6"]),
    ("小米", "SU7"): (["Xiaomi SU7"], ["xiaomi", "su7"]),
    ("小米", "SU7 Ultra"): (["Xiaomi SU7 Ultra", "Xiaomi SU7"], ["xiaomi", "su7"]),
    ("小米", "YU7"): (["Xiaomi YU7"], ["xiaomi", "yu7"]),
    ("特斯拉", "Model 3"): (["Tesla Model 3 Highland", "Tesla Model 3 2024", "Tesla Model 3 (2023)"], ["tesla", "model 3"]),
    ("特斯拉", "Model Y"): (["Tesla Model Y 2025", "Tesla Model Y 2024", "Tesla Model Y"], ["tesla", "model y"]),
    ("大众", "朗逸"): (["Volkswagen Lavida Plus", "Volkswagen Lavida"], ["volkswagen", "lavida"]),
    ("大众", "帕萨特"): (["Volkswagen Passat NMS", "Volkswagen Passat China", "Volkswagen Passat B8"], ["volkswagen", "passat"]),
    ("大众", "迈腾"): (["Volkswagen Magotan B9", "Volkswagen Magotan"], ["volkswagen", "magotan"]),
    ("大众", "高尔夫"): (["Volkswagen Golf VIII", "VW Golf Mk8"], ["volkswagen", "vw", "golf"]),
    ("大众", "途观L Pro"): (["Volkswagen Tiguan III", "Volkswagen Tiguan 2024"], ["volkswagen", "vw", "tiguan"]),
    ("大众", "ID.3"): (["Volkswagen ID.3 facelift", "Volkswagen ID.3"], ["volkswagen", "vw", "id.3", "id3"]),
    ("大众", "ID.4 CROZZ"): (["Volkswagen ID.4 Crozz", "Volkswagen ID.4"], ["volkswagen", "vw", "id.4", "id4"]),
    ("丰田", "凯美瑞"): (["Toyota Camry XV80", "Toyota Camry 2024", "Toyota Camry XV70"], ["toyota", "camry"]),
    ("丰田", "卡罗拉"): (["Toyota Corolla E210 sedan", "Toyota Corolla Hybrid E210"], ["toyota", "corolla"]),
    ("丰田", "RAV4荣放"): (["Toyota RAV4 XA50", "Toyota RAV4 Hybrid 2023", "Toyota RAV4 Prime"], ["toyota", "rav4"]),
    ("丰田", "汉兰达"): (["Toyota Highlander XU70", "Toyota Highlander Hybrid"], ["toyota", "highlander", "kluger"]),
    ("丰田", "赛那SIENNA"): (["Toyota Sienna XL40", "Toyota Sienna Hybrid"], ["toyota", "sienna"]),
    ("本田", "CR-V"): (["Honda CR-V sixth generation", "Honda CR-V 2023", "Honda CR-V 2024"], ["honda", "cr-v"]),
    ("本田", "雅阁"): (["Honda Accord eleventh generation", "Honda Accord 2024", "Honda Accord 2023"], ["honda", "accord"]),
    ("本田", "思域"): (["Honda Civic eleventh generation", "Honda Civic FE", "Honda Civic 2023"], ["honda", "civic"]),
    ("日产", "轩逸"): (["Nissan Sentra B18", "Nissan Sylphy B18"], ["nissan", "sentra", "sylphy"]),
    ("日产", "天籁"): (["Nissan Altima L34", "Nissan Teana L34"], ["nissan", "altima", "teana"]),
    ("宝马", "3系"): (["BMW G20 3 Series", "BMW 3 Series G20", "BMW 325Li"], ["bmw", "g20", "3 series", "320", "325", "330"]),
    ("宝马", "5系"): (["BMW G60 5 Series", "BMW 5 Series G60"], ["bmw", "g60", "5 series", "520", "525", "530"]),
    ("宝马", "X3"): (["BMW G01 X3", "BMW X3 2023", "BMW X3 M Sport"], ["bmw", "x3", "g01"]),
    ("宝马", "i3"): (["BMW i3 G28", "BMW G28", "BMW 3 Series G20"], ["bmw", "i3", "g28", "g20", "3-series"]),
    ("奔驰", "C级"): (["Mercedes-Benz W206", "Mercedes-Benz C-Class W206"], ["mercedes", "w206", "c-class", "c 200", "c 300"]),
    ("奔驰", "E级"): (["Mercedes-Benz W214", "Mercedes-Benz E-Class W214"], ["mercedes", "w214", "e-class", "e 300"]),
    ("奔驰", "GLC"): (["Mercedes-Benz X254", "Mercedes-Benz GLC X254"], ["mercedes", "glc", "x254"]),
    ("奔驰", "EQE"): (["Mercedes-Benz EQE V295", "Mercedes-Benz EQE"], ["mercedes", "eqe", "v295"]),
    ("奥迪", "A4L"): (["Audi A4 B9 facelift", "Audi A4 B9 sedan"], ["audi", "a4"]),
    ("奥迪", "A6L"): (["Audi A6 C8 sedan", "Audi A6 C8"], ["audi", "a6"]),
    ("奥迪", "Q5L"): (["Audi Q5 FY facelift", "Audi Q5 FY"], ["audi", "q5"]),
    ("奥迪", "Q4 e-tron"): (["Audi Q4 e-tron"], ["audi", "q4"]),
    ("保时捷", "Macan"): (["Porsche Macan 2023", "Porsche Macan 95B", "Porsche Macan"], ["porsche", "macan"]),
    ("保时捷", "Taycan"): (["Porsche Taycan 2024", "Porsche Taycan"], ["porsche", "taycan"]),
    ("沃尔沃", "XC60"): (["Volvo XC60 II", "Volvo XC60 Recharge", "Volvo XC60 B5"], ["volvo", "xc60"]),
    ("沃尔沃", "S60"): (["Volvo S60 III", "Volvo S60 Recharge", "Volvo S60"], ["volvo", "s60"]),
    ("沃尔沃", "XC90"): (["Volvo XC90 II", "Volvo XC90 Recharge", "Volvo XC90 T8"], ["volvo", "xc90"]),
    ("雷克萨斯", "ES"): (["Lexus ES XZ10", "Lexus ES 300h", "Lexus ES 2023"], ["lexus", "es"]),
    ("雷克萨斯", "RX"): (["Lexus RX ALA10", "Lexus RX 350h", "Lexus RX 2023"], ["lexus", "rx"]),
    ("凯迪拉克", "CT5"): (["Cadillac CT5 2024", "Cadillac CT5"], ["cadillac", "ct5"]),
    ("凯迪拉克", "XT5"): (["Cadillac XT5 2023", "Cadillac XT5"], ["cadillac", "xt5"]),
    ("问界", "M7"): (["AITO M7", "Aito M7"], ["aito", "m7"]),
    ("问界", "M9"): (["AITO M9", "Aito M9"], ["aito", "m9"]),
    ("极氪", "001"): (["Zeekr 001 2024", "Zeekr 001"], ["zeekr", "001"]),
    ("极氪", "007"): (["Zeekr 007"], ["zeekr", "007"]),
    ("极氪", "7X"): (["Zeekr 7X"], ["zeekr", "7x"]),
    ("领克", "08 EM-P"): (["Lynk & Co 08", "Lynk Co 08"], ["lynk", "08"]),
    ("领克", "03"): (["Lynk & Co 03", "Lynk Co 03"], ["lynk", "03"]),
    ("别克", "GL8 陆尊 PHEV"): (["Buick GL8 Avenir", "Buick GL8 ES", "Buick GL8"], ["buick", "gl8"]),
}

COLOR_HINTS = [
    ("black", "黑色外观"),
    ("obsidian", "黑色外观"),
    ("white", "白色外观"),
    ("pearl", "珍珠白外观"),
    ("silver", "银色外观"),
    ("grey", "灰色外观"),
    ("gray", "灰色外观"),
    ("blue", "蓝色外观"),
    ("cyan", "青蓝色外观"),
    ("aqua", "海湾蓝外观"),
    ("red", "红色外观"),
    ("crimson", "红色外观"),
    ("green", "绿色外观"),
    ("olive", "橄榄绿外观"),
    ("orange", "橙色外观"),
    ("yellow", "黄色外观"),
    ("gold", "金色外观"),
    ("purple", "紫色外观"),
]


def infer_photo_label(title: str, idx: int) -> str:
    tl = title.lower()
    color = ""
    for kw, cn in COLOR_HINTS:
        if kw in tl:
            color = cn
            break
    angle = ""
    if "rear" in tl or "back" in tl:
        angle = "尾部视角"
    elif "side" in tl or "profile" in tl:
        angle = "侧面视角"
    elif "front" in tl:
        angle = "前脸视角"

    if color and angle:
        return f"{color} · {angle}"
    if color:
        return color
    if angle:
        return angle
    return f"外观实拍 {idx}"


def search_commons_strict(queries: list[str], must_any: list[str], limit: int = 14) -> list[tuple[str, str, str]]:
    api = "https://commons.wikimedia.org/w/api.php"
    out: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    for q in queries:
        resp = _get_with_retry(
            api,
            params={
                "action": "query",
                "format": "json",
                "generator": "search",
                "gsrnamespace": 6,
                "gsrsearch": f"{q} filetype:bitmap",
                "gsrlimit": limit,
                "prop": "imageinfo",
                "iiprop": "url|extmetadata|mime|size",
                "iiurlwidth": 800,
            },
        )
        if not resp or resp.status_code != 200:
            continue
        pages = resp.json().get("query", {}).get("pages", {})
        for page in pages.values():
            title = page.get("title", "").replace("File:", "").strip()
            tl = title.lower()
            if not title or tl in seen:
                continue
            if any(b in tl for b in EXTRA_BAD):
                continue
            if must_any and not any(k in tl for k in must_any):
                continue
            infos = page.get("imageinfo") or []
            if not infos:
                continue
            info = infos[0]
            if info.get("mime") not in ("image/jpeg", "image/png", "image/webp"):
                continue
            w, h = info.get("width", 0), info.get("height", 0)
            if w < 480 or h < 260 or h > w * 0.92:
                continue
            url = info.get("thumburl") or info.get("url")
            meta = info.get("extmetadata", {})
            lic = meta.get("LicenseShortName", {}).get("value", "CC")
            artist = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "Wikimedia Contributor")).strip()[:45]
            seen.add(tl)
            out.append((url, f"Wikimedia Commons ({lic}, {artist}; {title[:55]})", title))
        time.sleep(0.5)
    # 优先前脸/不同色彩图，尾部图放后面
    out.sort(key=lambda x: (1 if ("rear" in x[2].lower() or "back" in x[2].lower()) else 0, x[2]))
    return out


def slug_simple(text: str) -> str:
    h = hashlib.md5(text.encode("utf-8")).hexdigest()[:6]
    a = re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()
    return f"{a}_{h}" if a else f"s_{h}"


def build_all_galleries(target_per_series: int = 4) -> tuple[int, int]:
    settings.ensure_dirs()
    init_db()
    gallery_dir = settings.images_dir / "gallery"
    gallery_dir.mkdir(parents=True, exist_ok=True)

    with db_session() as conn:
        rows = conn.execute(
            "SELECT vehicle_id, brand, series, trim, image_url, image_attribution, gallery_json "
            "FROM vehicles WHERE is_test_data = 0 ORDER BY brand, series, msrp_wan"
        ).fetchall()

    by_series: dict[tuple[str, str], list] = defaultdict(list)
    for r in rows:
        by_series[(r["brand"], r["series"])].append(r)

    total_photos_added = 0
    series_with_multi = 0

    for (brand, series), trims in sorted(by_series.items()):
        # 1. 收集该车系所有配置已有主图（含 MD5 去重）
        pool: list[dict[str, str]] = []
        used_hashes: set[str] = set()
        used_urls: set[str] = set()

        def register_existing(url: str, label: str, attr: str):
            if not url or url in used_urls:
                return
            rel = url.replace("/static/images/", "")
            local = settings.images_dir / rel
            if not local.exists() or local.stat().st_size < 4000:
                return
            h = hashlib.md5(local.read_bytes()).hexdigest()
            if h in used_hashes:
                return
            used_hashes.add(h)
            used_urls.add(url)
            pool.append({"url": url, "label": label, "attribution": attr})

        for idx, t in enumerate(trims, start=1):
            attr = t["image_attribution"] or "Wikimedia Commons"
            lbl = infer_photo_label(attr, idx)
            register_existing(t["image_url"] or "", lbl, attr)

        # 也保留此前已经落盘的 gallery_json 条目（支持断点续跑）
        for t in trims:
            try:
                old_g = json.loads(t["gallery_json"] or "[]")
            except Exception:
                old_g = []
            for item in old_g:
                if isinstance(item, dict) and item.get("url"):
                    register_existing(item["url"], item.get("label") or "外观实拍", item.get("attribution") or "Wikimedia Commons")

        # 2. 若该车系图库不足 target_per_series 张，从 Wikimedia Commons 补充不同颜色/角度实拍图
        need = target_per_series - len(pool)
        if need > 0:
            qs, must_any = SERIES_GALLERY_QUERIES.get(
                (brand, series), ([f"{brand} {series}"], [])
            )
            cands = search_commons_strict(qs, must_any, limit=14)
            s_slug = slug_simple(f"{brand}_{series}")
            added_here = 0
            for c_idx, (thumb_url, attr, title) in enumerate(cands, start=1):
                if added_here >= need:
                    break
                out_file = gallery_dir / f"{s_slug}_{len(pool) + 1}.jpg"
                time.sleep(0.65)
                if not download_image(thumb_url, out_file):
                    continue
                h = hashlib.md5(out_file.read_bytes()).hexdigest()
                if h in used_hashes:
                    out_file.unlink(missing_ok=True)
                    continue
                used_hashes.add(h)
                rel_url = f"/static/images/gallery/{out_file.name}"
                used_urls.add(rel_url)
                lbl = infer_photo_label(title, len(pool) + 1)
                pool.append({"url": rel_url, "label": lbl, "attribution": attr})
                added_here += 1
                total_photos_added += 1

        if len(pool) >= 2:
            series_with_multi += 1

        # 3. 为该车系下的每个配置生成有序 gallery：自身主图放第 1 位，其余配色/角度紧随其后
        with db_session() as conn:
            for t in trims:
                own_url = t["image_url"]
                ordered = []
                for p in pool:
                    if p["url"] == own_url:
                        ordered.insert(0, {**p, "label": f"主图 · {p['label']}" if not p["label"].startswith("主图") else p["label"]})
                    else:
                        ordered.append(p)
                conn.execute(
                    "UPDATE vehicles SET gallery_json = ? WHERE vehicle_id = ?",
                    (json.dumps(ordered[:6], ensure_ascii=False), t["vehicle_id"]),
                )

        print(f"[GALLERY] {brand} {series:14s} -> {len(pool)} photos ({len(trims)} trim(s))")

    return series_with_multi, total_photos_added


if __name__ == "__main__":
    s_multi, added = build_all_galleries(target_per_series=4)
    print(f"\nGALLERY_BUILD_DONE series_with_multi_photos={s_multi} newly_downloaded={added}")
