"""AutoMind 自动化单元测试与 API 集成测试（pytest）。

覆盖：
- 8 大真实工具参数校验、参数化 SQLite 查询、成本计算、购车预算、车型对比、硬约束评分、知识库状态
- RAG 文档加载、清洗（去页眉+单位统一）、表格感知切分（表头保留）
- FastAPI 接口路由与健康检查、车型库分页筛选、对比、成本计算、RAG 检索实验室
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import settings
from backend.main import app
from backend.rag.cleaner import clean_pages
from backend.rag.loader import RawPage, load_document
from backend.rag.splitter import split_cleaned_pages
from backend.tools.car_tools import (
    compute_ownership_cost,
    compute_purchase_budget,
    compute_ranked_vehicles,
    compute_vehicle_comparison,
    fetch_kb_status,
    fetch_vehicle_by_id,
    query_cars_db,
)

client = TestClient(app)


def test_health_and_safe_config():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["service"] == "AutoMind"
    assert "api_key" not in json.dumps(data).lower().replace("api_key_configured", "")
    assert data["knowledge_base"]["vehicle_count"] >= 40
    assert data["knowledge_base"]["vector_count"] > 0


def test_tool1_search_cars_constraints():
    rows, total = query_cars_db(price_max=15.0, body_type="SUV", powertrain_type="新能源")
    assert total >= 5
    assert all(r["msrp_wan"] <= 15.0 for r in rows)
    assert all(r["body_type"] == "SUV" for r in rows)

    # 边界条件：5万元 7座 纯电 800km -> 必为 0，不可返回假数据
    empty_rows, empty_total = query_cars_db(
        price_max=5.0, seats=7, powertrain_type="纯电", min_range_km=800
    )
    assert empty_total == 0
    assert empty_rows == []


def test_tool3_vehicle_details_precision():
    v1 = fetch_vehicle_by_id("byd_song_plus_dmi_2025_75_haohua")
    v2 = fetch_vehicle_by_id("byd_song_plus_dmi_2025_112_zunrong")
    assert v1 is not None and v2 is not None
    assert v1["msrp_wan"] == 13.58 and v1["fast_charge_supported"] is False
    assert v2["msrp_wan"] == 15.58 and v2["fast_charge_supported"] is True


def test_tool4_ownership_cost_exact_fuel_and_no_double_depreciation():
    # 测试4 精确核验：20000km * 7L/100km * 8元 = 11200元
    res = compute_ownership_cost(
        annual_km=20000,
        fuel_consumption_l_100km=7.0,
        fuel_price_per_l=8.0,
        powertrain_type="燃油",
        annual_insurance=0,
        annual_maintenance=0,
        annual_parking=0,
    )
    assert res["annual_breakdown_yuan"]["fuel_cost"] == 11200.0

    # 核验净持有成本 = 折旧 + 5年使用费（避免重复叠加购车款与折旧）
    phev = compute_ownership_cost(
        vehicle_id="byd_song_plus_dmi_2025_112_zunrong",
        daily_km=60,
        driving_days_per_year=300,
        ev_drive_ratio=0.8,
        years=5,
        residual_value_rate=0.5,
    )
    my = phev["multi_year_summary_yuan"]
    assert abs(my["target_net_holding_cost"] - (my["target_depreciation"] + my["target_operating_cost"])) < 0.05
    assert my["target_total_cash_outflow"] > my["target_net_holding_cost"]


def test_tool5_compare_vehicles():
    comp = compute_vehicle_comparison([
        "geely_galaxy_e5_2024_530_tansuo_plus",
        "byd_song_plus_dmi_2025_112_zunrong",
        "changan_deepal_s07_2024_215max_erev",
    ])
    assert len(comp["vehicles"]) == 3
    assert len(comp["dimensions"]) >= 12
    assert len(comp["charts"]["radar"]["series"]) == 3
    assert len(comp["charts"]["cost_5y_bar"]) == 3


def test_tool6_purchase_budget():
    b = compute_purchase_budget(
        total_budget_wan=15.0,
        bare_car_price_wan=13.58,
        down_payment_ratio=0.3,
        loan_term_months=36,
        annual_interest_rate=0.036,
        is_nev_tax_exempt=True,
    )
    assert b["down_payment_yuan"] == pytest.approx(40740.0, abs=1.0)
    assert b["loan_amount_yuan"] == pytest.approx(95060.0, abs=1.0)
    assert b["monthly_payment_yuan"] > 2700
    assert b["purchase_tax_yuan"] == 0.0
    assert b["is_over_budget_cash"] is False


def test_tool7_rank_vehicles_hard_constraints():
    ranked = compute_ranked_vehicles(
        max_price_wan=15.0,
        powertrain_types=["纯电", "插电混动", "增程"],
        body_types=["SUV"],
        require_fast_charge=True,
        top_n=5,
    )
    assert ranked["eligible_count"] >= 3
    for item in ranked["ranked"]:
        assert item["msrp_wan"] <= 15.0
        assert item["fast_charge_supported"] is True
        assert "total_score" in item and "dimension_scores" in item

    # 不可能条件：绝不擅自放宽约束
    empty = compute_ranked_vehicles(max_price_wan=5.0, min_seats=7, min_range_km=800)
    assert empty["eligible_count"] == 0
    assert empty["ranked"] == []


def test_tool8_kb_status():
    st = fetch_kb_status()
    assert st["vehicle_count"] >= 40
    assert st["brand_count"] >= 15
    assert st["document_count"] >= 9
    assert st["vector_count"] >= 100


def test_rag_cleaning_and_table_aware_splitting():
    pages = [
        RawPage(page=1, text="重复页眉示例\n比亚迪 宋PLUS DM-i 2025款 功率 160 kw 电池 18.3 kwh\n第 1 页"),
        RawPage(page=2, text="重复页眉示例\n| 车型 | 指导价 | 直流快充 |\n| --- | --- | --- |\n" + "\n".join(f"| 版本{i} | {10+i}万 | 支持 |" for i in range(20)) + "\n第 2 页"),
        RawPage(page=3, text="重复页眉示例\n续航 112 km 油耗 4.95 l/100km\n第 3 页"),
    ]
    cleaned = clean_pages(pages, "比亚迪_宋PLUS_2025.pdf")
    assert cleaned.stats["removed_header_footer_lines"] >= 3
    assert "160kW" in cleaned.pages[0].text
    assert "18.3kWh" in cleaned.pages[0].text
    assert "重复页眉示例" not in cleaned.pages[1].text

    chunks = split_cleaned_pages(
        cleaned.pages,
        doc_id="doc_unit_test",
        source="比亚迪_宋PLUS_2025.pdf",
        doc_meta=cleaned.inferred_meta,
        chunk_size=260,
        chunk_overlap=40,
        split_strategy="table_aware",
    )
    table_chunks = [c for c in chunks if c.page == 2]
    assert len(table_chunks) >= 2
    # 每个表格子片段都必须保留表头，避免参数与车型脱节
    for tc in table_chunks:
        assert "| 车型 | 指导价 | 直流快充 |" in tc.content


def test_api_endpoints_integration():
    r_veh = client.get("/api/vehicles?brand=比亚迪&page_size=5")
    assert r_veh.status_code == 200
    assert r_veh.json()["data"]["total"] >= 8

    r_cost = client.post("/api/cost", json={"annual_km": 20000, "fuel_consumption_l_100km": 7, "fuel_price_per_l": 8, "powertrain_type": "燃油", "annual_insurance": 0, "annual_maintenance": 0, "annual_parking": 0})
    assert r_cost.status_code == 200
    assert r_cost.json()["data"]["annual_breakdown_yuan"]["fuel_cost"] == 11200.0

    r_docs = client.get("/api/knowledge/documents")
    assert r_docs.status_code == 200
    assert len(r_docs.json()["data"]) >= 9


def test_all_vehicles_have_real_cached_photos():
    import hashlib

    rows, total = query_cars_db(limit=200)
    assert total >= 100
    seen_urls: set[str] = set()
    seen_hashes: set[str] = set()
    for v in rows:
        url = v.get("image_url") or ""
        assert url.startswith("/static/images/") and url.endswith(".jpg"), f"Missing real jpg for {v['vehicle_id']}: {url}"
        local_file = settings.images_dir / Path(url).name
        assert local_file.exists() and local_file.stat().st_size > 4000
        seen_urls.add(url)
        seen_hashes.add(hashlib.md5(local_file.read_bytes()).hexdigest())
    assert len(seen_urls) == len(rows), "Every vehicle trim must have a distinct image_url"
    assert len(seen_hashes) == len(rows), "Every vehicle trim must have a distinct photo file content"


def test_batch_tools_cost_and_details():
    from backend.tools.car_tools import calculate_ownership_cost, get_vehicle_details

    ids_csv = "geely_galaxy_e5_2024_530_tansuo_plus,byd_song_plus_dmi_2025_112_zunrong,changan_deepal_s07_2024_215max_erev"
    det = json.loads(get_vehicle_details.invoke({"vehicle_id": ids_csv}))
    assert det["found"] is True and det["count"] == 3

    cost = json.loads(calculate_ownership_cost.invoke({"vehicle_ids": ids_csv, "daily_km": 60, "driving_days_per_year": 300}))
    assert cost["batch_count"] == 3
    assert all("yearly_curve" not in r for r in cost["results"])


def test_dynamic_requirement_profile_multi_turn():
    from backend.agents.profile_extractor import extract_requirement_profile

    msgs = [
        {"role": "user", "content": "我预算15万元，每天上下班通勤60公里，家里有充电桩，偶尔跑高速，希望空间大一点"},
        {"role": "assistant", "content": "推荐以下三款车型..."},
        {"role": "user", "content": "如果预算降低到12万呢？"},
    ]
    prof = extract_requirement_profile(msgs)
    assert prof["has_profile"] is True
    assert prof["turn_count"] == 2
    assert "budget" in prof["changed_keys"]
    fields = {f["key"]: f for f in prof["fields"]}
    assert fields["budget"]["value"] == "≤ 12 万元"
    assert fields["budget"]["previous"] == "≤ 15 万元"
    assert fields["commute"]["value"] == "日均 60 km"
    assert fields["charging"]["value"] == "有家用充电桩"


def test_model_config_endpoint_never_leaks_api_key():
    r = client.get("/api/config/model")
    assert r.status_code == 200
    data = r.json()["data"]
    assert "llm_model" in data and "thinking_model" in data
    assert isinstance(data.get("presets"), list) and len(data["presets"]) >= 3
    if settings.api_key and len(settings.api_key) > 8:
        assert settings.api_key not in r.text, "API_KEY明文绝对不能泄露到接口响应！"
        assert data["masked_key"] != settings.api_key


def test_compare_mixed_ev_and_fuel_chart_data():
    ev_rows, _ = query_cars_db(powertrain_type="纯电", limit=1)
    fuel_rows, _ = query_cars_db(powertrain_type="燃油", limit=2)
    assert len(ev_rows) == 1 and len(fuel_rows) == 2
    vids = [ev_rows[0]["vehicle_id"], fuel_rows[0]["vehicle_id"], fuel_rows[1]["vehicle_id"]]
    res = compute_vehicle_comparison(vids)
    rbar = res["charts"]["range_bar"]
    assert len(rbar) == 3
    assert rbar[0]["ev_range"] and rbar[0]["ev_range"] > 0
    assert rbar[1]["ev_range"] is None and rbar[1]["fuel_consumption"] and rbar[1]["fuel_consumption"] > 0
    assert rbar[2]["ev_range"] is None and rbar[2]["fuel_consumption"] and rbar[2]["fuel_consumption"] > 0


def test_tool_loop_guard_blocks_duplicate_and_budget():
    from backend.tools.car_tools import get_vehicle_details, search_cars
    from backend.tools.trace import clear_trace, start_trace

    start_trace()
    try:
        r1 = json.loads(search_cars.invoke({"brand": "特斯拉", "keyword": "颜色"}))
        assert "schema_note" in r1
        # 相同参数重复调用应立即被熔断拦截
        r2 = json.loads(search_cars.invoke({"brand": "特斯拉", "keyword": "颜色"}))
        assert r2.get("blocked_duplicate") is True

        # 超过单工具 3 次上限应返回 budget_reached
        search_cars.invoke({"brand": "理想"})
        search_cars.invoke({"brand": "小米"})
        r4 = json.loads(search_cars.invoke({"brand": "比亚迪"}))
        assert r4.get("budget_reached") is True

        # get_vehicle_details 应如实标注配色表未收录说明与实拍图数量
        rows, _ = query_cars_db(brand="特斯拉", limit=1)
        det = json.loads(get_vehicle_details.invoke({"vehicle_id": rows[0]["vehicle_id"]}))
        assert det["found"] is True
        assert "exterior_colors_note" in det["vehicle"]
        assert det["vehicle"]["gallery_photo_count"] >= 1
    finally:
        clear_trace()


def test_admin_passcode_verification():
    r_bad = client.post("/api/config/admin/verify", json={"passcode": "000000"})
    assert r_bad.status_code == 200
    assert r_bad.json()["data"]["authorized"] is False

    r_ok = client.post("/api/config/admin/verify", json={"passcode": settings.admin_passcode})
    assert r_ok.status_code == 200
    assert r_ok.json()["data"]["authorized"] is True




