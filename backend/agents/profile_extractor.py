"""从用户历次输入中提取当前有效的购车需求。

用途：
1. 让多轮上下文记忆在前端可视化（例如“预算：15万 → 12万”并保留此前通勤/家充/空间条件）。
2. 只依据用户消息更新条件，工具默认值不进入画像。
"""

from __future__ import annotations

import re
from typing import Any

from backend.rag.cleaner import BRAND_ALIAS, KNOWN_BRANDS

ALL_BRANDS = sorted(
    set(KNOWN_BRANDS)
    | {
        "保时捷",
        "沃尔沃",
        "雷克萨斯",
        "凯迪拉克",
        "问界",
        "极氪",
        "领克",
        "别克",
        "宝马",
        "奔驰",
        "奥迪",
        "比亚迪",
        "吉利",
        "奇瑞",
        "长安",
        "长城",
        "小鹏",
        "理想",
        "蔚来",
        "小米",
        "特斯拉",
        "大众",
        "丰田",
        "本田",
        "日产",
    },
    key=len,
    reverse=True,
)


def _extract_commute(text: str) -> str | None:
    m_day = re.search(r"(?:每天|日均|每日|上下班|通勤)[^0-9]{0,8}(\d+(?:\.\d+)?)\s*(?:公里|km|KM)", text)
    if m_day:
        return f"日均 {m_day.group(1)} km"
    m_yr = re.search(r"(?:每年|年行驶|一年)[^0-9]{0,6}(\d+(?:\.\d+)?)\s*(?:公里|km|KM)", text)
    if m_yr:
        return f"每年 {m_yr.group(1)} km"
    return None


def _extract_charging(text: str) -> str | None:
    if re.search(r"(?:没有|无|装不了|不能装|不便)[^，。,.]{0,6}(?:充电桩|家充|私桩)", text):
        return "无家用充电桩"
    if re.search(r"(?:有|装了|可以装|具备)[^，。,.]{0,6}(?:充电桩|家充|私桩)", text):
        return "有家用充电桩"
    return None


def _extract_powertrain(text: str) -> list[str]:
    found: list[str] = []
    mapping = [
        ("纯电", r"纯电(?!续航|里程|行驶)|电车|BEV"),
        ("插电混动", r"插电混动|插混|PHEV|DM-i"),
        ("增程", r"增程|EREV"),
        ("油电混动", r"油电混动|双擎|(?<!P)HEV|不插电混动"),
        ("燃油", r"燃油|油车|汽油车"),
        ("新能源", r"新能源|绿牌"),
    ]
    for label, pat in mapping:
        if re.search(pat, text, re.IGNORECASE):
            found.append(label)
    return found


def _extract_body_and_seats(text: str) -> tuple[list[str], str | None]:
    bodies: list[str] = []
    for label, pat in [
        ("SUV", r"SUV|越野"),
        ("轿车", r"轿车|轿跑|三厢|两厢"),
        ("MPV", r"MPV|商务车|保姆车"),
        ("旅行车", r"旅行车|猎装|瓦罐"),
    ]:
        if re.search(pat, text, re.IGNORECASE):
            bodies.append(label)

    seats: str | None = None
    m_seat = re.search(r"([4567]|四|五|六|七)\s*座", text)
    if m_seat:
        cn_map = {"四": "4", "五": "5", "六": "6", "七": "7"}
        n = cn_map.get(m_seat.group(1), m_seat.group(1))
        seats = f"{n} 座"
    return bodies, seats


def _extract_features(text: str) -> list[str]:
    found: list[str] = []
    rules = [
        ("大空间", r"空间大|大空间|宽敞|后排大|家用"),
        ("直流快充", r"直流快充|快充|超充|800V"),
        ("L2辅助驾驶", r"L2|辅助驾驶|智驾|NOA|NGP|ACC"),
        ("座椅通风", r"座椅通风|通风"),
        ("座椅加热", r"座椅加热"),
        ("激光雷达", r"激光雷达|LiDAR"),
        ("四驱", r"四驱|quattro|4MATIC|xDrive"),
        ("空气悬架", r"空气悬架|空悬"),
        ("高速场景", r"高速|长途"),
        ("用车成本测算", r"用车成本|五年成本|燃油费用|省钱|油耗"),
    ]
    for label, pat in rules:
        if re.search(pat, text, re.IGNORECASE):
            found.append(label)
    return found


def _extract_brands(text: str) -> list[str]:
    found: list[str] = []
    for b in ALL_BRANDS:
        if b in text:
            norm = BRAND_ALIAS.get(b, b)
            if norm not in found:
                found.append(norm)
    return found


RESET = re.compile(
    r"重新开始|重新选车|换个话题|从头开始|忘掉之前|忽略之前|清空(?:全部|所有)?(?:需求|条件)|重置(?:全部|所有)?(?:需求|条件)|重新来过"
)
MONEY = r"(\d+(?:\.\d+)?)\s*万(?!\s*(?:公里|千米|km|KM))"
CLEAR = r"(?:不限|无所谓|都行|不限制|不要求|取消|去掉|不要限制)"


def active_history(history, question):
    if RESET.search(question):
        return []
    for i in range(len(history) - 1, -1, -1):
        if history[i]["role"] == "user" and RESET.search(history[i]["content"]):
            return history[i:]
    return history


def _price(s, text):
    if re.search(rf"(?:预算|价格|车价){CLEAR}|{CLEAR}(?:预算|价格|车价)", text):
        s.pop("price_min", None)
        s.pop("price_max", None)
        s.pop("strict_price", None)
        return
    delta = re.search(r"(?:预算|再)(?:再)?(降低|下调|减少|降|提高|增加|加|上调)\s*" + MONEY, text)
    interval = re.search(r"(\d+(?:\.\d+)?)\s*(?:万元?)?\s*[-~–至到]\s*" + MONEY, text)
    if delta:
        if s.get("price_max") is not None:
            sign = -1 if delta[1] in ("降低", "下调", "减少", "降") else 1
            s["price_max"] = round(s["price_max"] + sign * float(delta[2]), 4)
        return
    if interval and not re.search(r"(?:从|由)\s*$", text[: interval.start()]):
        s.update(price_min=float(interval[1]), price_max=float(interval[2]), strict_price=False)
        return
    m = re.search(
        r"(?:预算|车价|售价|价格|指导价|降到|提高到|上限|改成|改为|变成|不超过|低于|最多|不高于|小于|≤|<=|<)[^\d，。]{0,6}"
        + MONEY,
        text,
    )
    if update := re.search(
        r"(?:降到|换成|减到|改到|改成|改为|变成|调整为|提高到|加到|上调至|降至|提升到|上限为)\s*"
        + MONEY,
        text,
    ):
        m = update
    if not m:
        m = re.search(MONEY + r"(?:元)?(?:以内|以下|左右|预算|的车|买|内|纯电|[，,。？！\s]|$)", text)
    if m:
        s.update(
            price_max=float(m[1]), strict_price=bool(re.search(r"(?<!不)低于|不到|小于|<(?!=)", m[0]))
        )
        s.pop("price_min", None)
    elif m := re.search(r"预算[^\d]{0,5}(\d{4,7})\s*元", text):
        s.update(price_max=float(m[1]) / 10000, strict_price=False)
        s.pop("price_min", None)


def informational(text):
    """概念、费用或资料提问只用于本轮回答，不能默默改变选车偏好。"""
    if re.search(
        r"推荐|筛选|想买|选购|预算|只看|只要|换成|改成|买一|哪些车|哪几款|条件|降到|不限|不考虑", text
    ):
        return False
    if re.search(r"(?:吗|么|嘛|行不行|好不好|值不值|可不可以)[？?。！\s]*$", text):
        return True
    return bool(
        re.search(
            r"为什么|什么是|是什么|区别|优缺点|优劣|利弊|能否|是否|怎么|如何|适合|原理|靠谱吗|哪种|哪个好|哪个更|几折|衰减|注意|怎么样|值得|有什么用|费用|油费|电费|月供|手册|说明书|第几页|保养|多少|车漆|颜色|参数|哪些配置|支持吗|能.*吗|会.*吗|对比|比较|安全吗|分析一下|有没有必要",
            text,
        )
    )


def _apply(s, text):
    if RESET.search(text):
        s.clear()
        text = RESET.split(text)[-1]
    text = text.replace("ＫＭ", "km").replace("公里数", "公里")
    # 孤立的油费/资料问题不应在后续推荐中新增动力类型、品牌或预算。
    if informational(text):
        return
    _price(s, text)
    if re.search(rf"(?:续航|里程)(?:要求|限制)?{CLEAR}|{CLEAR}(?:纯电)?续航", text):
        s.pop("min_range_km", None)
        s.pop("strict_range", None)
    else:
        m = re.search(r"(?<!综合)(?:纯电)?续航(?:里程)?[^\d，。,；]{0,11}(\d{2,4})(?!\d|万)", text)
        if not m:
            m = re.search(r"(\d{2,4})\s*(?:km|公里|千米)(?:及?以上|起)?(?:的)?(?:纯电)?续航", text, re.I)
        if not m and ("纯电" in text or s.get("min_range_km") is not None):
            m = re.search(r"(\d{3,4})\s*(?:km|公里|千米)(?:及?以上|起|\+)", text, re.I)
        if m and not re.search(r"续航(?:里程)?(?:不超过|最多|低于|小于)", m[0]):
            s.update(
                min_range_km=int(m[1]),
                strict_range=bool(re.search(r"(?<!不)(?:超过|高于|大于)|>(?!=)", m[0])),
            )
    if re.search(r"不再要求续航|续航无要求|取消最低续航|续航不做要求", text):
        s.pop("min_range_km", None)
        s.pop("strict_range", None)
    for key, extractor in (("commute", _extract_commute), ("charging", _extract_charging)):
        if v := extractor(text):
            s[key] = v
    bodies, seats = _extract_body_and_seats(text)
    if seats:
        s["seats"] = seats
    pts = _extract_powertrain(text)
    if (
        "纯电续航" in text
        and not pts
        and not s.get("powertrain")
        and not re.search("混动|插混|增程|DM-i", text, re.I)
    ):
        pts = ["纯电"]
    if (
        "燃油" in pts
        and not re.search("不要燃油|排除燃油|不考虑燃油", text)
        and "纯电" not in pts
        and not re.search(r"续航.{0,8}\d", text)
    ):
        s.pop("min_range_km", None)
        s.pop("strict_range", None)
        s.pop("直流快充", None)
        if "直流快充" in s.get("features", []):
            s["features"].remove("直流快充")
    if (
        bodies and not any(word in text for word in ("小型", "中型", "中大型", "大型", "紧凑", "微型"))
    ) or re.search("车身不限|不限车身|车型不限", text):
        s.pop("sizes", None)
    for key, name, items in (
        ("powertrain", "动力(?:类型)?", pts),
        ("body", "车身(?:形式|类型)?|车型", bodies),
        ("brands", "品牌", _extract_brands(text)),
    ):
        if re.search(rf"(?:{name}){CLEAR}|{CLEAR}(?:{name})", text):
            s.pop(key, None)
            s.pop("exclude_" + key, None)
        if not items:
            continue
        negative = [
            x
            for x in items
            if re.search(r"(?:不要|不考虑|排除|不选|不想要|不看|除了)" + re.escape(x), text, re.I)
        ]
        if negative:
            s["exclude_" + key] = list(dict.fromkeys(s.get("exclude_" + key, []) + negative))
            s[key] = [x for x in s.get(key, []) if x not in negative]
        positive = [x for x in items if x not in negative]
        if positive:
            if re.search(r"也可以|也行|也考虑|再加上", text):
                positive = list(dict.fromkeys(s.get(key, []) + positive))
            s[key] = positive
            if not negative:
                s.pop("exclude_" + key, None)
    if re.search(r"不限座|座位不限|取消座位", text):
        s.pop("seats", None)
    features = s.setdefault("features", [])
    for feature in _extract_features(text):
        if feature not in features:
            features.append(feature)
    for feature, pattern in (
        ("直流快充", "(?:直流)?快充"),
        ("L2辅助驾驶", "L2"),
        ("座椅通风", "(?:座椅)?通风"),
        ("四驱", "四驱"),
    ):
        if re.search(
            rf"(?:{CLEAR}|无需|不需要|不再要求)(?:支持)?{pattern}|{pattern}[：:]?{CLEAR}", text, re.I
        ):
            if feature in features:
                features.remove(feature)
            s.pop(feature, None)
        elif re.search(pattern, text, re.I) and not re.search(r"最好|优先|加分", text):
            s[feature] = True
    if re.search(r"前排(?:座椅)?通风", text):
        s["front_only"] = True
    if sizes := re.findall(r"微型|小型|紧凑型|中大型|中型|大型", text):
        s["sizes"] = sizes
    if re.search("尺寸不限|级别不限|不限级别", text):
        s.pop("sizes", None)
    if re.search("不限座位|座位不限制|不要求座位", text):
        s.pop("seats", None)
    if days := re.search(r"(?:每年|一年|年行驶)[^\d，。]{0,5}(\d{1,3})\s*天", text):
        if 1 <= int(days[1]) <= 366:
            s["days"] = int(days[1])
    for key, prefix in (("fuel_price", "油价"), ("power_price", "电价")):
        if rate := re.search(prefix + r"[^\d，。]{0,5}(\d+(?:\.\d+)?)", text):
            s[key] = float(rate[1])
    if period := re.search(r"([三五35])年(?:用车|持有|使用)?(?:成本|费用)", text):
        s["years"] = 3 if period[1] in "三3" else 5
        s["cost"] = True
    if count := re.search(r"(?<!\d)([一二两三四五六七八九十1-9]|10)\s*(?:款|辆|台|个车系)", text):
        s["count"] = (
            int(count[1])
            if count[1].isdigit()
            else "零一二三四五六七八九十".index(count[1].replace("两", "二"))
        )
    if re.search("用车成本|持有成本|使用成本|五年费用|三年费用", text):
        s["cost"] = True
    if re.search("不用算|不算成本|不考虑成本", text):
        s.pop("cost", None)
        if "用车成本测算" in features:
            features.remove("用车成本测算")


def _labels(s):
    labels = {}
    if "price_max" in s:
        prefix = (
            f"{s['price_min']:g}–" if "price_min" in s else ("< " if s.get("strict_price") else "≤ ")
        )
        labels["budget"] = f"{prefix}{s['price_max']:g} 万元"
    if "min_range_km" in s:
        labels["range"] = ("> " if s.get("strict_range") else "≥ ") + str(s["min_range_km"]) + " km"
    for key in ("commute", "charging", "seats"):
        if s.get(key):
            labels[key] = s[key]
    for key in ("powertrain", "body", "brands", "features", "sizes"):
        parts = list(s.get(key, [])) + ["排除" + v for v in s.get("exclude_" + key, [])]
        if parts:
            labels[key] = " / ".join(parts)
    return labels


def extract_requirement_profile(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """仅提取用户陈述。历史回答、工具推断和建议不写入筛选条件。"""
    users = [m["content"] for m in messages if m.get("role") == "user" and m.get("content", "").strip()]
    names = dict(
        budget="购车预算",
        range="标称续航",
        commute="行驶里程",
        charging="充电条件",
        powertrain="动力类型",
        body="车身形式",
        seats="座位需求",
        brands="关注品牌",
        features="关键诉求",
        sizes="级别",
    )
    s, previous = {}, {}
    for text in users:
        previous = _labels(s)
        _apply(s, text)
    labels = _labels(s)
    changed = [k for k in previous if previous[k] != labels.get(k)]
    fields = [
        dict(
            key=k,
            label=names[k],
            value=v,
            previous=previous.get(k) if k in changed else None,
            changed=k in changed,
        )
        for k, v in labels.items()
    ]
    return dict(
        has_profile=bool(fields),
        turn_count=len(users),
        fields=fields,
        changed_keys=changed,
        raw=dict(s, budget=labels.get("budget")),
    )
