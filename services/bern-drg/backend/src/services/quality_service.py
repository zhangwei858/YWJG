"""bern-drg 质量分析服务。

/quality/trends、/quality/dept-summary 返回包装形状（{"points": [...]} /
{"items": [...], "total": n}），对齐前端 api/quality.ts 的
QualityTrendResult / QualityDeptSummary 契约（与 quota 服务同源），
SQL 见 ../sql/quality.py。
"""
from __future__ import annotations
import logging
from typing import Any
from ..schemas.quality import (
    QualityDataCreate,
    QualityIndicatorQuery,
    QualityDataQuery,
    QualityTrendQuery,
    QualityDeptSummaryQuery,
)
from ..sql import quality as sql

logger = logging.getLogger(__name__)


async def list_indicators(req: QualityIndicatorQuery) -> list[dict]:
    return await sql.list_indicators(req)


async def list_data(req: QualityDataQuery) -> list[dict]:
    return await sql.list_data(req)


async def get_trends(req: QualityTrendQuery) -> dict:
    """趋势分析：近 N 个月按月聚合，返回 QualityTrendResult 契约形状。

    指标不存在时返回空 points（前端清空图表），不抛错（沿用本服务既有语义）。
    """
    meta = await sql.fetch_indicator_meta(req.indicator_code)
    rows = await sql.fetch_trend_points(req.indicator_code, req.months, req.dept_id)
    return {
        "indicator_code": req.indicator_code,
        "indicator_name": (meta["indicator_name"] or req.indicator_code) if meta else req.indicator_code,
        "unit": (meta["unit"] or "") if meta else "",
        "target_value": _as_float(meta["target_value"]) if meta else None,
        "threshold_low": _as_float(meta["threshold_low"]) if meta else None,
        "threshold_high": _as_float(meta["threshold_high"]) if meta else None,
        "points": [
            {
                "month": r["month"],
                "avg_value": _as_float(r["avg_value"]),
                "max_value": _as_float(r["max_value"]),
                "min_value": _as_float(r["min_value"]),
            }
            for r in rows
        ],
    }


async def create_data(req: QualityDataCreate, user_id: int | None = None) -> dict:
    """质量指标数据录入（质量看板"新增数据"）。

    落库 quota.t_quota_qc_data（质量域对应表，GET /quality/data 同源）：
    - dept_id 空 → 0（全院哨兵，唯一键 NULL 不参与去重故用 0，与 quota 服务一致）
    - 唯一键 (indicator_code, dept_id, period_start) 冲突时按新值覆盖（幂等录入）
    - created_by 记录录入人，审计触发器留痕
    """
    dept_id = req.dept_id if req.dept_id is not None else 0
    row = await sql.create_data(req, user_id=user_id)
    logger.info(
        "质量数据录入 indicator=%s dept=%s period=%s by user=%s -> id=%s",
        req.indicator_code, dept_id, req.period_start, user_id,
        row["id"] if row else None,
    )
    if row is None:
        return {"indicator_code": req.indicator_code, "dept_id": dept_id,
                "period_start": str(req.period_start)}
    return {
        "id": int(row["id"]),
        "indicator_code": row["indicator_code"],
        "dept_id": int(row["dept_id"]),
        "period_start": str(row["period_start"]),
        "period_end": str(row["period_end"]),
        "value": float(row["value"]) if row["value"] is not None else None,
        "unit": row["unit"],
    }


async def get_dept_summary(req: QualityDeptSummaryQuery) -> dict:
    """科室质量汇总：各科室最近一期指标值，返回 QualityDeptSummary 契约形状。"""
    rows = await sql.fetch_dept_summary(req)
    items = [
        {
            "indicator_code": r["indicator_code"],
            "indicator_name": r["indicator_name"] or "",
            "category": r["category"] or "",
            "category_name": sql.CATEGORY_MAP.get(r["category"], r["category"] or ""),
            "dept_id": r["dept_id"] or None,
            "dept_name": r["dept_name"] or "全院",
            "period_start": r["period_start"].isoformat() if r["period_start"] else None,
            "period_end": r["period_end"].isoformat() if r["period_end"] else None,
            "value": _as_float(r["value"]),
            "unit": r["unit"] or "",
            "target_value": _as_float(r["target_value"]),
            "threshold_low": _as_float(r["threshold_low"]),
            "threshold_high": _as_float(r["threshold_high"]),
            "status": _eval_status(r["value"], r["threshold_low"], r["threshold_high"]),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _as_float(v: Any) -> float | None:
    """DECIMAL/数值安全转 float（None 透传）。"""
    return float(v) if v is not None else None


def _eval_status(value: Any, low: Any, high: Any) -> str:
    """根据阈值评估状态（与 quota 服务同口径：unknown/warning/normal）。"""
    if value is None:
        return "unknown"
    v = float(value)
    if low is not None and v < float(low):
        return "warning"
    if high is not None and v > float(high):
        return "warning"
    return "normal"
