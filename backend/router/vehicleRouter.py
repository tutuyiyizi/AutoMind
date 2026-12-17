"""车型数据库、收藏、多车型对比、用车成本与购车预算接口路由。"""

from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from backend.config import settings
from backend.database.db import db_session
from backend.tools.car_tools import (
    compute_ownership_cost,
    compute_purchase_budget,
    compute_ranked_vehicles,
    compute_vehicle_comparison,
    fetch_vehicle_by_id,
    query_cars_db,
)

router = APIRouter(tags=["车型库与选车计算工具"])


@router.get("/api/vehicles", summary="多条件筛选与分页查询车型数据库")
def list_vehicles(
    brand: Optional[str] = None,
    price_min: Optional[float] = None,
    price_max: Optional[float] = None,
    segment: Optional[str] = None,
    powertrain_type: Optional[str] = None,
    body_type: Optional[str] = None,
    seats: Optional[int] = None,
    min_range_km: Optional[float] = None,
    drive_type: Optional[str] = None,
    fast_charge_only: Optional[bool] = None,
    keyword: Optional[str] = None,
    sort_by: str = Query(default="msrp_asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=200),
):
    offset = (page - 1) * page_size
    items, total = query_cars_db(
        brand=brand,
        price_min=price_min,
        price_max=price_max,
        segment=segment,
        powertrain_type=powertrain_type,
        body_type=body_type,
        seats=seats,
        min_range_km=min_range_km,
        drive_type=drive_type,
        fast_charge_only=fast_charge_only,
        keyword=keyword,
        sort_by=sort_by,
        limit=page_size,
        offset=offset,
    )
    return {
        "code": 200,
        "msg": "ok",
        "data": {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
        },
    }


@router.get("/api/vehicles/meta/filters", summary="获取车型筛选器可选项元数据")
def vehicle_filter_options():
    with db_session() as conn:
        brands = [r[0] for r in conn.execute("SELECT DISTINCT brand FROM vehicles WHERE is_test_data=0 ORDER BY brand").fetchall()]
        powertrains = [r[0] for r in conn.execute("SELECT DISTINCT powertrain_type FROM vehicles WHERE is_test_data=0 ORDER BY powertrain_type").fetchall()]
        segments = [r[0] for r in conn.execute("SELECT DISTINCT segment FROM vehicles WHERE is_test_data=0 ORDER BY segment").fetchall()]
        body_types = [r[0] for r in conn.execute("SELECT DISTINCT body_type FROM vehicles WHERE is_test_data=0 ORDER BY body_type").fetchall()]
        seats = [r[0] for r in conn.execute("SELECT DISTINCT seats FROM vehicles WHERE is_test_data=0 ORDER BY seats").fetchall()]
        price_bounds = conn.execute("SELECT MIN(msrp_wan), MAX(msrp_wan) FROM vehicles WHERE is_test_data=0").fetchone()
    return {
        "code": 200,
        "msg": "ok",
        "data": {
            "brands": brands,
            "powertrain_types": powertrains,
            "segments": segments,
            "body_types": body_types,
            "seats": seats,
            "price_min": price_bounds[0] or 0,
            "price_max": price_bounds[1] or 50,
        },
    }


@router.get("/api/vehicles/{vehicle_id}", summary="获取单一车型配置版本详情")
def vehicle_detail(vehicle_id: str):
    v = fetch_vehicle_by_id(vehicle_id)
    if not v:
        raise HTTPException(status_code=404, detail="未找到该车型记录")
    return {"code": 200, "msg": "ok", "data": v}


@router.get("/api/favorites", summary="获取收藏车型列表")
def get_favorites():
    with db_session() as conn:
        ids = [r[0] for r in conn.execute("SELECT vehicle_id FROM favorites ORDER BY created_at DESC").fetchall()]
    items = [v for vid in ids if (v := fetch_vehicle_by_id(vid)) is not None]
    return {"code": 200, "msg": "ok", "data": {"ids": ids, "items": items}}


@router.post("/api/favorites/{vehicle_id}", summary="收藏指定车型")
def add_favorite(vehicle_id: str):
    if not fetch_vehicle_by_id(vehicle_id):
        raise HTTPException(status_code=404, detail="车型不存在")
    with db_session() as conn:
        conn.execute("INSERT OR IGNORE INTO favorites (vehicle_id) VALUES (?)", (vehicle_id,))
    return {"code": 200, "msg": "ok", "data": {"vehicle_id": vehicle_id, "favorited": True}}


@router.delete("/api/favorites/{vehicle_id}", summary="取消收藏指定车型")
def remove_favorite(vehicle_id: str):
    with db_session() as conn:
        conn.execute("DELETE FROM favorites WHERE vehicle_id = ?", (vehicle_id,))
    return {"code": 200, "msg": "ok", "data": {"vehicle_id": vehicle_id, "favorited": False}}


class CompareRequest(BaseModel):
    vehicle_ids: list[str] = Field(..., min_length=2, max_length=5)
    daily_km: float = Field(default=60.0, ge=1)
    driving_days_per_year: int = Field(default=300, ge=1, le=366)
    fuel_price_per_l: float = Field(default=8.0, ge=0)
    electricity_price_per_kwh: float = Field(default=0.6, ge=0)


@router.post("/api/compare", summary="2-5 款车型多维度对比及图表数据")
def compare_endpoint(req: CompareRequest):
    try:
        res = compute_vehicle_comparison(
            req.vehicle_ids,
            daily_km=req.daily_km,
            driving_days_per_year=req.driving_days_per_year,
            fuel_price_per_l=req.fuel_price_per_l,
            electricity_price_per_kwh=req.electricity_price_per_kwh,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"code": 200, "msg": "ok", "data": res}


def _build_compare_prompt(comp: dict) -> tuple[str, list[str]]:
    summary_lines = []
    for d in comp["dimensions"]:
        summary_lines.append(f"- {d['label']}: " + " | ".join(d["values"]))
    names = [f"{v['brand']} {v['series']} {v['year']}款 {v['trim']} ({v['msrp_wan']}万)" for v in comp["vehicles"]]
    prompt = (
        "你是 AutoMind 专业汽车评测顾问。请严格依据下方真实数据库对比结果，给出精炼客观的综合对比结论（控制在 450–700 字）。\n"
        "要求：\n"
        "1. 用清晰 Markdown 分三节输出：「核心差异速览」「各车型优缺点」「不同购车人群推荐结论」；\n"
        "2. 严禁编造表中未出现的参数；\n"
        "3. 明确区分官方参数与 5 年用车成本估算。\n\n"
        f"对比车型：{' vs '.join(names)}\n\n"
        "结构化对比明细：\n" + "\n".join(summary_lines)
    )
    return prompt, names


@router.post("/api/compare/analyze", summary="基于真实对比数据生成 AI 综合对比点评")
def compare_ai_analyze(req: CompareRequest):
    if not settings.api_key_configured:
        raise HTTPException(status_code=400, detail="尚未配置模型 API Key，请点击右上角「模型配置」完成设置")
    try:
        comp = compute_vehicle_comparison(
            req.vehicle_ids,
            daily_km=req.daily_km,
            driving_days_per_year=req.driving_days_per_year,
            fuel_price_per_l=req.fuel_price_per_l,
            electricity_price_per_kwh=req.electricity_price_per_kwh,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    prompt, names = _build_compare_prompt(comp)
    llm = ChatOpenAI(
        api_key=settings.api_key or ("ollama" if settings.is_local_provider else ""),
        base_url=settings.base_url,
        model=settings.llm_model,
        temperature=0.25,
        max_tokens=1100,
        timeout=60,
    )
    resp = llm.invoke(prompt)
    analysis = resp.content if hasattr(resp, "content") else str(resp)
    return {"code": 200, "msg": "ok", "data": {"analysis": analysis, "vehicles": names}}


@router.post("/api/compare/analyze/stream", summary="SSE 流式生成多车型 AI 综合对比点评")
async def compare_ai_analyze_stream(req: CompareRequest):
    if not settings.api_key_configured:
        raise HTTPException(status_code=400, detail="尚未配置模型 API Key，请点击右上角「模型配置」完成设置")
    try:
        comp = compute_vehicle_comparison(
            req.vehicle_ids,
            daily_km=req.daily_km,
            driving_days_per_year=req.driving_days_per_year,
            fuel_price_per_l=req.fuel_price_per_l,
            electricity_price_per_kwh=req.electricity_price_per_kwh,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    prompt, names = _build_compare_prompt(comp)

    async def _gen():
        llm = ChatOpenAI(
            api_key=settings.api_key or ("ollama" if settings.is_local_provider else ""),
            base_url=settings.base_url,
            model=settings.llm_model,
            temperature=0.25,
            max_tokens=1100,
            streaming=True,
            timeout=60,
        )
        full_parts: list[str] = []
        try:
            async for chunk in llm.astream(prompt):
                text = chunk.content if isinstance(chunk.content, str) else ""
                if text:
                    full_parts.append(text)
                    yield f"data: {json.dumps({'type': 'token', 'content': text}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'analysis': ''.join(full_parts), 'vehicles': names}, ensure_ascii=False)}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'type': 'error', 'message': f'AI 对比分析生成失败：{exc}'}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


class CostRequest(BaseModel):
    vehicle_id: Optional[str] = None
    purchase_price_wan: Optional[float] = Field(default=None, ge=0)
    powertrain_type: Optional[str] = None
    daily_km: Optional[float] = Field(default=None, ge=0)
    driving_days_per_year: int = Field(default=365, ge=1, le=366)
    annual_km: Optional[float] = Field(default=None, ge=0)
    fuel_consumption_l_100km: Optional[float] = Field(default=None, ge=0)
    electric_consumption_kwh_100km: Optional[float] = Field(default=None, ge=0)
    fuel_price_per_l: float = Field(default=8.0, ge=0)
    electricity_price_per_kwh: float = Field(default=0.6, ge=0)
    ev_drive_ratio: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    annual_insurance: Optional[float] = Field(default=None, ge=0)
    annual_maintenance: Optional[float] = Field(default=None, ge=0)
    annual_parking: float = Field(default=3600.0, ge=0)
    years: int = Field(default=5, ge=1, le=15)
    residual_value_rate: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    residual_value_yuan: Optional[float] = Field(default=None, ge=0)


@router.post("/api/cost", summary="用车成本实时计算接口")
def cost_endpoint(req: CostRequest):
    res = compute_ownership_cost(**req.model_dump())
    return {"code": 200, "msg": "ok", "data": res}


class BudgetRequest(BaseModel):
    total_budget_wan: float = Field(..., gt=0)
    bare_car_price_wan: float = Field(..., gt=0)
    down_payment_ratio: float = Field(default=0.3, ge=0.0, le=1.0)
    loan_term_months: int = Field(default=36, ge=0, le=84)
    annual_interest_rate: float = Field(default=0.035, ge=0.0, le=0.3)
    insurance_yuan: Optional[float] = Field(default=None, ge=0)
    purchase_tax_yuan: Optional[float] = Field(default=None, ge=0)
    is_nev_tax_exempt: bool = True
    nev_tax_exempt_cap_yuan: float = Field(default=30000.0, ge=0)
    other_fees_yuan: float = Field(default=1500.0, ge=0)


@router.post("/api/budget", summary="购车预算与贷款月供计算接口")
def budget_endpoint(req: BudgetRequest):
    res = compute_purchase_budget(**req.model_dump())
    return {"code": 200, "msg": "ok", "data": res}


class RankRequest(BaseModel):
    vehicle_ids: Optional[list[str]] = None
    max_price_wan: Optional[float] = None
    min_price_wan: Optional[float] = None
    powertrain_types: Optional[list[str]] = None
    body_types: Optional[list[str]] = None
    min_seats: Optional[int] = None
    min_range_km: Optional[float] = None
    require_fast_charge: bool = False
    weights: Optional[dict[str, float]] = None
    top_n: int = Field(default=5, ge=1, le=15)


@router.post("/api/rank", summary="个性化硬约束+加权可解释推荐评分接口")
def rank_endpoint(req: RankRequest):
    res = compute_ranked_vehicles(**req.model_dump())
    return {"code": 200, "msg": "ok", "data": res}
