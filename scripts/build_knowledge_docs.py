"""生成 AutoMind 多格式真实汽车技术文档知识库（PDF / Markdown / CSV / Excel / TXT）。

所有参数均严格取自已核实的 real_vehicles.json 及公开官方技术资料，
包含：
- 多页 PDF 汽车技术手册与配置差异表（含统一页眉页脚与规范表格，用于真实验证 PyMuPDF 解析、去页眉清洗、表格感知切分与页码引用）
- Markdown 充电补能与保养成本参考指南
- CSV / Excel 主流在售车型配置对比总表
- TXT 家庭购车动力与空间选购指导
- 单独存放于 tests/fixtures/ 的测试 5 专用 PDF 说明书（默认不预索引，供端到端实时上传验收）
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import settings

# 注册 Windows 系统中文字体，确保 PDF 中文字体可被 PyMuPDF 精准提取
FONT_NAME = "AutoMindCN"
for candidate in [
    Path(r"C:\Windows\Fonts\simhei.ttf"),
    Path(r"C:\Windows\Fonts\Deng.ttf"),
    Path(r"C:\Windows\Fonts\simsun.ttc"),
]:
    if candidate.exists():
        pdfmetrics.registerFont(TTFont(FONT_NAME, str(candidate)))
        break


def _styles():
    base = getSampleStyleSheet()
    title = ParagraphStyle(
        "CNTitle", parent=base["Title"], fontName=FONT_NAME, fontSize=17, leading=24, spaceAfter=10
    )
    h2 = ParagraphStyle(
        "CNH2", parent=base["Heading2"], fontName=FONT_NAME, fontSize=13, leading=18, spaceBefore=10, spaceAfter=6
    )
    body = ParagraphStyle(
        "CNBody", parent=base["BodyText"], fontName=FONT_NAME, fontSize=9.5, leading=15, spaceAfter=5
    )
    cell = ParagraphStyle(
        "CNCell", parent=base["BodyText"], fontName=FONT_NAME, fontSize=8, leading=11
    )
    return title, h2, body, cell


def _build_pdf(filepath: Path, header_text: str, title_text: str, sections: list[dict]) -> None:
    """生成带真实页眉、页脚页码与结构化参数表格的多页技术手册 PDF。"""
    title_s, h2_s, body_s, cell_s = _styles()

    def _on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont(FONT_NAME, 8)
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawString(18 * mm, A4[1] - 12 * mm, header_text)
        canvas.drawRightString(A4[0] - 18 * mm, 12 * mm, f"AutoMind 汽车技术资料库 · 第 {doc.page} 页")
        canvas.line(18 * mm, A4[1] - 14 * mm, A4[0] - 18 * mm, A4[1] - 14 * mm)
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(filepath),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=20 * mm,
        bottomMargin=18 * mm,
    )
    story = [Paragraph(title_text, title_s), Spacer(1, 4)]

    for idx, sec in enumerate(sections):
        if idx > 0 and sec.get("page_break"):
            story.append(PageBreak())
        story.append(Paragraph(sec["heading"], h2_s))
        for p in sec.get("paragraphs", []):
            story.append(Paragraph(p, body_s))
        if sec.get("table"):
            rows = []
            for r in sec["table"]:
                rows.append([Paragraph(str(c), cell_s) for c in r])
            col_count = len(rows[0])
            usable_w = A4[0] - 36 * mm
            col_widths = [usable_w / col_count] * col_count
            tbl = Table(rows, colWidths=col_widths, repeatRows=1)
            tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#94A3B8")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 4),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            story.append(Spacer(1, 4))
            story.append(tbl)
            story.append(Spacer(1, 6))

    doc.build(story, onFirstPage=_on_page, onLaterPages=_on_page)


def _load_real_vehicles() -> list[dict]:
    p = settings.vehicles_dir / "real_vehicles.json"
    return json.loads(p.read_text(encoding="utf-8"))


def _format_vehicle_section(v: dict) -> dict:
    highlights = json.loads(v["highlights_json"])
    comfort = json.loads(v["comfort_features_json"])
    adas = json.loads(v["adas_features_json"])
    pros = json.loads(v["pros_json"])
    cons = json.loads(v["cons_json"])

    rng = f"{int(v['range_km'])}km ({v['range_standard']})" if v["range_km"] else "无（非插电）"
    comp_rng = f"{int(v['comprehensive_range_km'])}km" if v["comprehensive_range_km"] else "不适用"
    fuel = f"{v['fuel_consumption_l_100km']}L/100km ({v['fuel_consumption_standard']})" if v["fuel_consumption_l_100km"] else "不适用（纯电）"
    elec = f"{v['electric_consumption_kwh_100km']}kWh/100km" if v["electric_consumption_kwh_100km"] else "不适用"
    batt = f"{v['battery_kwh']}kWh {v['battery_type'] or ''}" if v["battery_kwh"] else (v["battery_type"] or "暂无资料")
    fc = v["fast_charge_spec"] or ("支持直流快充" if v["fast_charge_supported"] else "不支持直流快充")
    sc = v["slow_charge_spec"] or "不适用"
    vtol = f"{v['vtol_kw']}kW 对外放电" if v["vtol_kw"] else "不支持外放电"

    paragraphs = [
        f"车型唯一标识：{v['vehicle_id']}；品牌：{v['brand']}；车系：{v['series']}；年款：{v['year']}款；具体配置版本：{v['trim']}。",
        f"官方指导价：{v['msrp_wan']:.2f} 万元（价格类型：{v['price_type']}）。级别与车身：{v['segment']} / {v['body_type']} / {v['seats']}座 / {v['drive_type']}。",
        f"动力与补能要点：动力类型为{v['powertrain_type']}；电池为{batt}；纯电续航{rng}；综合续航{comp_rng}；官方油耗{fuel}；官方电耗{elec}；直流快充能力：{fc}；交流慢充：{sc}；对外放电：{vtol}。",
        f"核心配置与卖点：{'、'.join(highlights)}。舒适配置包括：{'、'.join(comfort)}。智能辅助驾驶配置包括：{'、'.join(adas)}。",
        f"客观优势：{'；'.join(pros)}。版本限制与注意事项：{'；'.join(cons)}。",
        f"官方公开数据来源：{v['source_url']}（采集核验日期：{v['collected_at']}）。",
    ]
    table = [
        ["参数项", "官方规格", "参数项", "官方规格"],
        ["长×宽×高(mm)", f"{v['length_mm']}×{v['width_mm']}×{v['height_mm']}", "轴距(mm)", f"{v['wheelbase_mm']} mm"],
        ["系统功率/扭矩", f"{v['system_power_kw'] or '暂无'}kW / {v['system_torque_nm'] or '暂无'}N·m", "0-100km/h", f"{v['zero_to_hundred_s'] or '暂无'} 秒"],
        ["电池容量与类型", batt, "纯电/综合续航", f"{rng} / {comp_rng}"],
        ["直流快充规格", fc, "官方能耗", f"油:{fuel} | 电:{elec}"],
    ]
    return {
        "heading": f"{v['brand']} {v['series']} {v['year']}款 {v['trim']}（指导价 {v['msrp_wan']:.2f}万元）",
        "paragraphs": paragraphs,
        "table": table,
        "page_break": True,
    }


def generate_all_docs() -> list[Path]:
    settings.ensure_dirs()
    vehicles = _load_real_vehicles()
    created: list[Path] = []

    # 1. PDF 1: 比亚迪主力车型技术手册（刻意排除海豹06 DM-i，留作测试 5 实时上传文档）
    byd_vs = [v for v in vehicles if v["brand"] == "比亚迪" and v["series"] != "海豹06 DM-i"]
    byd_sections = [
        {
            "heading": "比亚迪 2024-2025 款主力新能源车型版本配置差异总览",
            "paragraphs": [
                "本手册依据比亚迪汽车官方公开配置资料整理，重点阐明同车系不同配置版本在直流快充、DiPilot L2 级智能辅助驾驶、前排座椅通风加热及 VTOL 外放电方面的关键差异，防止选车时混淆配置版本。",
                "重点版本差异提示（务必核实具体款型）：",
                "1. 比亚迪秦PLUS DM-i 荣耀版 55KM 领先型（7.98万元）仅配备 3.3kW 交流慢充，不支持直流快充，也不配备 L2 级辅助驾驶与前排座椅加热；而 120KM 超越型（11.58万元）升级 18.32kWh 电池，支持 17kW 直流快充（30%-80%约30分钟）、3.3kW VTOL 对外放电与前排座椅加热。",
                "2. 比亚迪宋PLUS DM-i 2025款 75KM 豪华型（13.58万元）采用第五代 DM 技术与后四连杆悬架，但明确不支持直流快充（仅3.3kW慢充），且缺失 DiPilot L2 级辅助驾驶与前排座椅通风/加热；如需要 26kW 直流快充、6kW 外放电、L2 级智驾及前排座椅通风加热，需选择 112KM 尊荣型（15.58万元）或更高版本。",
                "3. 比亚迪宋Pro DM-i 2025款 75KM 领先型（11.28万元）同样不支持直流快充且无 L2 智驾；115KM 超越型（12.28万元）开始标配 18kW 直流快充与 DiPilot L2 辅助驾驶。",
            ],
            "table": [
                ["车型与具体版本", "指导价(万)", "纯电续航", "直流快充", "L2智驾", "前排座椅通风/加热"],
                ["秦PLUS DM-i 55KM领先型", "7.98", "55km(NEDC)", "不支持", "无", "无"],
                ["秦PLUS DM-i 120KM超越型", "11.58", "120km(NEDC)", "支持(17kW)", "无", "仅前排加热"],
                ["宋Pro DM-i 75KM领先型", "11.28", "75km(CLTC)", "不支持", "无", "无"],
                ["宋Pro DM-i 115KM超越型", "12.28", "115km(CLTC)", "支持(18kW)", "标配", "无"],
                ["宋PLUS DM-i 75KM豪华型", "13.58", "75km(CLTC)", "不支持", "无", "无"],
                ["宋PLUS DM-i 112KM尊荣型", "15.58", "112km(CLTC)", "支持(26kW)", "标配", "标配通风+加热"],
                ["元PLUS 荣耀版 430KM领先型", "11.98", "430km(CLTC)", "支持(70kW)", "无", "无"],
                ["元PLUS 荣耀版 510KM超越型", "13.98", "510km(CLTC)", "支持(80kW)", "标配", "无"],
            ],
            "page_break": False,
        }
    ] + [_format_vehicle_section(v) for v in byd_vs]
    p1 = settings.documents_dir / "比亚迪_新能源主力车型技术手册与配置差异_2024_2025.pdf"
    _build_pdf(p1, "比亚迪汽车公开技术资料汇编（2024-2025款）", "比亚迪新能源主力车型技术手册与配置差异", byd_sections)
    created.append(p1)

    # 2. PDF 2: 吉利/奇瑞/长安/长城 国产主力SUV技术手册
    cn_brands = {"吉利", "奇瑞", "长安", "长城"}
    cn_vs = [v for v in vehicles if v["brand"] in cn_brands]
    cn_sections = [
        {
            "heading": "国产主流家用 SUV 配置差异与选型要点（吉利/奇瑞/长安/长城）",
            "paragraphs": [
                "本手册整理吉利银河E5、吉利星越L、奇瑞风云T9、长安深蓝S07及长城哈弗猛龙的官方公开技术规格与版本差异。",
                "重点版本差异核验：",
                "1. 吉利银河E5 2024款 440km 启航版（10.98万元）虽全系支持直流快充（30%-80%约20分钟）与 Flyme Auto 车机，但明确缺失 L2 级智能辅助驾驶、前排座椅通风/加热和全景天窗；而 530km 探索+版（13.58万元）标配 60.22kWh 神盾短刀电池、L2 级智能辅助驾驶、前排座椅通风加热、全景天窗与电动尾门，是 14 万元以内兼顾大空间、长续航与高舒适配置的热门选择。",
                "2. 奇瑞风云T9 2024款 120长续航标准型（12.99万元）已标配 41kW 直流快充与 6.6kW 外放电，但不含 L2 级智驾与座椅通风加热；120长续航舒适型（14.29万元）补齐前排座椅通风加热、L2 智驾、全景天窗与电动尾门。",
                "3. 长安深蓝S07 2024款 215Max 增程版（14.99万元）拥有 2900mm 越级轴距、215km CLTC 纯电续航、3C 快充（15分钟）及前排座椅通风加热，完美契合 15 万预算、有家充且兼顾长途高速的大空间需求。",
            ],
            "table": [
                ["车型与版本", "指导价(万)", "动力/轴距", "续航(标准)", "直流快充", "L2与座椅通风"],
                ["吉利银河E5 440km启航版", "10.98", "纯电/2750mm", "440km(CLTC)", "支持(20分钟)", "无L2 / 无通风"],
                ["吉利银河E5 530km探索+版", "13.58", "纯电/2750mm", "530km(CLTC)", "支持(20分钟)", "标配L2+通风加热"],
                ["奇瑞风云T9 120标准型", "12.99", "插混/2770mm", "120km(CLTC)", "支持(41kW)", "无L2 / 无通风"],
                ["奇瑞风云T9 120舒适型", "14.29", "插混/2770mm", "120km(CLTC)", "支持(41kW)", "标配L2+通风加热"],
                ["长安深蓝S07 215Max增程版", "14.99", "增程/2900mm", "215km(CLTC)", "支持(3C/15分)", "标配L2+通风加热"],
                ["哈弗猛龙 Hi4 102探索版", "16.58", "四驱插混/2738mm", "102km(NEDC)", "支持(33kW)", "标配L2+通风加热"],
            ],
            "page_break": False,
        }
    ] + [_format_vehicle_section(v) for v in cn_vs]
    p2 = settings.documents_dir / "吉利奇瑞长安长城_国产主力SUV技术参数与配置手册_2024.pdf"
    _build_pdf(p2, "国产主流SUV公开技术资料汇编（2024款）", "吉利/奇瑞/长安/长城 主力车型技术参数与配置手册", cn_sections)
    created.append(p2)

    # 3. PDF 3: 新势力与特斯拉技术白皮书
    ev_brands = {"小鹏", "理想", "蔚来", "小米", "特斯拉"}
    ev_vs = [v for v in vehicles if v["brand"] in ev_brands]
    ev_sections = [
        {
            "heading": "智能电动新势力与特斯拉 2024 款三电及智驾技术资料汇总",
            "paragraphs": [
                "本白皮书涵盖小鹏 MONA M03、小鹏 G6、理想 L6、蔚来 ET5T、小米 SU7 以及特斯拉 Model 3 / Model Y 的核心三电架构、补能速度、辅助驾驶硬件等级与版本差异。",
                "关键技术差异：小米 SU7 标准版（21.59万）与 Pro 版（24.59万）采用 400V 电压平台，仅 Max 版（29.99万）搭载 871V 碳化硅高压平台与空气悬架；小鹏 G6 全系标配全域 800V 高压平台；理想 L6 Pro（24.98万）搭载 AD Pro 高速 NOA 且无车载冰箱，Max 版（27.98万）升级激光雷达城市 NOA 与冷暖压缩机冰箱；特斯拉全系不支持 VTOL 对外放电功能。",
            ],
            "table": [
                ["车型版本", "指导价(万)", "电池(kWh)", "续航(CLTC)", "快充/换电", "智驾等级"],
                ["小鹏MONA M03 515版", "11.98", "51.8", "515km", "400V(26分钟)", "基础L2+自动泊车"],
                ["小鹏MONA M03 620版", "12.98", "62.2", "620km", "400V(26分钟)", "基础L2+座椅通风"],
                ["小鹏G6 580 Plus", "17.99", "66.0", "580km", "800V(20分钟)", "高速NGP"],
                ["小米SU7 标准版", "21.59", "73.6", "700km", "400V(25分钟)", "高速NOA"],
                ["特斯拉Model Y 后驱", "24.99", "60.0", "554km", "170kW超充", "基础AP(L2)"],
                ["理想L6 Pro", "24.98", "36.8(增程)", "212km纯电", "75kW(20分钟)", "AD Pro高速NOA"],
                ["蔚来ET5T 75kWh", "29.80", "75.0", "530km", "3分钟换电+140kW", "激光雷达NOP+"],
            ],
            "page_break": False,
        }
    ] + [_format_vehicle_section(v) for v in ev_vs]
    p3 = settings.documents_dir / "新势力与特斯拉_三电架构与智驾技术白皮书_2024.pdf"
    _build_pdf(p3, "新势力与特斯拉公开技术白皮书（2024款）", "新势力纯电/增程与特斯拉三电及智驾技术白皮书", ev_sections)
    created.append(p3)

    # 4. PDF 4: 合资与豪华品牌技术资料
    jv_brands = {"大众", "丰田", "本田", "日产", "宝马", "奔驰", "奥迪"}
    jv_vs = [v for v in vehicles if v["brand"] in jv_brands]
    jv_sections = [
        {
            "heading": "合资与豪华品牌主流家用/商务车型技术参数汇编（2024款）",
            "paragraphs": [
                "本手册收录大众（朗逸、帕萨特、ID.4 CROZZ）、丰田（凯美瑞双擎、RAV4荣放、赛那SIENNA）、本田（CR-V 燃油/e:HEV）、日产（轩逸）以及德系豪华三强（宝马 325Li、奔驰 C 260 L、奥迪 A4L）的官方参数、WLTC 综合油耗、空间轴距与维保特性。",
                "合资与豪华车型购车提示：丰田/本田油电混动（HEV）无需外接充电即可实现 4.2–5.7L/100km 低油耗，但属于蓝牌非插电混动，无法利用家用充电桩享受夜间低谷电价；大众 ID.4 CROZZ 纯享限量版（14.99万）为原生后驱纯电平台，底盘扎实并配物理遮阳帘，但 442km 续航相对国产同价位纯电 SUV 偏短。",
            ],
            "table": [
                ["车型版本", "指导价(万)", "动力类型", "轴距(mm)", "官方油耗/续航"],
                ["大众朗逸 1.5L得逸版", "12.09", "燃油", "2688", "5.92L/100km(WLTC)"],
                ["日产轩逸 1.6L悦享版", "12.99", "燃油", "2712", "5.57L/100km(WLTC)"],
                ["大众ID.4 CROZZ 纯享限量版", "14.99", "纯电", "2765", "442km(CLTC)"],
                ["丰田凯美瑞 双擎2.0HG尊贵版", "19.98", "油电混动", "2825", "4.20L/100km(WLTC)"],
                ["本田CR-V e:HEV 智尚版", "20.99", "油电混动", "2701", "5.49L/100km(WLTC)"],
                ["丰田赛那 2.5L混动舒适版", "29.98", "油电混动MPV", "3060", "5.66L/100km(WLTC)"],
                ["宝马3系 325Li M运动套装", "34.99", "燃油", "2961", "6.90L/100km(WLTC)"],
                ["奔驰C级 C 260 L 运动轿车", "35.50", "燃油(48V)", "2954", "6.35L/100km(WLTC)"],
            ],
            "page_break": False,
        }
    ] + [_format_vehicle_section(v) for v in jv_vs]
    p4 = settings.documents_dir / "合资与豪华品牌_主流车型技术资料汇编_2024.pdf"
    _build_pdf(p4, "合资与豪华品牌公开技术资料（2024款）", "大众/丰田/本田/日产/BBA 主流车型技术资料汇编", jv_sections)
    created.append(p4)

    # 5. Markdown: 充电补能与家充指南
    md_charge = settings.documents_dir / "新能源与燃油车充电补能及家用充电桩指南.md"
    md_charge.write_text(
        """# 新能源汽车充电补能与家用充电桩使用指南

来源：AutoMind 整理自国家电网充电服务公开规范及主流车企官方用户手册（核验日期：2026-12-17）

## 1. 家用交流充电桩（AC 7kW）适用分析

拥有固定车位并安装 7kW 交流家用充电桩，是新能源汽车使用成本最低的核心前提：
- **补能速度**：7kW 交流慢充每小时约补能 6–7 kWh，夜间 8 小时谷电可充入 48–56 kWh，足以将比亚迪元PLUS、吉利银河E5、小鹏MONA M03、长安深蓝S07、宋PLUS DM-i 等绝大多数车型的电池充满。
- **电价假设参考（各地以当地电网政策为准，属估算基准）**：多数城市居民峰谷电价的夜间谷电约 **0.35–0.55 元/kWh**（默认常规居民电价估算约 **0.60 元/kWh**），公共直流快充含服务费通常在 **1.0–1.8 元/kWh**。
- **日通勤 60 公里场景测算逻辑**：按百公里电耗 13–15 kWh 计算，日均耗电仅约 8–9 kWh，家充每公里电费不到 0.1 元，远低于燃油车约 0.5–0.65 元/公里的油费。

## 2. 直流快充（DC）与电压平台差异

| 平台/车型代表 | 典型快充功率与时间 | 适用长途高速场景评估 |
| :--- | :--- | :--- |
| 入门插混无快充版本（秦PLUS 55KM、宋PLUS 75KM、宋Pro 75KM、海豹06 80KM） | 仅支持 3.3kW 交流慢充，不支持直流快充 | 家充日常通勤没问题；高速直接烧油即可，但服务区无法使用直流快充桩补电 |
| 中高配插混/增程快充版本（宋PLUS 112KM 26kW、风云T9 41kW、深蓝S07 3C、理想L6 75kW） | 30%-80% 约 15–25 分钟 | 兼具纯电通勤与高速随时加油/快充的双向灵活性 |
| 主流 400V 纯电车型（银河E5、元PLUS、MONA M03、小米SU7标准版） | 30%-80% 约 20–30 分钟 | 适合偶尔跑高速（单程 300–500km 中途补能一次） |
| 全域 800V 高压平台（小鹏G6、小米SU7 Max） | 10%-80% 约 15–20 分钟 | 高频长途纯电出行的优选架构 |
| 换电补能体系（蔚来 ET5T） | 约 3 分钟自动换电 + 直流快充 | 换电网络覆盖沿线高速补能体验接近加油 |

## 3. 续航测试标准与实际达成率提醒

- **CLTC 工况**（中国轻型汽车行驶工况）偏城市中低速，通常高于 WLTC 工况约 10%–18%。
- **高速 110–120km/h 或冬季低温（0℃以下）**：纯电车实际续航通常为 CLTC 标称值的 **65%–78%**（配备热泵空调车型如比亚迪元PLUS、小鹏G6、小米SU7 在低温下衰减更小）。
- **插电混动与增程车型**：有家充且日均通勤 60km 时，若纯电续航 ≥ 110km（如宋PLUS 112KM、风云T9 120km、深蓝S07 215km），日常通勤可实现 **80%–90% 纯电行驶**，仅在长途高速切入油电混动模式，兼具低成本与零续航焦虑。
""",
        encoding="utf-8",
    )
    created.append(md_charge)

    # 6. Markdown: 保养周期与五年用车成本参考
    md_cost = settings.documents_dir / "主流车型保养周期与五年用车成本参考手册.md"
    md_cost.write_text(
        """# 汽车保养周期与五年综合持有成本（TCO）参考手册

来源：AutoMind 综合各品牌官方保养建议与行业常见测算口径整理（核验日期：2026-12-17）

## 1. 不同动力类型的典型保养差异

| 动力类型 | 常见首保与保养周期 | 主要保养项目 | 年均常规保养参考（估算值，视地区4S店而定） |
| :--- | :--- | :--- | :--- |
| 纯电动（BEV） | 约 10000–20000 公里或 12 个月 | 三电检测、空调滤芯、刹车油/齿轮油（按里程） | 约 500–900 元/年 |
| 插电混动 / 增程（PHEV/EREV） | 发动机里程或 7500–10000 公里 / 12 个月 | 机油、机滤、空滤及三电系统检查 | 约 1000–1600 元/年 |
| 油电混动（HEV） | 10000 公里或 6–12 个月 | 机油、机滤、混动系统冷却液检查 | 约 1200–1800 元/年 |
| 传统燃油（ICE） | 5000–10000 公里或 6–12 个月 | 机油机滤、火花塞、变速箱油等 | 普通合资约 1500–2200 元/年；豪华品牌 BBA 约 3500–5500 元/年 |

## 2. 购车总支出 vs 净持有成本（防止重复计算折旧）

在进行三年或五年用车成本测算时，必须严格区分两个概念：
1. **五年总现金支出** = 购车价格 + 5 年总能耗费（油费 + 电费） + 5 年保险费 + 5 年保养费 + 5 年停车及其他固定费用。
2. **五年实际净持有成本（扣除残值）** = 五年总现金支出 - 第 5 年预计二手车残值。
   等价于：**车辆折旧额（购车价 - 残值） + 5 年使用费用总和**。
   **注意**：绝对不能同时把“购车全款”和“折旧额”叠加计算，否则会导致重复计算折旧。

## 3. 保险与新能源购置税政策说明（估算参数，支持用户自定义）

- **车辆购置税**：传统燃油车与油电混动（非插电）常规按不含税车价 10% 征收（约车价 ÷ 1.13 × 10%）；符合工信部减免目录的新能源汽车（纯电、插电混动、增程）按现行政策享有免征或限额减免优惠（具体以开票当年国家税务政策为准，系统支持用户自定义税率或减免上限）。
- **年度商业险+交强险参考（估算值）**：10–15 万元级家用车约 3800–5000 元/年（新能源车首年通常略高于同价位燃油车约 500–1000 元，次年未出险后递减）；20–30 万元级约 5500–7500 元/年；30 万元以上豪华车约 7500–10000 元/年。
""",
        encoding="utf-8",
    )
    created.append(md_cost)

    # 7. CSV: 热门家用新能源 SUV 配置对比表
    csv_path = settings.documents_dir / "2024_2025热门家用新能源SUV配置对比表.csv"
    suv_nevs = [v for v in vehicles if v["body_type"] == "SUV" and v["powertrain_type"] in ("纯电", "插电混动", "增程")]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["车辆ID", "品牌", "车系", "年款", "配置版本", "官方指导价(万)", "动力类型", "轴距(mm)", "纯电续航(km)", "续航标准", "直流快充", "官方油耗(L)", "官方电耗(kWh)"])
        for v in suv_nevs:
            w.writerow([
                v["vehicle_id"], v["brand"], v["series"], v["year"], v["trim"], v["msrp_wan"],
                v["powertrain_type"], v["wheelbase_mm"], v["range_km"] or "暂无资料", v["range_standard"] or "暂无资料",
                v["fast_charge_spec"] or "不支持", v["fuel_consumption_l_100km"] or "不适用",
                v["electric_consumption_kwh_100km"] or "暂无资料",
            ])
    created.append(csv_path)

    # 8. Excel: 全库主流在售车型核心参数总表
    xlsx_path = settings.documents_dir / "中国市场主流在售车型核心参数总表_2024_2025.xlsx"
    df_rows = []
    for v in vehicles:
        if v["series"] == "海豹06 DM-i":
            continue
        df_rows.append({
            "车辆ID": v["vehicle_id"],
            "品牌": v["brand"],
            "车系": v["series"],
            "年款": v["year"],
            "具体配置": v["trim"],
            "官方指导价(万元)": v["msrp_wan"],
            "动力类型": v["powertrain_type"],
            "车身形式": v["body_type"],
            "级别": v["segment"],
            "座位数": v["seats"],
            "轴距(mm)": v["wheelbase_mm"],
            "纯电续航(km)": v["range_km"],
            "续航标准": v["range_standard"],
            "直流快充": v["fast_charge_spec"] or "不支持",
            "数据来源": v["source_url"],
        })
    pd.DataFrame(df_rows).to_excel(xlsx_path, index=False, sheet_name="主流车型参数总表")
    created.append(xlsx_path)

    # 9. TXT: 家庭购车动力类型与空间选购参考
    txt_path = settings.documents_dir / "家庭购车动力类型与空间尺寸选购参考.txt"
    txt_path.write_text(
        """家庭购车动力类型与空间尺寸选购参考（AutoMind 购车顾问知识库）
来源：AutoMind 汽车选购方法论整理（2026-12-17）

一、按充电条件与出行场景选择动力类型
1. 家里有充电桩 + 每天通勤 40-80 公里 + 偶尔跑高速：
   - 首选「插电混动（PHEV）」或「增程（EREV）」：例如比亚迪宋Pro DM-i 115KM、宋PLUS DM-i 112KM、奇瑞风云T9、长安深蓝S07 215Max、理想L6。工作日全部用家充纯电通勤，成本极低；节假日长途高速可直接加油，完全无排队充电焦虑。
   - 次选「长续航纯电（BEV，CLTC ≥ 500km）」：例如吉利银河E5 530km探索+版、比亚迪元PLUS 510KM、小鹏MONA M03 620版、小鹏G6、小米SU7、特斯拉Model Y。保养更省心、驾乘最静谧，只要单程高速在 350–450km 内且接受中途 20–30 分钟快充即非常适合。
2. 家里无充电桩 + 高频长途或充电不便：
   - 首选「油电混动（HEV）」（如丰田凯美瑞双擎、RAV4双擎、本田CR-V e:HEV、吉利星越L智擎）或成熟燃油车，避免频繁外充困扰。

二、家用大空间核心衡量指标
1. 轴距参考：紧凑型家用 SUV 轴距 ≥ 2720mm（如银河E5 2750mm、宋PLUS 2765mm、风云T9 2770mm）即可保证充裕后排腿部空间；中型 SUV 轴距 ≥ 2850mm（如深蓝S07 2900mm、小鹏G6 2890mm、Model Y 2890mm、理想L6 2920mm）可提供越级宽适体验。
2. 车宽与横向舒适性：后排需要安装儿童安全座椅或偶坐三人时，车宽 ≥ 1890mm（如银河E5 1901mm、风云T9 1930mm、深蓝S07 1930mm）体验明显更从容。
3. 多孩家庭（6-7座刚需）：优先选择 3000mm 以上轴距的中大型 MPV（如丰田赛那SIENNA、腾势D9 DM-i）。
""",
        encoding="utf-8",
    )
    created.append(txt_path)

    # 10. 测试 5 专用独立上传文档（不放入 data/documents，存放在 tests/fixtures/）
    seal_vs = [v for v in vehicles if v["series"] == "海豹06 DM-i"]
    seal_sections = [
        {
            "heading": "比亚迪 海豹06 DM-i 2024款 官方用户技术手册（测试上传专用）",
            "paragraphs": [
                "本手册专为比亚迪海洋网 2024款 海豹06 DM-i 中型插电混动轿车编制，完整涵盖 80KM 尊贵型（10.98万元）与 120KM 尊荣型（11.98万元）的第五代 DM 混动系统技术参数、充电规范、悬架结构与保养周期。",
                "核心技术亮点：海豹06 DM-i 搭载比亚迪第五代 DM 超级混动系统，1.5L 发动机最高热效率达 46.06%，配合 65L 大油箱与高效 EHS 电混系统，官方宣称满油满电综合续航可达 2100 公里（CLTC/NEDC 综合口径）。底盘采用前麦弗逊 + 后全新 E 型四连杆独立悬架，轴距达到 2790 mm。",
                "版本配置关键差异核查：80KM 尊贵型（10.98万元）电池容量 10.08kWh，不支持直流快充，仅配备 3.3kW 交流慢充；120KM 尊荣型（11.98万元）升级 15.87kWh 刀片电池，支持 23kW 直流快充（30%-80%约25分钟）与 6.6kW 交流慢充，并标配 DiPilot L2 级智能辅助驾驶与全景天窗。",
                "官方保养提醒：海豹06 DM-i 首保为购车后 6 个月或 HEV 行驶 3500 公里（以先到为准），常规保养周期为每 12 个月或 HEV 里程 7500 公里，机油规格推荐 0W-20 全合成机油。",
            ],
            "table": [
                ["配置项目", "80KM 尊贵型 (10.98万)", "120KM 尊荣型 (11.98万)"],
                ["纯电续航 (CLTC)", "80 km", "120 km"],
                ["电池容量 (磷酸铁锂)", "10.08 kWh", "15.87 kWh"],
                ["直流快充", "不支持", "支持 23kW (30%-80%约25分钟)"],
                ["交流慢充", "3.3 kW", "6.6 kW"],
                ["辅助驾驶", "定速巡航 + 360影像", "DiPilot L2 级智能辅助驾驶"],
                ["轴距 / 悬架", "2790 mm / 后四连杆独立悬架", "2790 mm / 后四连杆独立悬架"],
            ],
            "page_break": False,
        }
    ] + [_format_vehicle_section(v) for v in seal_vs]
    test_pdf = settings.project_root / "tests" / "fixtures" / "比亚迪_海豹06_DM-i_2024款_用户技术手册.pdf"
    test_pdf.parent.mkdir(parents=True, exist_ok=True)
    _build_pdf(
        test_pdf,
        "比亚迪海洋网 海豹06 DM-i 2024款 技术手册",
        "比亚迪 海豹06 DM-i 2024款 用户技术手册与配置指南",
        seal_sections,
    )

    return created


if __name__ == "__main__":
    docs = generate_all_docs()
    print(f"GENERATED_KB_DOCS={len(docs)}")
    for d in docs:
        print(f" - {d.name} ({d.stat().st_size} bytes)")
