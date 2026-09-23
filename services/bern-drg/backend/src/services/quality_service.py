"""bern-drg 质量分析服务。"""
from __future__ import annotations
import logging
from typing import Any
from ..database import db
from ..schemas.quality import (
    QualityIndicatorQuery,
    QualityDataQuery,
    QualityTrendQuery,
    QualityDeptSummaryQuery,
)

logger = logging.getLogger(__name__)


async def list_indicators(req: QualityIndicatorQuery) -> list[dict]:
    where = "WHERE is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if req.category:
        where += f" AND category = ${idx}"; args.append(req.category); idx += 1
    if req.is_active is not None:
        where += f" AND is_active = ${idx}"; args.append(req.is_active); idx += 1
    return await db.fetch(
        f"SELECT id, indicator_code, indicator_name, category, formula, data_source,"
        f" target_value, threshold_low, threshold_high, unit, refresh_cycle,"
        f" is_active FROM `quota`.`t_quota_qc_ind` {where} ORDER BY category, id",
        *args,
    )


async def list_data(req: QualityDataQuery) -> list[dict]:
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
    return await db.fetch(
        f"SELECT qd.indicator_code, qd.dept_id, qd.period_start, qd.period_end,"
        f" qd.value, qd.unit, d.dept_name FROM `quota`.`t_quota_qc_data` qd"
        f" LEFT JOIN `public`.`department` d ON qd.dept_id = d.id AND d.is_deleted = 0"
        f" {where} ORDER BY qd.period_start DESC",
        *args,
    )


async def get_trends(req: QualityTrendQuery) -> list[dict]:
    months = req.months
    rows = await db.fetch(
        """SELECT qi.indicator_code, qi.indicator_name, qi.category,
                  qd.period_start, qd.value, d.dept_name
           FROM `quota`.`t_quota_qc_data` qd
           JOIN `quota`.`t_quota_qc_ind` qi ON qi.indicator_code = qd.indicator_code AND qi.is_deleted = 0
           LEFT JOIN `public`.`department` d ON qd.dept_id = d.id AND d.is_deleted = 0
           WHERE qi.indicator_code = $1
             AND qd.period_start >= DATE_SUB(CURDATE(), INTERVAL %s MONTH)
           ORDER BY qd.period_start DESC""" % months,
        req.indicator_code,
    )
    return rows


async def get_dept_summary(req: QualityDeptSummaryQuery) -> list[dict]:
    where = "WHERE qd.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if req.indicator_code:
        where += f" AND qd.indicator_code = ${idx}"; args.append(req.indicator_code); idx += 1
    if req.dept_id:
        where += f" AND qd.dept_id = ${idx}"; args.append(req.dept_id); idx += 1
    return await db.fetch(
        f"SELECT qd.indicator_code, qd.dept_id, d.dept_name, AVG(qd.value) AS avg_value,"
        f" MAX(qd.period_start) AS latest_period FROM `quota`.`t_quota_qc_data` qd"
        f" LEFT JOIN `public`.`department` d ON qd.dept_id = d.id AND d.is_deleted = 0"
        f" {where} GROUP BY qd.indicator_code, qd.dept_id, d.dept_name ORDER BY qd.indicator_code",
        *args,
    )
