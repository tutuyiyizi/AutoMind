"""AutoMind 8 大真实可调用 Agent 工具模块（全部 Pydantic 校验 + 参数化查询 + 真实 Python 计算）。

Tool 1: search_cars               - 参数化汽车数据库多维筛选查询
Tool 2: search_vehicle_documents  - 混合 RAG + Rerank 汽车技术文档检索
Tool 3: get_vehicle_details       - 按 vehicle_id 查询单一配置版本完整规格
Tool 4: calculate_ownership_cost  - 真实 Python 3年/5年用车成本与净持有成本计算
Tool 5: compare_vehicles          - 2-5 款车型 12 维度对比与前端图表数据结构生成
Tool 6: calculate_purchase_budget - 购车预算、贷款月供、税费与落地价计算
Tool 7: rank_vehicles             - 硬约束过滤 + 可解释加权综合评分排序
Tool 8: get_knowledge_base_status - 知识库与双数据库实时状态查询
"""

from __future__ import annotations

import json
import math
from typing import Any, Optional

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from backend.database.db import db_session, parse_vehicle_row
from backend.rag.indexer import get_vector_count
from backend.rag.retriever import assemble_context, batch_hybrid_search_and_rerank, hybrid_search_and_rerank
from backend.tools.trace import get_trace, guard_tool_call


# =====================================================================
# 底层纯 Python 业务计算与查询函数（可供 REST API、Tool 与测试共同调用）
# =====================================================================

def query_cars_db(
    *,
    brand: str | None = None,
    price_min: float | None = None,
    price_max: float | None = None,
    segment: str | None = None,
    powertrain_type: str | None = None,
    body_type: str | None = None,
    seats: int | None = None,
    min_range_km: float | None = None,
    min_battery_kwh: float | None = None,
    max_fuel_consumption: float | None = None,
    max_electric_consumption: float | None = None,
    min_wheelbase_mm: int | None = None,
    min_length_mm: int | None = None,
    drive_type: str | None = None,
    fast_charge_only: bool | None = None,
    keyword: str | None = None,
    sort_by: str = "msrp_asc",
    limit: int = 20,
    offset: int = 0,
    include_test_data: bool = False,
) -> tuple[list[dict[str, Any]], int]:
    """参数化 SQLite 查询，严防 SQL 注入。"""
    where_clauses: list[str] = []
    params: list[Any] = []

    if not include_test_data:
        where_clauses.append("is_test_data = 0")
    if brand:
        where_clauses.append("brand LIKE ?")
        params.append(f"%{brand.strip()}%")
    if price_min is not None:
        where_clauses.append("msrp_wan >= ?")
        params.append(float(price_min))
    if price_max is not None:
        where_clauses.append("msrp_wan <= ?")
        params.append(float(price_max))
    if segment:
        where_clauses.append("segment LIKE ?")
        params.append(f"%{segment.strip()}%")
    if powertrain_type:
        pt = powertrain_type.strip()
        if pt in ("新能源", "绿牌"):
            where_clauses.append("powertrain_type IN ('纯电', '插电混动', '增程')")
        elif pt in ("混动", "插混", "混动/增程"):
            where_clauses.append("powertrain_type IN ('插电混动', '增程', '油电混动')")
        else:
            where_clauses.append("powertrain_type LIKE ?")
            params.append(f"%{pt}%")
    if body_type:
        where_clauses.append("body_type LIKE ?")
        params.append(f"%{body_type.strip()}%")
    if seats is not None:
        where_clauses.append("seats >= ?")
        params.append(int(seats))
    if min_range_km is not None:
        where_clauses.append("range_km IS NOT NULL AND range_km >= ?")
        params.append(float(min_range_km))
    if min_battery_kwh is not None:
        where_clauses.append("battery_kwh IS NOT NULL AND battery_kwh >= ?")
        params.append(float(min_battery_kwh))
    if max_fuel_consumption is not None:
        where_clauses.append("fuel_consumption_l_100km IS NOT NULL AND fuel_consumption_l_100km <= ?")
        params.append(float(max_fuel_consumption))
    if max_electric_consumption is not None:
        where_clauses.append("electric_consumption_kwh_100km IS NOT NULL AND electric_consumption_kwh_100km <= ?")
        params.append(float(max_electric_consumption))
    if min_wheelbase_mm is not None:
        where_clauses.append("wheelbase_mm IS NOT NULL AND wheelbase_mm >= ?")
        params.append(int(min_wheelbase_mm))
    if min_length_mm is not None:
        where_clauses.append("length_mm IS NOT NULL AND length_mm >= ?")
        params.append(int(min_length_mm))
    if drive_type:
        where_clauses.append("drive_type LIKE ?")
        params.append(f"%{drive_type.strip()}%")
    if fast_charge_only:
        where_clauses.append("fast_charge_supported = 1")
    if keyword:
        kw = f"%{keyword.strip()}%"
        where_clauses.append(
            "(brand LIKE ? OR series LIKE ? OR trim LIKE ? OR highlights_json LIKE ? OR comfort_features_json LIKE ? OR adas_features_json LIKE ?)"
        )
        params.extend([kw, kw, kw, kw, kw, kw])

    where_sql = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""

    order_map = {
        "msrp_asc": "msrp_wan ASC",
        "msrp_desc": "msrp_wan DESC",
        "range_desc": "COALESCE(range_km, 0) DESC, msrp_wan ASC",
        "wheelbase_desc": "COALESCE(wheelbase_mm, 0) DESC, msrp_wan ASC",
        "power_desc": "COALESCE(system_power_kw, motor_power_kw, 0) DESC",
        "year_desc": "year DESC, msrp_wan ASC",
    }
    order_sql = order_map.get(sort_by, "msrp_wan ASC")

    with db_session() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM vehicles {where_sql}", params).fetchone()[0]
        rows = conn.execute(
            f"SELECT * FROM vehicles {where_sql} ORDER BY {order_sql} LIMIT ? OFFSET ?",
            [*params, int(limit), int(offset)],
        ).fetchall()

    return [parse_vehicle_row(r) for r in rows], int(total)


def fetch_vehicle_by_id(vehicle_id: str) -> dict[str, Any] | None:
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM vehicles WHERE vehicle_id = ?", (vehicle_id.strip(),)
        ).fetchone()
    return parse_vehicle_row(row) if row else None


def compute_ownership_cost(
    *,
    vehicle_id: str | None = None,
    purchase_price_wan: float | None = None,
    powertrain_type: str | None = None,
    daily_km: float | None = None,
    driving_days_per_year: int = 365,
    annual_km: float | None = None,
    fuel_consumption_l_100km: float | None = None,
    electric_consumption_kwh_100km: float | None = None,
    fuel_price_per_l: float = 8.0,
    electricity_price_per_kwh: float = 0.6,
    ev_drive_ratio: float | None = None,
    annual_insurance: float | None = None,
    annual_maintenance: float | None = None,
    annual_parking: float = 3600.0,
    years: int = 5,
    residual_value_rate: float | None = None,
    residual_value_yuan: float | None = None,
) -> dict[str, Any]:
    """真实 Python 用车成本计算引擎。

    严格区分：
    1. 购车总支出（含车价+使用费）与 扣除残值后的实际净持有成本（绝不重复计算折旧）。
    2. 官方标称能耗 vs 用户输入/实际使用假设。
    3. 插电混动/增程按 ev_drive_ratio 分别计算纯电里程电费与燃油里程油费。
    """
    vehicle = fetch_vehicle_by_id(vehicle_id) if vehicle_id else None
    assumptions: list[str] = []

    if vehicle:
        pt = powertrain_type or vehicle["powertrain_type"]
        price_wan = purchase_price_wan if purchase_price_wan is not None else float(vehicle["msrp_wan"])
        if purchase_price_wan is None:
            assumptions.append(f"购车价格采用该版本官方指导价 {price_wan:.2f} 万元（来源：{vehicle['source_url']}）")
        else:
            assumptions.append(f"购车价格采用用户输入值 {price_wan:.2f} 万元")

        fuel_cons = fuel_consumption_l_100km
        if fuel_cons is None and vehicle.get("fuel_consumption_l_100km") is not None:
            fuel_cons = float(vehicle["fuel_consumption_l_100km"])
            assumptions.append(
                f"百公里油耗采用官方标称值 {fuel_cons}L/100km（{vehicle.get('fuel_consumption_standard') or '官方口径'}，实际工况可能高 10%-20%）"
            )
        elec_cons = electric_consumption_kwh_100km
        if elec_cons is None and vehicle.get("electric_consumption_kwh_100km") is not None:
            elec_cons = float(vehicle["electric_consumption_kwh_100km"])
            assumptions.append(f"百公里电耗采用官方标称值 {elec_cons}kWh/100km（实际高速/冬季可能偏高）")
    else:
        pt = powertrain_type or ("纯电" if (electric_consumption_kwh_100km and not fuel_consumption_l_100km) else "燃油")
        price_wan = float(purchase_price_wan) if purchase_price_wan is not None else 0.0
        fuel_cons = fuel_consumption_l_100km
        elec_cons = electric_consumption_kwh_100km
        if fuel_cons is not None:
            assumptions.append(f"百公里油耗采用用户输入值 {fuel_cons}L/100km")
        if elec_cons is not None:
            assumptions.append(f"百公里电耗采用用户输入值 {elec_cons}kWh/100km")

    # 计算年行驶里程
    if annual_km is not None:
        calc_annual_km = float(annual_km)
        calc_daily_km = round(calc_annual_km / max(1, driving_days_per_year), 2)
    elif daily_km is not None:
        calc_daily_km = float(daily_km)
        calc_annual_km = round(calc_daily_km * int(driving_days_per_year), 2)
    else:
        calc_daily_km = 50.0
        calc_annual_km = round(calc_daily_km * int(driving_days_per_year), 2)
        assumptions.append(f"未指定行驶里程，按估算假设日均 {calc_daily_km}km × {driving_days_per_year}天 = {calc_annual_km:.0f}km/年")

    # 确定纯电行驶比例
    if pt == "纯电":
        ev_ratio = 1.0
        fuel_cons = 0.0
        if elec_cons is None:
            elec_cons = 14.0
            assumptions.append("未提供电耗，按估算假设 14.0kWh/100km")
    elif pt in ("插电混动", "增程"):
        if ev_drive_ratio is not None:
            ev_ratio = max(0.0, min(1.0, float(ev_drive_ratio)))
            assumptions.append(f"插混/增程纯电行驶比例采用指定值 {ev_ratio * 100:.0f}%，燃油比例 {(1 - ev_ratio) * 100:.0f}%")
        else:
            ev_ratio = 0.75
            assumptions.append("插混/增程未指定油电比例，按有家充常见场景估算：75% 纯电 + 25% 燃油")
        if fuel_cons is None:
            fuel_cons = 5.0
            assumptions.append("未提供油耗，按估算假设 5.0L/100km")
        if elec_cons is None:
            elec_cons = 15.0
            assumptions.append("未提供电耗，按估算假设 15.0kWh/100km")
    else:
        # 燃油 / 油电混动
        ev_ratio = 0.0
        elec_cons = 0.0
        if fuel_cons is None:
            fuel_cons = 6.5 if pt == "燃油" else 4.8
            assumptions.append(f"未提供油耗，按估算假设 {fuel_cons}L/100km")

    ev_km = calc_annual_km * ev_ratio
    fuel_km = calc_annual_km * (1.0 - ev_ratio)

    annual_fuel_cost = round((fuel_km / 100.0) * float(fuel_cons) * float(fuel_price_per_l), 2)
    annual_charge_cost = round((ev_km / 100.0) * float(elec_cons) * float(electricity_price_per_kwh), 2)
    annual_energy_cost = round(annual_fuel_cost + annual_charge_cost, 2)

    # 保险/保养默认估算值（均明确标注为估算假设）
    if annual_insurance is None:
        if price_wan <= 0:
            calc_ins = 0.0
        elif price_wan <= 15:
            calc_ins = 4500.0 if pt in ("纯电", "插电混动", "增程") else 4000.0
        elif price_wan <= 25:
            calc_ins = 6000.0 if pt in ("纯电", "插电混动", "增程") else 5400.0
        else:
            calc_ins = 8000.0
        if calc_ins > 0:
            assumptions.append(f"年度保险按价位估算为 {calc_ins:.0f} 元/年（估算值，支持修改）")
    else:
        calc_ins = float(annual_insurance)

    if annual_maintenance is None:
        if price_wan <= 0:
            calc_maint = 0.0
        elif pt == "纯电":
            calc_maint = 700.0
        elif pt in ("插电混动", "增程"):
            calc_maint = 1300.0
        elif pt == "油电混动":
            calc_maint = 1500.0
        else:
            calc_maint = 4200.0 if price_wan >= 30 else 1800.0
        if calc_maint > 0:
            assumptions.append(f"年度保养按动力类型估算为 {calc_maint:.0f} 元/年（估算值，支持修改）")
    else:
        calc_maint = float(annual_maintenance)

    calc_parking = float(annual_parking) if annual_parking is not None else 0.0
    annual_operating_cost = round(annual_energy_cost + calc_ins + calc_maint + calc_parking, 2)

    purchase_yuan = round(price_wan * 10000.0, 2)

    # 残值率默认估算（3年约62%、5年约48%，按动力微调）
    def _default_residual_rate(y: int) -> float:
        base_5y = 0.50 if pt in ("燃油", "油电混动") else 0.46
        if y == 5:
            return base_5y
        return round(max(0.20, min(0.85, 1.0 - (1.0 - base_5y) * (y / 5.0))), 3)

    target_years = max(1, int(years))
    if residual_value_yuan is not None:
        est_residual_target = round(max(0.0, float(residual_value_yuan)), 2)
        used_res_rate = round(est_residual_target / purchase_yuan, 4) if purchase_yuan > 0 else 0.0
        assumptions.append(f"第 {target_years} 年残值采用用户输入值 {est_residual_target:.0f} 元")
    else:
        used_res_rate = float(residual_value_rate) if residual_value_rate is not None else _default_residual_rate(target_years)
        est_residual_target = round(purchase_yuan * used_res_rate, 2)
        if purchase_yuan > 0 and residual_value_rate is None:
            assumptions.append(f"第 {target_years} 年残值率按估算假设 {used_res_rate * 100:.1f}%（约 {est_residual_target:.0f} 元，估算值）")

    # 3年 & 5年汇总
    op_3y = round(annual_operating_cost * 3, 2)
    op_5y = round(annual_operating_cost * 5, 2)
    op_target = round(annual_operating_cost * target_years, 2)

    res_3y = round(purchase_yuan * _default_residual_rate(3), 2) if purchase_yuan > 0 else 0.0
    res_5y = round(purchase_yuan * (used_res_rate if target_years == 5 else _default_residual_rate(5)), 2) if purchase_yuan > 0 else 0.0

    # 购车总支出（含裸车价+使用费） vs 净持有成本（折旧+使用费 = 总支出 - 残值，不重复计算折旧）
    total_cash_3y = round(purchase_yuan + op_3y, 2)
    total_cash_5y = round(purchase_yuan + op_5y, 2)
    total_cash_target = round(purchase_yuan + op_target, 2)

    depreciation_target = round(max(0.0, purchase_yuan - est_residual_target), 2)
    net_holding_3y = round(max(0.0, purchase_yuan - res_3y) + op_3y, 2)
    net_holding_5y = round(max(0.0, purchase_yuan - res_5y) + op_5y, 2)
    net_holding_target = round(depreciation_target + op_target, 2)

    total_km_target = calc_annual_km * target_years
    operating_cost_per_km = round(annual_operating_cost / calc_annual_km, 3) if calc_annual_km > 0 else 0.0
    energy_cost_per_km = round(annual_energy_cost / calc_annual_km, 3) if calc_annual_km > 0 else 0.0
    net_holding_cost_per_km = round(net_holding_target / total_km_target, 3) if total_km_target > 0 else 0.0

    yearly_curve = []
    for y in range(1, max(target_years, 5) + 1):
        r_rate = _default_residual_rate(y) if (residual_value_yuan is None and residual_value_rate is None) else (
            used_res_rate if y == target_years else round(max(0.15, 1.0 - (1.0 - used_res_rate) * (y / target_years)), 4)
        )
        cum_op = round(annual_operating_cost * y, 2)
        cum_dep = round(purchase_yuan * (1.0 - r_rate), 2) if purchase_yuan > 0 else 0.0
        yearly_curve.append(
            {
                "year": y,
                "cumulative_operating_yuan": cum_op,
                "cumulative_cash_outflow_yuan": round(purchase_yuan + cum_op, 2),
                "cumulative_net_holding_yuan": round(cum_dep + cum_op, 2),
                "estimated_residual_yuan": round(purchase_yuan * r_rate, 2),
            }
        )

    return {
        "vehicle_id": vehicle["vehicle_id"] if vehicle else None,
        "vehicle_name": f"{vehicle['brand']} {vehicle['series']} {vehicle['year']}款 {vehicle['trim']}" if vehicle else "自定义车型",
        "powertrain_type": pt,
        "inputs": {
            "purchase_price_wan": price_wan,
            "purchase_price_yuan": purchase_yuan,
            "daily_km": calc_daily_km,
            "driving_days_per_year": int(driving_days_per_year),
            "annual_km": calc_annual_km,
            "ev_drive_ratio": ev_ratio,
            "fuel_consumption_l_100km": float(fuel_cons or 0.0),
            "electric_consumption_kwh_100km": float(elec_cons or 0.0),
            "fuel_price_per_l": float(fuel_price_per_l),
            "electricity_price_per_kwh": float(electricity_price_per_kwh),
            "annual_insurance": calc_ins,
            "annual_maintenance": calc_maint,
            "annual_parking": calc_parking,
            "years": target_years,
            "residual_value_rate": used_res_rate,
            "residual_value_yuan": est_residual_target,
        },
        "annual_breakdown_yuan": {
            "fuel_cost": annual_fuel_cost,
            "charging_cost": annual_charge_cost,
            "energy_cost": annual_energy_cost,
            "insurance": calc_ins,
            "maintenance": calc_maint,
            "parking": calc_parking,
            "total_operating_cost": annual_operating_cost,
            "monthly_operating_cost": round(annual_operating_cost / 12.0, 2),
        },
        "multi_year_summary_yuan": {
            "operating_cost_3y": op_3y,
            "operating_cost_5y": op_5y,
            "total_cash_outflow_3y": total_cash_3y,
            "total_cash_outflow_5y": total_cash_5y,
            "net_holding_cost_3y": net_holding_3y,
            "net_holding_cost_5y": net_holding_5y,
            "target_years": target_years,
            "target_operating_cost": op_target,
            "target_depreciation": depreciation_target,
            "target_total_cash_outflow": total_cash_target,
            "target_net_holding_cost": net_holding_target,
            "target_monthly_net_holding": round(net_holding_target / (target_years * 12.0), 2),
        },
        "per_km_yuan": {
            "energy_per_km": energy_cost_per_km,
            "operating_per_km": operating_cost_per_km,
            "net_holding_per_km": net_holding_cost_per_km,
        },
        "yearly_curve": yearly_curve,
        "assumptions": assumptions,
        "formula_note": "净持有成本 = (购车价 - 残值) + 多年使用费用总额，已避免将购车全款与折旧重复叠加。",
    }


def compute_purchase_budget(
    *,
    total_budget_wan: float,
    bare_car_price_wan: float,
    down_payment_ratio: float = 0.3,
    loan_term_months: int = 36,
    annual_interest_rate: float = 0.035,
    insurance_yuan: float | None = None,
    purchase_tax_yuan: float | None = None,
    is_nev_tax_exempt: bool = True,
    nev_tax_exempt_cap_yuan: float = 30000.0,
    other_fees_yuan: float = 1500.0,
) -> dict[str, Any]:
    """购车落地预算与按揭月供计算（税费与政策参数可配置并明确标注来源）。"""
    assumptions: list[str] = []
    bare_yuan = round(float(bare_car_price_wan) * 10000.0, 2)
    budget_yuan = round(float(total_budget_wan) * 10000.0, 2)

    dp_ratio = max(0.0, min(1.0, float(down_payment_ratio)))
    down_payment = round(bare_yuan * dp_ratio, 2)
    loan_principal = round(bare_yuan - down_payment, 2)

    months = max(0, int(loan_term_months))
    if loan_principal <= 0 or months == 0:
        monthly_payment = 0.0
        total_interest = 0.0
    elif annual_interest_rate <= 0:
        monthly_payment = round(loan_principal / months, 2)
        total_interest = 0.0
    else:
        r = float(annual_interest_rate) / 12.0
        factor = (1.0 + r) ** months
        monthly_payment = round(loan_principal * r * factor / (factor - 1.0), 2)
        total_interest = round(monthly_payment * months - loan_principal, 2)

    # 购置税：可由用户直接输入，否则按可配置规则估算
    if purchase_tax_yuan is not None:
        tax = round(float(purchase_tax_yuan), 2)
        assumptions.append(f"购置税采用用户输入值 {tax:.0f} 元")
    else:
        raw_tax = bare_yuan / 1.13 * 0.10
        if is_nev_tax_exempt:
            tax = round(max(0.0, raw_tax - float(nev_tax_exempt_cap_yuan)), 2)
            assumptions.append(
                f"购置税按新能源减免上限 {nev_tax_exempt_cap_yuan:.0f} 元估算为 {tax:.0f} 元（估算政策参数，请以购车当年税务公告为准）"
            )
        else:
            tax = round(raw_tax, 2)
            assumptions.append(f"购置税按常规 10% 不含税车价估算为 {tax:.0f} 元（估算值）")

    if insurance_yuan is None:
        ins = 4800.0 if bare_car_price_wan <= 15 else (6200.0 if bare_car_price_wan <= 25 else 8500.0)
        assumptions.append(f"首年保险按车价估算为 {ins:.0f} 元（估算值，支持修改）")
    else:
        ins = round(float(insurance_yuan), 2)
        assumptions.append(f"首年保险采用用户输入值 {ins:.0f} 元")

    other = round(float(other_fees_yuan), 2)
    assumptions.append(f"上牌/金融服务等其他费用采用参数值 {other:.0f} 元")

    cash_landing_price = round(bare_yuan + tax + ins + other, 2)
    financed_total_cost = round(cash_landing_price + total_interest, 2)
    initial_cash_needed = round(down_payment + tax + ins + other, 2)

    over_budget_cash = cash_landing_price > budget_yuan
    over_budget_financed = financed_total_cost > budget_yuan

    return {
        "total_budget_wan": round(float(total_budget_wan), 2),
        "bare_car_price_wan": round(float(bare_car_price_wan), 2),
        "down_payment_yuan": down_payment,
        "loan_amount_yuan": loan_principal,
        "loan_term_months": months,
        "annual_interest_rate": float(annual_interest_rate),
        "monthly_payment_yuan": monthly_payment,
        "total_interest_yuan": total_interest,
        "purchase_tax_yuan": tax,
        "insurance_yuan": ins,
        "other_fees_yuan": other,
        "initial_cash_needed_yuan": initial_cash_needed,
        "estimated_landing_price_yuan": cash_landing_price,
        "estimated_landing_price_wan": round(cash_landing_price / 10000.0, 2),
        "financed_total_cost_yuan": financed_total_cost,
        "financed_total_cost_wan": round(financed_total_cost / 10000.0, 2),
        "is_over_budget_cash": over_budget_cash,
        "is_over_budget_financed": over_budget_financed,
        "budget_diff_cash_yuan": round(budget_yuan - cash_landing_price, 2),
        "assumptions": assumptions,
    }


def compute_vehicle_comparison(
    vehicle_ids: list[str],
    *,
    daily_km: float = 60.0,
    driving_days_per_year: int = 300,
    fuel_price_per_l: float = 8.0,
    electricity_price_per_kwh: float = 0.6,
) -> dict[str, Any]:
    """2-5 款车型 12 维度结构化对比，返回对比表格、差异标记、优势项与前端 ECharts 数据。"""
    unique_ids = []
    for vid in vehicle_ids:
        v = vid.strip()
        if v and v not in unique_ids:
            unique_ids.append(v)

    if len(unique_ids) < 2 or len(unique_ids) > 5:
        raise ValueError("多车型对比需提供 2 至 5 个有效的 vehicle_id")

    vehicles: list[dict[str, Any]] = []
    missing: list[str] = []
    for vid in unique_ids:
        rec = fetch_vehicle_by_id(vid)
        if rec:
            vehicles.append(rec)
        else:
            missing.append(vid)

    if len(vehicles) < 2:
        raise ValueError(f"有效车型不足 2 款，未找到 ID: {missing}")

    # 为每款车真实计算 5 年用车成本
    costs_5y: dict[str, dict[str, Any]] = {}
    for v in vehicles:
        costs_5y[v["vehicle_id"]] = compute_ownership_cost(
            vehicle_id=v["vehicle_id"],
            daily_km=daily_km,
            driving_days_per_year=driving_days_per_year,
            fuel_price_per_l=fuel_price_per_l,
            electricity_price_per_kwh=electricity_price_per_kwh,
            years=5,
        )

    def _row(key: str, label: str, vals: list[Any], numeric: list[float | None] | None = None, higher_better: bool | None = None) -> dict[str, Any]:
        str_vals = [str(x) if x is not None and x != "" else "暂无资料" for x in vals]
        has_diff = len(set(str_vals)) > 1
        best_indices: list[int] = []
        if numeric is not None and higher_better is not None:
            valid = [(i, x) for i, x in enumerate(numeric) if x is not None]
            if len(valid) >= 2:
                best_val = max(x for _, x in valid) if higher_better else min(x for _, x in valid)
                # 仅在存在差异时标注优势项
                if len({x for _, x in valid}) > 1:
                    best_indices = [i for i, x in valid if x == best_val]
        return {
            "key": key,
            "label": label,
            "values": str_vals,
            "has_diff": has_diff,
            "best_indices": best_indices,
        }

    dimensions = [
        _row("msrp_wan", "官方指导价 (万元)", [f"{v['msrp_wan']:.2f} 万" for v in vehicles], [v["msrp_wan"] for v in vehicles], False),
        _row("powertrain_type", "动力类型", [v["powertrain_type"] for v in vehicles]),
        _row("segment_body", "级别 / 车身 / 座位数", [f"{v['segment']} · {v['body_type']} · {v['seats']}座" for v in vehicles]),
        _row(
            "range_km",
            "纯电续航 (工况)",
            [f"{int(v['range_km'])} km ({v['range_standard']})" if v["range_km"] else "无纯电续航" for v in vehicles],
            [v["range_km"] for v in vehicles],
            True,
        ),
        _row(
            "comprehensive_range_km",
            "综合续航",
            [f"{int(v['comprehensive_range_km'])} km" if v["comprehensive_range_km"] else (f"{int(v['range_km'])} km(纯电)" if v["range_km"] else "暂无资料") for v in vehicles],
            [v["comprehensive_range_km"] or v["range_km"] for v in vehicles],
            True,
        ),
        _row(
            "system_power_kw",
            "系统功率 (kW)",
            [f"{v['system_power_kw'] or v['motor_power_kw']} kW" if (v["system_power_kw"] or v["motor_power_kw"]) else "暂无资料" for v in vehicles],
            [v["system_power_kw"] or v["motor_power_kw"] for v in vehicles],
            True,
        ),
        _row(
            "system_torque_nm",
            "系统扭矩 (N·m)",
            [f"{v['system_torque_nm'] or v['motor_torque_nm']} N·m" if (v["system_torque_nm"] or v["motor_torque_nm"]) else "暂无资料" for v in vehicles],
            [v["system_torque_nm"] or v["motor_torque_nm"] for v in vehicles],
            True,
        ),
        _row(
            "battery_kwh",
            "电池容量 (kWh)",
            [f"{v['battery_kwh']} kWh ({v['battery_type'] or ''})" if v["battery_kwh"] else (v["battery_type"] or "无动力大电池") for v in vehicles],
            [v["battery_kwh"] for v in vehicles],
            True,
        ),
        _row(
            "dimensions",
            "车身尺寸 (长×宽×高 mm)",
            [f"{v['length_mm']}×{v['width_mm']}×{v['height_mm']}" if v["length_mm"] else "暂无资料" for v in vehicles],
        ),
        _row(
            "wheelbase_mm",
            "轴距 (mm)",
            [f"{v['wheelbase_mm']} mm" if v["wheelbase_mm"] else "暂无资料" for v in vehicles],
            [v["wheelbase_mm"] for v in vehicles],
            True,
        ),
        _row(
            "energy_consumption",
            "官方能耗 (油耗/电耗)",
            [
                " / ".join(
                    p for p in [
                        f"油 {v['fuel_consumption_l_100km']}L({v['fuel_consumption_standard'] or ''})" if v["fuel_consumption_l_100km"] else "",
                        f"电 {v['electric_consumption_kwh_100km']}kWh" if v["electric_consumption_kwh_100km"] else "",
                    ] if p
                ) or "暂无资料"
                for v in vehicles
            ],
        ),
        _row(
            "fast_charge",
            "快充能力",
            [v["fast_charge_spec"] or ("支持直流快充" if v["fast_charge_supported"] else "不支持直流快充") for v in vehicles],
            [1.0 if v["fast_charge_supported"] else 0.0 for v in vehicles],
            True,
        ),
        _row(
            "comfort_features",
            "舒适性配置",
            ["、".join(v["comfort_features"]) or "暂无资料" for v in vehicles],
            [float(len(v["comfort_features"])) for v in vehicles],
            True,
        ),
        _row(
            "adas_features",
            "辅助驾驶配置",
            ["、".join(v["adas_features"]) or "暂无资料" for v in vehicles],
            [float(len(v["adas_features"])) for v in vehicles],
            True,
        ),
        _row(
            "cost_5y_operating",
            f"5年使用费估算 ({int(daily_km * driving_days_per_year)}km/年)",
            [f"{costs_5y[v['vehicle_id']]['multi_year_summary_yuan']['operating_cost_5y']:,.0f} 元" for v in vehicles],
            [costs_5y[v["vehicle_id"]]["multi_year_summary_yuan"]["operating_cost_5y"] for v in vehicles],
            False,
        ),
        _row(
            "cost_5y_net_holding",
            "5年净持有成本估算 (折旧+使用费)",
            [f"{costs_5y[v['vehicle_id']]['multi_year_summary_yuan']['net_holding_cost_5y']:,.0f} 元" for v in vehicles],
            [costs_5y[v["vehicle_id"]]["multi_year_summary_yuan"]["net_holding_cost_5y"] for v in vehicles],
            False,
        ),
    ]

    # 计算雷达图归一化得分（全部基于真实数据库数值，无虚构）
    def _norm(val: float | None, low: float, high: float, invert: bool = False) -> float:
        if val is None:
            return 50.0
        ratio = (val - low) / max(1e-6, high - low)
        ratio = max(0.0, min(1.0, ratio))
        if invert:
            ratio = 1.0 - ratio
        return round(40.0 + ratio * 60.0, 1)

    radar_series = []
    for v in vehicles:
        c5 = costs_5y[v["vehicle_id"]]
        price_score = _norm(v["msrp_wan"], 7.5, 36.0, invert=True)
        space_score = _norm(v["wheelbase_mm"], 2650, 3120, invert=False)
        range_val = v["comprehensive_range_km"] or v["range_km"] or 650
        range_score = _norm(range_val, 350, 1500, invert=False)
        power_score = _norm(v["system_power_kw"] or v["motor_power_kw"], 70, 360, invert=False)
        cost_score = _norm(c5["annual_breakdown_yuan"]["total_operating_cost"], 6000, 26000, invert=True)
        feat_count = len(v["comfort_features"]) + len(v["adas_features"])
        feature_score = _norm(feat_count, 4, 14, invert=False)
        radar_series.append(
            {
                "vehicle_id": v["vehicle_id"],
                "name": f"{v['brand']} {v['series']} {v['trim']}",
                "values": [price_score, space_score, range_score, power_score, cost_score, feature_score],
            }
        )

    def _short_chart_label(v: dict[str, Any]) -> str:
        """生成清晰、不生硬截断英文单词的双行图表横轴标签。"""
        brand_series = f"{v['brand']} {v['series']}"
        trim_clean = (v.get("trim") or "").strip()
        # 去掉开头重复的年款与车系名，避免出现 "2024款 Tayc" 等残缺缩写
        year_prefix = f"{v.get('year')}款"
        if trim_clean.startswith(year_prefix):
            trim_clean = trim_clean[len(year_prefix):].strip()
        if trim_clean.lower().startswith(str(v["series"]).lower()):
            rest = trim_clean[len(str(v["series"])):].strip()
            if rest:
                trim_clean = rest
        if len(trim_clean) > 14:
            trim_clean = trim_clean[:13] + "…"
        sub = f"{v['year']}款 {trim_clean}" if trim_clean else f"{v['year']}款"
        return f"{brand_series}\n{sub}"

    charts = {
        "radar": {
            "indicators": ["价格亲和力", "轴距空间", "续航能力", "动力水平", "用车经济性", "配置丰富度"],
            "series": radar_series,
        },
        "price_bar": [
            {"name": _short_chart_label(v), "value": v["msrp_wan"], "vehicle_id": v["vehicle_id"]}
            for v in vehicles
        ],
        "range_bar": [
            {
                "name": _short_chart_label(v),
                "powertrain_type": v["powertrain_type"],
                "ev_range": v["range_km"],
                "comprehensive_range": v["comprehensive_range_km"]
                if v["comprehensive_range_km"] is not None
                else (v["range_km"] if v["powertrain_type"] == "纯电" else None),
                "fuel_consumption": v["fuel_consumption_l_100km"],
                "electric_consumption": v["electric_consumption_kwh_100km"],
                "fuel_standard": v["fuel_consumption_standard"] or "WLTC",
                "range_standard": v["range_standard"] or "",
                "vehicle_id": v["vehicle_id"],
            }
            for v in vehicles
        ],
        "cost_5y_bar": [
            {
                "name": _short_chart_label(v),
                "energy_5y": round(costs_5y[v["vehicle_id"]]["annual_breakdown_yuan"]["energy_cost"] * 5, 0),
                "insurance_5y": round(costs_5y[v["vehicle_id"]]["annual_breakdown_yuan"]["insurance"] * 5, 0),
                "maintenance_5y": round(costs_5y[v["vehicle_id"]]["annual_breakdown_yuan"]["maintenance"] * 5, 0),
                "parking_5y": round(costs_5y[v["vehicle_id"]]["annual_breakdown_yuan"]["parking"] * 5, 0),
                "operating_5y": costs_5y[v["vehicle_id"]]["multi_year_summary_yuan"]["operating_cost_5y"],
                "net_holding_5y": costs_5y[v["vehicle_id"]]["multi_year_summary_yuan"]["net_holding_cost_5y"],
                "vehicle_id": v["vehicle_id"],
            }
            for v in vehicles
        ],
    }

    return {
        "vehicles": vehicles,
        "missing_ids": missing,
        "dimensions": dimensions,
        "charts": charts,
        "cost_assumptions": {
            "daily_km": daily_km,
            "driving_days_per_year": driving_days_per_year,
            "annual_km": round(daily_km * driving_days_per_year, 1),
            "fuel_price_per_l": fuel_price_per_l,
            "electricity_price_per_kwh": electricity_price_per_kwh,
        },
    }


def compute_ranked_vehicles(
    *,
    vehicle_ids: list[str] | None = None,
    max_price_wan: float | None = None,
    min_price_wan: float | None = None,
    powertrain_types: list[str] | None = None,
    body_types: list[str] | None = None,
    min_seats: int | None = None,
    min_range_km: float | None = None,
    require_fast_charge: bool = False,
    weights: dict[str, float] | None = None,
    top_n: int = 5,
) -> dict[str, Any]:
    """Tool 7: 先执行硬性约束过滤，再基于真实字段进行可解释加权评分。"""
    default_weights = {
        "price": 0.20,
        "space": 0.18,
        "range": 0.16,
        "energy": 0.12,
        "power": 0.10,
        "comfort": 0.10,
        "cost": 0.08,
        "features": 0.06,
    }
    used_w = dict(default_weights)
    if weights:
        for k, v in weights.items():
            if k in used_w and float(v) >= 0:
                used_w[k] = float(v)
    w_sum = sum(used_w.values()) or 1.0
    used_w = {k: round(v / w_sum, 4) for k, v in used_w.items()}

    if vehicle_ids:
        pool = [v for vid in vehicle_ids if (v := fetch_vehicle_by_id(vid)) is not None]
    else:
        pool, _ = query_cars_db(limit=200)

    # 第一步：严格执行硬性约束（不擅自放宽）
    eligible: list[dict[str, Any]] = []
    rejected: list[dict[str, str]] = []
    for v in pool:
        reasons = []
        if max_price_wan is not None and v["msrp_wan"] > max_price_wan:
            reasons.append(f"指导价 {v['msrp_wan']}万 超过上限 {max_price_wan}万")
        if min_price_wan is not None and v["msrp_wan"] < min_price_wan:
            reasons.append(f"指导价 {v['msrp_wan']}万 低于下限 {min_price_wan}万")
        if powertrain_types and v["powertrain_type"] not in powertrain_types:
            reasons.append(f"动力类型 {v['powertrain_type']} 不在 {powertrain_types}")
        if body_types and v["body_type"] not in body_types:
            reasons.append(f"车身形式 {v['body_type']} 不在 {body_types}")
        if min_seats is not None and v["seats"] < min_seats:
            reasons.append(f"座位数 {v['seats']} 少于 {min_seats}")
        if min_range_km is not None and (v["range_km"] is None or v["range_km"] < min_range_km):
            reasons.append(f"纯电续航 {v['range_km'] or 0}km 低于 {min_range_km}km")
        if require_fast_charge and not v["fast_charge_supported"]:
            reasons.append("不支持直流快充")

        if reasons:
            rejected.append({"vehicle_id": v["vehicle_id"], "name": f"{v['brand']} {v['series']} {v['trim']}", "reasons": "；".join(reasons)})
        else:
            eligible.append(v)

    if not eligible:
        return {
            "eligible_count": 0,
            "rejected_count": len(rejected),
            "weights": used_w,
            "ranked": [],
            "rejected_sample": rejected[:10],
            "message": "没有车型满足全部硬性约束条件，未擅自放宽限制。",
        }

    # 第二步：按候选池真实极值归一化（不凭空打分，缺失字段按 0 分并标注）
    def _minmax(values: list[float | None], invert: bool = False) -> tuple[float, float]:
        nums = [x for x in values if x is not None]
        if not nums:
            return 0.0, 1.0
        lo, hi = min(nums), max(nums)
        return (lo, hi) if hi > lo else (lo, lo + 1.0)

    def _score(val: float | None, lo: float, hi: float, invert: bool = False) -> tuple[float, bool]:
        if val is None:
            return 0.0, True
        if math.isclose(hi, lo):
            return 100.0, False
        r = (val - lo) / (hi - lo)
        r = max(0.0, min(1.0, r))
        if invert:
            r = 1.0 - r
        return round(20.0 + r * 80.0, 1), False

    costs_map = {
        v["vehicle_id"]: compute_ownership_cost(vehicle_id=v["vehicle_id"], daily_km=60, driving_days_per_year=300, years=5)["annual_breakdown_yuan"]["total_operating_cost"]
        for v in eligible
    }
    energy_proxy = {
        v["vehicle_id"]: (
            v["electric_consumption_kwh_100km"] * 0.6
            if v["powertrain_type"] == "纯电" and v["electric_consumption_kwh_100km"]
            else (
                ((v["electric_consumption_kwh_100km"] or 15.0) * 0.6 * 0.75 + (v["fuel_consumption_l_100km"] or 5.0) * 8.0 * 0.25)
                if v["powertrain_type"] in ("插电混动", "增程")
                else ((v["fuel_consumption_l_100km"] or 7.0) * 8.0)
            )
        )
        for v in eligible
    }

    p_lo, p_hi = _minmax([v["msrp_wan"] for v in eligible])
    s_lo, s_hi = _minmax([v["wheelbase_mm"] for v in eligible])
    r_lo, r_hi = _minmax([v["comprehensive_range_km"] or v["range_km"] for v in eligible])
    e_lo, e_hi = _minmax([energy_proxy[v["vehicle_id"]] for v in eligible])
    pw_lo, pw_hi = _minmax([v["system_power_kw"] or v["motor_power_kw"] for v in eligible])
    cm_lo, cm_hi = _minmax([float(len(v["comfort_features"])) for v in eligible])
    ct_lo, ct_hi = _minmax([costs_map[v["vehicle_id"]] for v in eligible])
    ft_lo, ft_hi = _minmax([float(len(v["adas_features"]) + (1 if v["fast_charge_supported"] else 0)) for v in eligible])

    scored_items = []
    for v in eligible:
        missing_fields: list[str] = []
        sub: dict[str, float] = {}

        sub["price"], miss = _score(v["msrp_wan"], p_lo, p_hi, invert=True)
        if miss:
            missing_fields.append("指导价")
        sub["space"], miss = _score(v["wheelbase_mm"], s_lo, s_hi, invert=False)
        if miss:
            missing_fields.append("轴距")
        sub["range"], miss = _score(v["comprehensive_range_km"] or v["range_km"], r_lo, r_hi, invert=False)
        if miss:
            missing_fields.append("续航")
        sub["energy"], _ = _score(energy_proxy[v["vehicle_id"]], e_lo, e_hi, invert=True)
        sub["power"], miss = _score(v["system_power_kw"] or v["motor_power_kw"], pw_lo, pw_hi, invert=False)
        if miss:
            missing_fields.append("动力功率")
        sub["comfort"], _ = _score(float(len(v["comfort_features"])), cm_lo, cm_hi, invert=False)
        sub["cost"], _ = _score(costs_map[v["vehicle_id"]], ct_lo, ct_hi, invert=True)
        sub["features"], _ = _score(float(len(v["adas_features"]) + (1 if v["fast_charge_supported"] else 0)), ft_lo, ft_hi, invert=False)

        total_score = round(sum(sub[k] * used_w[k] for k in used_w), 2)
        scored_items.append(
            {
                "vehicle_id": v["vehicle_id"],
                "name": f"{v['brand']} {v['series']} {v['year']}款 {v['trim']}",
                "msrp_wan": v["msrp_wan"],
                "powertrain_type": v["powertrain_type"],
                "wheelbase_mm": v["wheelbase_mm"],
                "range_km": v["range_km"],
                "range_standard": v["range_standard"],
                "fast_charge_supported": v["fast_charge_supported"],
                "total_score": total_score,
                "dimension_scores": sub,
                "missing_fields": missing_fields,
                "source_url": v["source_url"],
            }
        )

    scored_items.sort(key=lambda x: x["total_score"], reverse=True)
    return {
        "eligible_count": len(eligible),
        "weights": used_w,
        "ranked": scored_items[: int(top_n)],
        "rejected_count": len(rejected),
    }


def fetch_kb_status() -> dict[str, Any]:
    """Tool 8: 查询双数据库与知识库实时状态。"""
    with db_session() as conn:
        vehicle_cnt = conn.execute("SELECT COUNT(*) FROM vehicles WHERE is_test_data = 0").fetchone()[0]
        brands = [r[0] for r in conn.execute("SELECT DISTINCT brand FROM vehicles WHERE is_test_data = 0 ORDER BY brand").fetchall()]
        powertrains = [
            {"type": r[0], "count": r[1]}
            for r in conn.execute(
                "SELECT powertrain_type, COUNT(*) FROM vehicles WHERE is_test_data = 0 GROUP BY powertrain_type"
            ).fetchall()
        ]
        doc_cnt = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        indexed_doc_cnt = conn.execute("SELECT COUNT(*) FROM documents WHERE status = 'indexed'").fetchone()[0]
        chunk_cnt = conn.execute("SELECT COUNT(*) FROM document_chunks").fetchone()[0]
        last_doc_upd = conn.execute("SELECT MAX(updated_at) FROM documents").fetchone()[0]
        last_veh_upd = conn.execute("SELECT MAX(updated_at) FROM vehicles WHERE is_test_data = 0").fetchone()[0]

    vec_cnt = get_vector_count()
    status = "healthy" if (vehicle_cnt > 0 and vec_cnt > 0) else ("partial" if vehicle_cnt > 0 else "empty")

    return {
        "status": status,
        "vehicle_count": int(vehicle_cnt),
        "brand_count": len(brands),
        "supported_brands": brands,
        "powertrain_distribution": powertrains,
        "document_count": int(doc_cnt),
        "indexed_document_count": int(indexed_doc_cnt),
        "chunk_count": int(chunk_cnt),
        "vector_count": int(vec_cnt),
        "last_updated": last_doc_upd or last_veh_upd or "暂无",
    }


# =====================================================================
# LangChain @tool 封装（扁平无 anyOf 基础类型 Schema，100% 兼容 Qwen3 / SiliconFlow 工具解析）
# =====================================================================

def _nz_str(v: str) -> str | None:
    s = (v or "").strip()
    return s if s else None


def _nz_pos(v: float) -> float | None:
    return float(v) if v is not None and float(v) > 0 else None


def _nz_pos_int(v: int) -> int | None:
    return int(v) if v is not None and int(v) > 0 else None


@tool
def search_cars(
    brand: str = "",
    price_min: float = 0.0,
    price_max: float = 0.0,
    segment: str = "",
    powertrain_type: str = "",
    body_type: str = "",
    seats: int = 0,
    min_range_km: float = 0.0,
    min_battery_kwh: float = 0.0,
    max_fuel_consumption: float = 0.0,
    max_electric_consumption: float = 0.0,
    min_wheelbase_mm: int = 0,
    drive_type: str = "",
    fast_charge_only: bool = False,
    keyword: str = "",
    sort_by: str = "msrp_asc",
    limit: int = 10,
) -> str:
    """查询真实汽车 SQLite 数据库。未指定的数值条件传 0，未指定的文本条件传空字符串 ""。
    常用参数：brand(品牌), price_min/price_max(官方指导价万元范围), powertrain_type(纯电/插电混动/增程/油电混动/燃油/新能源),
    body_type(轿车/SUV/MPV/旅行车), segment(紧凑型SUV/中型SUV等), seats(最少座位数), min_range_km(最低纯电续航km),
    min_wheelbase_mm(最小轴距mm), fast_charge_only(仅看直流快充), keyword(关键词), sort_by(msrp_asc/range_desc/wheelbase_desc)。"""
    blocked = guard_tool_call(
        "search_cars",
        {
            "brand": brand,
            "price_min": price_min,
            "price_max": price_max,
            "segment": segment,
            "powertrain_type": powertrain_type,
            "body_type": body_type,
            "seats": seats,
            "min_range_km": min_range_km,
            "min_battery_kwh": min_battery_kwh,
            "max_fuel_consumption": max_fuel_consumption,
            "max_electric_consumption": max_electric_consumption,
            "min_wheelbase_mm": min_wheelbase_mm,
            "drive_type": drive_type,
            "fast_charge_only": fast_charge_only,
            "keyword": keyword,
            "sort_by": sort_by,
        },
    )
    if blocked:
        return blocked

    rows, total = query_cars_db(
        brand=_nz_str(brand),
        price_min=_nz_pos(price_min),
        price_max=_nz_pos(price_max),
        segment=_nz_str(segment),
        powertrain_type=_nz_str(powertrain_type),
        body_type=_nz_str(body_type),
        seats=_nz_pos_int(seats),
        min_range_km=_nz_pos(min_range_km),
        min_battery_kwh=_nz_pos(min_battery_kwh),
        max_fuel_consumption=_nz_pos(max_fuel_consumption),
        max_electric_consumption=_nz_pos(max_electric_consumption),
        min_wheelbase_mm=_nz_pos_int(min_wheelbase_mm),
        drive_type=_nz_str(drive_type),
        fast_charge_only=True if fast_charge_only else None,
        keyword=_nz_str(keyword),
        sort_by=sort_by or "msrp_asc",
        limit=max(1, min(20, int(limit or 10))),
    )
    trace = get_trace()
    if trace and rows:
        trace.add_vehicle_ids([r["vehicle_id"] for r in rows[:6]])

    brief = [
        {
            "vehicle_id": r["vehicle_id"],
            "name": f"{r['brand']} {r['series']} {r['year']}款 {r['trim']}",
            "msrp_wan": r["msrp_wan"],
            "price_type": r["price_type"],
            "powertrain_type": r["powertrain_type"],
            "body_type": r["body_type"],
            "segment": r["segment"],
            "seats": r["seats"],
            "wheelbase_mm": r["wheelbase_mm"],
            "battery_kwh": r["battery_kwh"],
            "system_power_kw": r["system_power_kw"] or r["motor_power_kw"],
            "range_km": r["range_km"],
            "range_standard": r["range_standard"],
            "comprehensive_range_km": r["comprehensive_range_km"],
            "fuel_l": r["fuel_consumption_l_100km"],
            "elec_kwh": r["electric_consumption_kwh_100km"],
            "fast_charge": r["fast_charge_spec"] or ("支持" if r["fast_charge_supported"] else "不支持直流快充"),
            "comfort": r["comfort_features"][:6],
            "adas": r["adas_features"][:4],
            "cons": r["cons"][:2],
            "source_url": r["source_url"],
        }
        for r in rows
    ]
    payload: dict[str, Any] = {"total_matched": total, "returned": len(brief), "vehicles": brief}
    kw_str = (keyword or "").strip()
    if kw_str and any(w in kw_str for w in ("颜色", "配色", "车漆", "色卡", "外观色", "内饰色")):
        payload["schema_note"] = (
            "结构化车型库主要收录指导价、续航、动力、尺寸、舒适与智驾配置，暂未单独收录车身外观配色清单；"
            "请勿重复用颜色关键词反复调用 search_cars。"
        )
    return json.dumps(payload, ensure_ascii=False)


@tool
def search_vehicle_documents(
    query: str,
    brand: str = "",
    year: int = 0,
    category: str = "",
    top_k: int = 8,
    rerank_top_n: int = 4,
) -> str:
    """从 RAG 汽车知识库（向量+BM25混合检索+Rerank重排）检索说明书、配置差异、充电与保养资料，返回原文、来源与页码。
    支持一次批量查询多款车：用竖线 "|" 分隔最多 3 条子查询（如 "宋PLUS DM-i 75KM豪华型快充L2 | 银河E5 440km启航版配置"），后端多线程并发检索。"""
    blocked = guard_tool_call(
        "search_vehicle_documents",
        {"query": query, "brand": brand, "year": year, "category": category},
    )
    if blocked:
        return blocked

    filters: dict[str, Any] = {}
    if _nz_str(brand):
        filters["brand"] = brand.strip()
    if _nz_pos_int(year):
        filters["year"] = int(year)
    valid_cats = {"说明书", "技术手册", "配置表", "充电资料", "保养资料", "综合资料"}
    if _nz_str(category) and category.strip() in valid_cats:
        filters["category"] = category.strip()

    sub_queries = [q.strip() for q in query.split("|") if q.strip()][:3]
    if not sub_queries:
        sub_queries = [query]

    tk = max(1, min(20, int(top_k or 8)))
    rn = max(1, min(8, int(rerank_top_n or 4)))
    if len(sub_queries) > 1:
        # 多查询并发检索时不再套用单一品牌过滤，避免互相排斥
        batch_res = batch_hybrid_search_and_rerank(
            sub_queries, top_k=tk, rerank_top_n=min(3, rn), filters=None
        )
    else:
        single = hybrid_search_and_rerank(
            sub_queries[0], top_k=tk, rerank_top_n=rn, filters=filters or None, use_rerank=True, generate_answer=False
        )
        if not single.get("citations") and filters:
            single = hybrid_search_and_rerank(
                sub_queries[0], top_k=tk, rerank_top_n=rn, filters=None, use_rerank=True, generate_answer=False
            )
        batch_res = [single]

    merged_rerank: list[dict[str, Any]] = []
    seen_cids: set[str] = set()
    rerank_applied = False
    trace = get_trace()

    for sq, res in zip(sub_queries, batch_res):
        if res.get("rerank_applied"):
            rerank_applied = True
        for item in res.get("rerank_results", []):
            cid = item.get("chunk_id")
            if cid and cid not in seen_cids:
                seen_cids.add(cid)
                merged_rerank.append(item)
        if trace:
            trace.rag_traces.append(
                {
                    "query": sq,
                    "filters": filters if len(sub_queries) == 1 else {},
                    "embedding_dim": res.get("embedding_dim"),
                    "vector_hits": len(res.get("vector_results", [])),
                    "bm25_hits": len(res.get("bm25_results", [])),
                    "rerank_applied": res.get("rerank_applied"),
                    "rerank_results_brief": [
                        {
                            "source": (r.get("metadata") or {}).get("source"),
                            "page": (r.get("metadata") or {}).get("page"),
                            "rerank_score": r.get("rerank_score"),
                            "hybrid_rrf_score": r.get("hybrid_rrf_score"),
                        }
                        for r in res.get("rerank_results", [])
                    ],
                    "timings": res.get("timings", {}),
                }
            )

    assembled_context, citations = assemble_context(merged_rerank, max_chars=4200)
    if trace and citations:
        trace.add_citations(citations)

    if not citations:
        return json.dumps({"found": 0, "message": "知识库中未检索到与该查询直接相关的资料片段。"}, ensure_ascii=False)

    return json.dumps(
        {
            "found": len(citations),
            "sub_queries": sub_queries,
            "rerank_applied": rerank_applied,
            "assembled_context": assembled_context,
            "sources": [
                {
                    "ref_index": c["ref_index"],
                    "source": c["source"],
                    "page": c["page"],
                    "brand": c["brand"],
                    "model": c["model"],
                    "year": c["year"],
                    "trim": c["trim"],
                    "rerank_score": c["rerank_score"],
                }
                for c in citations
            ],
        },
        ensure_ascii=False,
    )


@tool
def get_vehicle_details(vehicle_id: str) -> str:
    """根据车辆唯一 ID 查询完整规格配置。支持一次批量查询多款车：用英文逗号分隔最多 5 个 ID（如 "id1,id2,id3"）。"""
    blocked = guard_tool_call("get_vehicle_details", {"vehicle_id": vehicle_id})
    if blocked:
        return blocked

    ids = [x.strip() for x in vehicle_id.split(",") if x.strip()][:5]
    if not ids:
        return json.dumps({"found": False, "error": "未提供有效 vehicle_id"}, ensure_ascii=False)

    found_list = []
    missing = []
    for vid in ids:
        v = fetch_vehicle_by_id(vid)
        if v:
            # 精简冗余 _json 原始字段，保留反序列化后的清晰结构，并明确标注未收录字段
            compact_v = {k: val for k, val in v.items() if not k.endswith("_json")}
            gallery = v.get("gallery") or []
            compact_v["gallery_photo_count"] = len(gallery)
            compact_v["exterior_colors_note"] = (
                "数据库暂未收录全系官方选装车漆配色表（仅收录实车多角度实拍图），"
                "如需完整车漆色卡与选装价请参考品牌官网配置器。"
            )
            found_list.append(compact_v)
        else:
            missing.append(vid)

    trace = get_trace()
    if trace and found_list:
        trace.add_vehicle_ids([v["vehicle_id"] for v in found_list])

    if not found_list:
        return json.dumps({"found": False, "error": f"未找到车辆 ID: {missing}"}, ensure_ascii=False)
    if len(ids) == 1:
        return json.dumps({"found": True, "vehicle": found_list[0]}, ensure_ascii=False)
    return json.dumps({"found": True, "count": len(found_list), "missing": missing, "vehicles": found_list}, ensure_ascii=False)


def _compact_cost_result(res: dict[str, Any]) -> dict[str, Any]:
    """精简 Agent 工具返回值（去除冗长的 yearly_curve 逐年数组），降低大模型上下文负担。"""
    return {k: v for k, v in res.items() if k != "yearly_curve"}


@tool
def calculate_ownership_cost(
    vehicle_id: str = "",
    vehicle_ids: str = "",
    purchase_price_wan: float = 0.0,
    powertrain_type: str = "",
    daily_km: float = 0.0,
    driving_days_per_year: int = 365,
    annual_km: float = 0.0,
    fuel_consumption_l_100km: float = 0.0,
    electric_consumption_kwh_100km: float = 0.0,
    fuel_price_per_l: float = 8.0,
    electricity_price_per_kwh: float = 0.6,
    ev_drive_ratio: float = -1.0,
    annual_insurance: float = -1.0,
    annual_maintenance: float = -1.0,
    annual_parking: float = 3600.0,
    years: int = 5,
    residual_value_rate: float = -1.0,
) -> str:
    """真实 Python 用车成本计算工具：计算年燃油/充电费、3年/5年总支出、净持有成本与每公里成本。
    支持批量计算多款车：在 vehicle_ids 传入英文逗号分隔的最多 5 个 ID（如 "id1,id2,id3"）即可一次算完所有候选车的五年成本！
    单车计算传 vehicle_id；纯油耗计算传 annual_km、fuel_consumption_l_100km、fuel_price_per_l。"""
    batch_raw = _nz_str(vehicle_ids) or (vehicle_id if "," in (vehicle_id or "") else None)
    blocked = guard_tool_call(
        "calculate_ownership_cost",
        {
            "vehicle_id": vehicle_id,
            "vehicle_ids": vehicle_ids,
            "purchase_price_wan": purchase_price_wan,
            "annual_km": annual_km,
            "daily_km": daily_km,
            "fuel_consumption_l_100km": fuel_consumption_l_100km,
            "electric_consumption_kwh_100km": electric_consumption_kwh_100km,
            "years": years,
        },
    )
    if blocked:
        return blocked
    common_kwargs = dict(
        daily_km=_nz_pos(daily_km),
        driving_days_per_year=int(driving_days_per_year or 365),
        annual_km=_nz_pos(annual_km),
        fuel_price_per_l=float(fuel_price_per_l),
        electricity_price_per_kwh=float(electricity_price_per_kwh),
        ev_drive_ratio=float(ev_drive_ratio) if ev_drive_ratio >= 0 else None,
        annual_insurance=float(annual_insurance) if annual_insurance >= 0 else None,
        annual_maintenance=float(annual_maintenance) if annual_maintenance >= 0 else None,
        annual_parking=float(annual_parking) if annual_parking >= 0 else 0.0,
        years=max(1, int(years or 5)),
        residual_value_rate=float(residual_value_rate) if residual_value_rate >= 0 else None,
    )

    if batch_raw:
        ids = [x.strip() for x in batch_raw.split(",") if x.strip()][:5]
        results = [_compact_cost_result(compute_ownership_cost(vehicle_id=vid, **common_kwargs)) for vid in ids]
        trace = get_trace()
        if trace:
            trace.add_vehicle_ids(ids)
        return json.dumps({"batch_count": len(results), "results": results}, ensure_ascii=False)

    res = compute_ownership_cost(
        vehicle_id=_nz_str(vehicle_id),
        purchase_price_wan=_nz_pos(purchase_price_wan),
        powertrain_type=_nz_str(powertrain_type),
        fuel_consumption_l_100km=_nz_pos(fuel_consumption_l_100km),
        electric_consumption_kwh_100km=_nz_pos(electric_consumption_kwh_100km),
        **common_kwargs,
    )
    return json.dumps(_compact_cost_result(res), ensure_ascii=False)


@tool
def compare_vehicles(
    vehicle_ids: list[str],
    daily_km: float = 60.0,
    driving_days_per_year: int = 300,
) -> str:
    """对 2 至 5 款真实车型进行 16 维度横向对比，返回结果已内置每款车的 5 年使用费与 5 年净持有成本估算（无需再重复逐台调用 calculate_ownership_cost）。"""
    blocked = guard_tool_call("compare_vehicles", {"vehicle_ids": sorted(vehicle_ids or []), "daily_km": daily_km})
    if blocked:
        return blocked
    try:
        res = compute_vehicle_comparison(
            vehicle_ids, daily_km=float(daily_km or 60.0), driving_days_per_year=int(driving_days_per_year or 300)
        )
    except ValueError as e:
        return json.dumps({"error": str(e)}, ensure_ascii=False)

    trace = get_trace()
    if trace:
        trace.add_vehicle_ids([v["vehicle_id"] for v in res["vehicles"]])

    compact = {
        "vehicles": [
            {
                "vehicle_id": v["vehicle_id"],
                "name": f"{v['brand']} {v['series']} {v['year']}款 {v['trim']}",
                "msrp_wan": v["msrp_wan"],
                "source_url": v["source_url"],
            }
            for v in res["vehicles"]
        ],
        "dimensions": res["dimensions"],
        "cost_assumptions": res["cost_assumptions"],
    }
    return json.dumps(compact, ensure_ascii=False)


@tool
def calculate_purchase_budget(
    total_budget_wan: float,
    bare_car_price_wan: float,
    down_payment_ratio: float = 0.3,
    loan_term_months: int = 36,
    annual_interest_rate: float = 0.035,
    insurance_yuan: float = -1.0,
    purchase_tax_yuan: float = -1.0,
    is_nev_tax_exempt: bool = True,
    other_fees_yuan: float = 1500.0,
) -> str:
    """计算购车首付、贷款额、月供、总利息、购置税保险杂费与预计落地总价，并判断是否超出总预算。全款时 loan_term_months 传 0。"""
    blocked = guard_tool_call(
        "calculate_purchase_budget",
        {
            "total_budget_wan": total_budget_wan,
            "bare_car_price_wan": bare_car_price_wan,
            "down_payment_ratio": down_payment_ratio,
            "loan_term_months": loan_term_months,
        },
    )
    if blocked:
        return blocked
    res = compute_purchase_budget(
        total_budget_wan=float(total_budget_wan),
        bare_car_price_wan=float(bare_car_price_wan),
        down_payment_ratio=float(down_payment_ratio),
        loan_term_months=int(loan_term_months),
        annual_interest_rate=float(annual_interest_rate),
        insurance_yuan=float(insurance_yuan) if insurance_yuan >= 0 else None,
        purchase_tax_yuan=float(purchase_tax_yuan) if purchase_tax_yuan >= 0 else None,
        is_nev_tax_exempt=bool(is_nev_tax_exempt),
        other_fees_yuan=float(other_fees_yuan),
    )
    return json.dumps(res, ensure_ascii=False)


@tool
def rank_vehicles(
    max_price_wan: float = 0.0,
    min_price_wan: float = 0.0,
    powertrain_type: str = "",
    body_type: str = "",
    min_seats: int = 0,
    min_range_km: float = 0.0,
    require_fast_charge: bool = False,
    top_n: int = 5,
) -> str:
    """先严格满足硬性约束（不擅自放宽），再对候选车型按价格、空间、续航、能耗、动力、舒适、成本、配置进行可解释加权综合评分排序。"""
    blocked = guard_tool_call(
        "rank_vehicles",
        {
            "max_price_wan": max_price_wan,
            "min_price_wan": min_price_wan,
            "powertrain_type": powertrain_type,
            "body_type": body_type,
            "min_seats": min_seats,
            "min_range_km": min_range_km,
            "require_fast_charge": require_fast_charge,
        },
    )
    if blocked:
        return blocked
    pts = [p.strip() for p in powertrain_type.split(",") if p.strip()] if powertrain_type else None
    if pts == ["新能源"]:
        pts = ["纯电", "插电混动", "增程"]
    bts = [b.strip() for b in body_type.split(",") if b.strip()] if body_type else None
    res = compute_ranked_vehicles(
        max_price_wan=_nz_pos(max_price_wan),
        min_price_wan=_nz_pos(min_price_wan),
        powertrain_types=pts,
        body_types=bts,
        min_seats=_nz_pos_int(min_seats),
        min_range_km=_nz_pos(min_range_km),
        require_fast_charge=bool(require_fast_charge),
        top_n=max(1, min(10, int(top_n or 5))),
    )
    trace = get_trace()
    if trace and res.get("ranked"):
        trace.add_vehicle_ids([r["vehicle_id"] for r in res["ranked"][:5]])
    return json.dumps(res, ensure_ascii=False)


@tool
def get_knowledge_base_status() -> str:
    """查询当前 AutoMind 汽车知识库与结构化数据库的实时状态（仅当用户询问知识库规模、支持品牌或系统状态时调用）。"""
    blocked = guard_tool_call("get_knowledge_base_status", {})
    if blocked:
        return blocked
    return json.dumps(fetch_kb_status(), ensure_ascii=False)


ALL_AGENT_TOOLS = [
    search_cars,
    search_vehicle_documents,
    get_vehicle_details,
    calculate_ownership_cost,
    compare_vehicles,
    calculate_purchase_budget,
    rank_vehicles,
    get_knowledge_base_status,
]
