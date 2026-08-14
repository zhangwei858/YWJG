"""质量分析服务：指标定义、指标数据、趋势分析、科室汇总。

设计稿第5轮 §三 质量分析 API。
"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import NotFoundError, ValidationError
from ..database import db
from ..schemas.quality_dashboard import (
    QualityDataCreate,
    QualityDataQuery,
    QualityDeptSummaryQuery,
    QualityIndicatorQuery,
    QualityTrendQuery,
)

logger = logging.getLogger(__name__)

CATEGORY_MAP = {
    "supervision": "督导检查",
    "incident": "不良事件",
    "credential": "资质授权",
    "surgery": "重大手术",
    "consultation": "会诊管理",
}


async def list_indicators(req: QualityIndicatorQuery) -> list[dict]:
    """质量指标列表。"""
    where = "WHERE is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if req.category:
        where += f" AND category = ${idx}"; args.append(req.category); idx += 1
    if req.is_active is not None:
        where += f" AND is_active = ${idx}"; args.append(req.is_active); idx += 1

    rows = await db.fetch(
        f"""
        SELECT id, indicator_code, indicator_name, category, formula, data_source,
               target_value, threshold_low, threshold_high, unit, refresh_cycle,
               is_active, created_at, updated_at
        FROM quality_indicator
        {where}
        ORDER BY category, sort_order NULLS LAST, id
        """.replace("sort_order NULLS LAST, id", "id") if False else
        f"""
        SELECT id, indicator_code, indicator_name, category, formula, data_source,
               target_value, threshold_low, threshold_high, unit, refresh_cycle,
               is_active, created_at, updated_at
        FROM quality_indicator
        {where}
        ORDER BY category, id
        """,
        *args,
    )
    return [_format_indicator(r) for r in rows]


async def list_quality_data(req: QualityDataQuery) -> list[dict]:
    """指标数据查询。"""
    where = "WHERE qd.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if req.indicator_code:
        where += f" AND qd.indicator_code = ${idx}"; args.append(req.indicator_code); idx += 1
    if req.dept_id:
        where += f" AND qd.dept_id = ${idx}"; args.append(req.dept_id); idx += 1
    if req.start_date:
        where += f" AND qd.period_start >= ${idx}"; args.append(req.start_date); idx += 1
    if req.end_date:
        where += f" AND qd.period_end <= ${idx}"; args.append(req.end_date); idx += 1

    rows = await db.fetch(
        f"""
        SELECT qd.id, qd.indicator_code, qd.dept_id, qd.period_start, qd.period_end,
               qd.value, qd.unit, qd.source_note, qd.created_at,
               qi.indicator_name, qi.category, qi.target_value, qi.threshold_low, qi.threshold_high,
               d.dept_name
        FROM quality_data qd
        LEFT JOIN quality_indicator qi ON qd.indicator_code = qi.indicator_code
        LEFT JOIN department d ON qd.dept_id = d.id
        {where}
        ORDER BY qd.period_start DESC, qd.indicator_code
        """,
        *args,
    )
    return [
        {
            "id": r["id"],
            "indicator_code": r["indicator_code"],
            "indicator_name": r["indicator_name"] or "",
            "category": r["category"] or "",
            "category_name": CATEGORY_MAP.get(r["category"], r["category"] or ""),
            "dept_id": r["dept_id"],
            "dept_name": r["dept_name"] or "全院",
            "period_start": r["period_start"].isoformat() if r["period_start"] else None,
            "period_end": r["period_end"].isoformat() if r["period_end"] else None,
            "value": float(r["value"]) if r["value"] is not None else None,
            "unit": r["unit"] or "",
            "target_value": float(r["target_value"]) if r["target_value"] is not None else None,
            "threshold_low": float(r["threshold_low"]) if r["threshold_low"] is not None else None,
            "threshold_high": float(r["threshold_high"]) if r["threshold_high"] is not None else None,
            "source_note": r["source_note"] or "",
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        }
        for r in rows
    ]


async def create_quality_data(req: QualityDataCreate, user_id: int) -> dict:
    """录入指标数据。"""
    if req.period_end < req.period_start:
        raise ValidationError("结束日期不能早于开始日期")
    # 验证指标存在
    indicator = await db.fetchrow(
        "SELECT indicator_code, unit FROM quality_indicator WHERE indicator_code = $1 AND is_deleted = 0",
        req.indicator_code,
    )
    if not indicator:
        raise NotFoundError(f"指标 {req.indicator_code} 不存在")
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "quality_data")
        row = await conn.fetchrow(
            """
            INSERT INTO quality_data (indicator_code, dept_id, period_start, period_end, value, unit, source_note, created_by)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            ON CONFLICT (indicator_code, dept_id, period_start)
            DO UPDATE SET value = EXCLUDED.value, unit = EXCLUDED.unit, source_note = EXCLUDED.source_note,
                          updated_at = NOW(), updated_by = $8
            RETURNING id
            """,
            req.indicator_code, req.dept_id, req.period_start, req.period_end,
            req.value, req.unit or indicator["unit"], req.source_note, user_id,
        )
    logger.info("质量数据录入: id=%s code=%s value=%s", row["id"], req.indicator_code, req.value)
    # 同步刷新物化视图
    try:
        await db.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY mv_quality_trend_monthly")
    except Exception as e:
        logger.warning("物化视图刷新失败（不影响主流程）: %s", e)
    return {"data_id": row["id"], "indicator_code": req.indicator_code}


async def get_trends(req: QualityTrendQuery) -> dict:
    """趋势分析：基于物化视图查询近N个月趋势。"""
    if not req.indicator_code:
        # 无指标过滤时返回空趋势
        return {"indicator_code": None, "indicator_name": "全部指标", "unit": "", "target_value": None, "threshold_low": None, "threshold_high": None, "points": []}
    # 先校验指标存在
    indicator = await db.fetchrow(
        "SELECT indicator_code, indicator_name, unit, target_value, threshold_low, threshold_high "
        "FROM quality_indicator WHERE indicator_code = $1 AND is_deleted = 0",
        req.indicator_code,
    )
    if not indicator:
        raise NotFoundError(f"指标 {req.indicator_code} 不存在")

    rows = await db.fetch(
        """
        SELECT indicator_code, dept_id, month, avg_value, max_value, min_value
        FROM mv_quality_trend_monthly
        WHERE indicator_code = $1
            AND (dept_id = $2 OR ($2 IS NULL AND dept_id IS NULL))
            AND month >= DATE_TRUNC('month', CURRENT_DATE - ($3 || ' months')::interval)
        ORDER BY month ASC
        """,
        req.indicator_code, req.dept_id, str(req.months),
    )
    return {
        "indicator_code": req.indicator_code,
        "indicator_name": indicator["indicator_name"],
        "unit": indicator["unit"] or "",
        "target_value": float(indicator["target_value"]) if indicator["target_value"] is not None else None,
        "threshold_low": float(indicator["threshold_low"]) if indicator["threshold_low"] is not None else None,
        "threshold_high": float(indicator["threshold_high"]) if indicator["threshold_high"] is not None else None,
        "points": [
            {
                "month": r["month"].isoformat() if r["month"] else None,
                "avg_value": float(r["avg_value"]) if r["avg_value"] is not None else None,
                "max_value": float(r["max_value"]) if r["max_value"] is not None else None,
                "min_value": float(r["min_value"]) if r["min_value"] is not None else None,
            }
            for r in rows
        ],
    }


async def get_dept_summary(req: QualityDeptSummaryQuery) -> dict:
    """科室质量汇总：各科室最近一期指标值对比。"""
    where = "WHERE qd.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if req.indicator_code:
        where += f" AND qd.indicator_code = ${idx}"; args.append(req.indicator_code); idx += 1
    if req.dept_id:
        where += f" AND qd.dept_id = ${idx}"; args.append(req.dept_id); idx += 1

    rows = await db.fetch(
        f"""
        WITH latest AS (
            SELECT DISTINCT ON (qd.indicator_code, qd.dept_id)
                   qd.indicator_code, qd.dept_id, qd.period_start, qd.period_end,
                   qd.value, qd.unit,
                   qi.indicator_name, qi.category, qi.target_value,
                   qi.threshold_low, qi.threshold_high,
                   d.dept_name
            FROM quality_data qd
            LEFT JOIN quality_indicator qi ON qd.indicator_code = qi.indicator_code
            LEFT JOIN department d ON qd.dept_id = d.id
            {where}
            ORDER BY qd.indicator_code, qd.dept_id, qd.period_start DESC
        )
        SELECT * FROM latest
        ORDER BY category, indicator_code, dept_name NULLS FIRST
        """,
        *args,
    )
    items = [
        {
            "indicator_code": r["indicator_code"],
            "indicator_name": r["indicator_name"] or "",
            "category": r["category"] or "",
            "category_name": CATEGORY_MAP.get(r["category"], r["category"] or ""),
            "dept_id": r["dept_id"],
            "dept_name": r["dept_name"] or "全院",
            "period_start": r["period_start"].isoformat() if r["period_start"] else None,
            "period_end": r["period_end"].isoformat() if r["period_end"] else None,
            "value": float(r["value"]) if r["value"] is not None else None,
            "unit": r["unit"] or "",
            "target_value": float(r["target_value"]) if r["target_value"] is not None else None,
            "threshold_low": float(r["threshold_low"]) if r["threshold_low"] is not None else None,
            "threshold_high": float(r["threshold_high"]) if r["threshold_high"] is not None else None,
            "status": _eval_status(r["value"], r["threshold_low"], r["threshold_high"]),
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


def _eval_status(value, low, high) -> str:
    """根据阈值评估状态。"""
    if value is None:
        return "unknown"
    v = float(value)
    if low is not None and v < float(low):
        return "warning"
    if high is not None and v > float(high):
        return "warning"
    return "normal"


def _format_indicator(r) -> dict:
    return {
        "id": r["id"],
        "indicator_code": r["indicator_code"],
        "indicator_name": r["indicator_name"],
        "category": r["category"],
        "category_name": CATEGORY_MAP.get(r["category"], r["category"]),
        "formula": r["formula"],
        "data_source": r["data_source"] or "",
        "target_value": float(r["target_value"]) if r["target_value"] is not None else None,
        "threshold_low": float(r["threshold_low"]) if r["threshold_low"] is not None else None,
        "threshold_high": float(r["threshold_high"]) if r["threshold_high"] is not None else None,
        "unit": r["unit"] or "",
        "refresh_cycle": r["refresh_cycle"],
        "is_active": r["is_active"],
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        "updated_at": r["updated_at"].isoformat() if r["updated_at"] else None,
    }
