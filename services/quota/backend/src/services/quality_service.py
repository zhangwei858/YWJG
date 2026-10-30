"""质量分析服务：指标定义、指标数据、趋势分析、科室汇总。

设计稿第5轮 §三 质量分析 API。
SQL 集中在 sql/quality（S7 起），本模块只做编排与状态评估。
"""
from __future__ import annotations

import logging
from datetime import date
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
from ..sql import quality as sql
from ..utils.tz import today_cn

logger = logging.getLogger(__name__)

CATEGORY_MAP = {
    "supervision": "督导检查",
    "incident": "不良事件",
    "credential": "资质授权",
    "surgery": "重大手术",
    "consult": "会诊管理",
}


async def list_indicators(req: QualityIndicatorQuery) -> list[dict]:
    """质量指标列表。"""
    where, args = sql.indicator_where(req.category, req.is_active)

    rows = await db.fetch(
        sql.indicator_list_sql(where),
        *args,
    )
    return [_format_indicator(r) for r in rows]


async def list_quality_data(req: QualityDataQuery) -> list[dict]:
    """指标数据查询（P2-7：分页 LIMIT，默认 20 条/页、上限 100；响应保持数组形状）。"""
    where, args, idx = sql.data_where(req.indicator_code, req.dept_id, req.start_date, req.end_date)

    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        sql.data_list_sql(where, idx),
        *args,
        req.page_size,
        offset,
    )
    return [
        {
            "id": r["id"],
            "indicator_code": r["indicator_code"],
            "indicator_name": r["indicator_name"] or "",
            "category": r["category"] or "",
            "category_name": CATEGORY_MAP.get(r["category"], r["category"] or ""),
            "dept_id": r["dept_id"] or None,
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
    indicator = await db.fetchrow(sql.QUALITY_INDICATOR_CODE_UNIT, req.indicator_code)
    if not indicator:
        raise NotFoundError(f"指标 {req.indicator_code} 不存在")
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_quota_qc_data")
        new_id = await conn.insert(
            sql.QUALITY_DATA_UPSERT,
            req.indicator_code, req.dept_id if req.dept_id is not None else 0,
            req.period_start, req.period_end,
            req.value, req.unit or indicator["unit"], req.source_note, user_id,
        )
    logger.info("质量数据录入: id=%s code=%s value=%s", new_id, req.indicator_code, req.value)
    # 同步刷新物化视图
    try:
        await db.execute(sql.QUALITY_REFRESH_MV_TREND)
    except Exception as e:
        logger.warning("物化视图刷新失败（不影响主流程）: %s", e)
    return {"data_id": new_id, "indicator_code": req.indicator_code}


async def get_trends(req: QualityTrendQuery) -> dict:
    """趋势分析：基于物化视图查询近N个月趋势。"""
    if not req.indicator_code:
        # 无指标过滤时返回空趋势
        return {"indicator_code": None, "indicator_name": "全部指标", "unit": "", "target_value": None, "threshold_low": None, "threshold_high": None, "points": []}
    # 先校验指标存在
    indicator = await db.fetchrow(sql.QUALITY_INDICATOR_META, req.indicator_code)
    if not indicator:
        raise NotFoundError(f"指标 {req.indicator_code} 不存在")

    rows = await db.fetch(
        sql.QUALITY_TREND_MONTHLY,
        req.indicator_code, req.dept_id, _month_cutoff(req.months),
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
    where, args = sql.dept_summary_where(req.indicator_code, req.dept_id)

    rows = await db.fetch(
        sql.dept_summary_sql(where),
        *args,
    )
    items = [
        {
            "indicator_code": r["indicator_code"],
            "indicator_name": r["indicator_name"] or "",
            "category": r["category"] or "",
            "category_name": CATEGORY_MAP.get(r["category"], r["category"] or ""),
            "dept_id": r["dept_id"] or None,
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


def _month_cutoff(months: int) -> date:
    """N个月前的月初日期（替代 PG 的 DATE_TRUNC + INTERVAL）。

    P2-3：改用中国时区（UTC+8）取当前日期，容器 UTC 时北京时间 0-8 点
    不再错切到上一月。
    """
    today = today_cn()
    y, m = today.year, today.month - months
    while m <= 0:
        m += 12
        y -= 1
    return date(y, m, 1)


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
