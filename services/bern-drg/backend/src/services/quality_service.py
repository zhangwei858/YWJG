"""bern-drg 质量分析服务。

/quality/trends、/quality/dept-summary 返回包装形状（{"points": [...]} /
{"items": [...], "total": n}），对齐前端 api/quality.ts 的
QualityTrendResult / QualityDeptSummary 契约（与 quota 服务同源），
SQL 见 ../sql/quality.py。
"""
from __future__ import annotations
import calendar
import logging
from datetime import date
from typing import Any
from ..core.exceptions import ValidationError
from ..schemas.quality import (
    QualityDataCreate,
    QualityIndicatorQuery,
    QualityDataQuery,
    QualityTrendQuery,
    QualityDeptSummaryQuery,
)
from ..sql import quality as sql

logger = logging.getLogger(__name__)

# 医政过程指标自动取数（数据源归位 administration）：禁止手工录入，汇总以实时计算为准
AUTO_ADMIN_CODES = frozenset({
    "SV_DONE", "SV_FIX", "INC_FIX",
    "CRED_VALID", "CRED_EXP",
    "CONSULT_TIME", "CONSULT_DONE",
})


async def list_indicators(req: QualityIndicatorQuery) -> list[dict]:
    return await sql.list_indicators(req)


async def list_data(req: QualityDataQuery) -> list[dict]:
    """查询质量指标数据明细；医政过程指标以实时计算值覆盖当月行。"""
    rows = await sql.list_data(req)
    await _overlay_admin_rows(rows, req)
    return rows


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
        "points": await _trend_points_with_admin(req, rows),
    }


async def create_data(req: QualityDataCreate, user_id: int | None = None) -> dict:
    """质量指标数据录入（质量看板"新增数据"）。

    落库 quota.t_quota_qc_data（质量域对应表，GET /quality/data 同源）：
    - dept_id 空 → 0（全院哨兵，唯一键 NULL 不参与去重故用 0，与 quota 服务一致）
    - 唯一键 (indicator_code, dept_id, period_start) 冲突时按新值覆盖（幂等录入）
    - created_by 记录录入人，审计触发器留痕
    """
    if req.indicator_code in AUTO_ADMIN_CODES:
        raise ValidationError("该指标由医政业务数据自动计算，不支持手工录入")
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
    await _overlay_admin_metrics(items, req)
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


async def _overlay_admin_metrics(items: list[dict], req: QualityDeptSummaryQuery) -> None:
    """用医政业务数据实时值覆盖看板汇总（数据源归位 administration）。

    覆盖范围：7 项自动指标（督导/不良事件/资质/会诊）；手术安全核查无业务数据源保留手工。
    """
    auto_rows = await sql.fetch_admin_metrics()
    today = date.today()
    period_start = today.replace(day=1)
    period_end = today.replace(day=calendar.monthrange(today.year, today.month)[1])
    by_key = {(it["indicator_code"], int(it["dept_id"] or 0)): it for it in items}
    meta_by_code: dict[str, dict] = {}
    for it in items:
        meta_by_code.setdefault(it["indicator_code"], it)
    dept_names: dict[int, str] = {}
    for r in auto_rows:
        dept_id = int(r["dept_id"] or 0)
        if r["dept_name"]:
            dept_names[dept_id] = r["dept_name"]
    for r in auto_rows:
        code = r["indicator_code"]
        dept_id = int(r["dept_id"] or 0)
        if req.indicator_code and code != req.indicator_code:
            continue
        if req.dept_id and dept_id != req.dept_id:
            continue
        value = _as_float(r["value"])
        it = by_key.get((code, dept_id))
        if it is not None:
            it["value"] = value
            it["period_start"] = period_start.isoformat()
            it["period_end"] = period_end.isoformat()
            it["status"] = _eval_status(value, it["threshold_low"], it["threshold_high"])
            continue
        base = meta_by_code.get(code)
        if base is None:
            continue
        new_item = {
            **base,
            "dept_id": dept_id or None,
            "dept_name": dept_names.get(dept_id) or "全院",
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "value": value,
        }
        new_item["status"] = _eval_status(value, new_item["threshold_low"], new_item["threshold_high"])
        items.append(new_item)
        by_key[(code, dept_id)] = new_item


async def _overlay_admin_rows(rows: list[dict], req: QualityDataQuery) -> None:
    """明细表：自动指标以当月实时值覆盖/补齐（与汇总口径一致）。"""
    auto_rows = await sql.fetch_admin_metrics()
    units = await sql.fetch_units_map()
    today = date.today()
    period_start = today.replace(day=1)
    period_end = today.replace(day=calendar.monthrange(today.year, today.month)[1])
    existing = {
        (r["indicator_code"], int(r["dept_id"] or 0), r["period_start"].isoformat()):
            r
        for r in rows
        if r.get("period_start") is not None
    }
    for a in auto_rows:
        code = a["indicator_code"]
        dept_id = int(a["dept_id"] or 0)
        if req.indicator_code and code != req.indicator_code:
            continue
        if req.dept_id and dept_id != req.dept_id:
            continue
        if req.start_date and period_start < req.start_date:
            continue
        if req.end_date and period_end > req.end_date:
            continue
        value = _as_float(a["value"])
        row = existing.get((code, dept_id, period_start.isoformat()))
        if row is not None:
            row["value"] = value
            row["period_end"] = period_end
            continue
        new_row = {
            "indicator_code": code,
            "dept_id": dept_id,
            "period_start": period_start,
            "period_end": period_end,
            "value": value,
            "unit": units.get(code, ""),
            "dept_name": a["dept_name"] or "全院",
        }
        rows.append(new_row)
        existing[(code, dept_id, period_start.isoformat())] = new_row
    rows.sort(key=lambda r: (r["period_start"], r["indicator_code"]), reverse=True)


async def _trend_points_with_admin(req: QualityTrendQuery, rows: list[dict]) -> list[dict]:
    """趋势点：自动指标把当月点替换为实时计算值（全院或指定科室口径）。"""
    points = [
        {
            "month": r["month"],
            "avg_value": _as_float(r["avg_value"]),
            "max_value": _as_float(r["max_value"]),
            "min_value": _as_float(r["min_value"]),
        }
        for r in rows
    ]
    if req.indicator_code not in AUTO_ADMIN_CODES:
        return points
    auto_rows = await sql.fetch_admin_metrics()
    target_dept = req.dept_id or 0
    match = next(
        (a for a in auto_rows
         if a["indicator_code"] == req.indicator_code and int(a["dept_id"] or 0) == target_dept),
        None,
    )
    if match is None or match["value"] is None:
        return points
    value = _as_float(match["value"])
    month = date.today().strftime("%Y-%m")
    points = [p for p in points if p["month"] != month]
    points.append({"month": month, "avg_value": value, "max_value": value, "min_value": value})
    points.sort(key=lambda p: p["month"])
    return points
