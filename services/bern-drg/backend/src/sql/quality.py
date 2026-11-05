"""质量分析 SQL 查询（原生参数化）。

自 quality_service.py 收敛而来（原内联 SQL 逐字节保留）；
趋势/科室汇总按前端 QualityTrendResult / QualityDeptSummary 契约出数
（与 quota 服务同源契约，跨域表显式写 `库名`.`表名`）。
"""
from __future__ import annotations

import logging
from typing import Any

from ..database import db as _db
from ..schemas.quality import (
    QualityDataCreate,
    QualityDataQuery,
    QualityDeptSummaryQuery,
    QualityIndicatorQuery,
)

logger = logging.getLogger(__name__)

# 指标类别映射（与 quota 服务 quality_service.CATEGORY_MAP 同源，前端共享契约）
CATEGORY_MAP = {
    "supervision": "督导检查",
    "incident": "不良事件",
    "credential": "资质授权",
    "surgery": "重大手术",
    "consult": "会诊管理",
}

# 趋势指标元信息（指标名/单位/目标值/阈值）
INDICATOR_META_SQL = """
    SELECT indicator_name, unit, target_value, threshold_low, threshold_high
    FROM `quota`.`t_quota_qc_ind`
    WHERE indicator_code = $1 AND is_deleted = 0
    ORDER BY id
    LIMIT 1
"""

# 趋势点：近 N 个月按月聚合（月对齐窗口，DEPT_CLAUSE 由 dept_id 动态追加）
TREND_POINTS_SQL = """
    SELECT DATE_FORMAT(qd.period_start, '%Y-%m') AS month,
           AVG(qd.value) AS avg_value,
           MAX(qd.value) AS max_value,
           MIN(qd.value) AS min_value
    FROM `quota`.`t_quota_qc_data` qd
    JOIN `quota`.`t_quota_qc_ind` qi ON qi.indicator_code = qd.indicator_code AND qi.is_deleted = 0
    WHERE qi.indicator_code = $1
      AND qd.period_start >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL $2 MONTH), '%Y-%m-01')
      AND qd.value IS NOT NULL
      {dept_clause}
    GROUP BY month
    ORDER BY month
"""

# 科室汇总：各科室最近一期指标值（ROW_NUMBER 取最新期，对齐 quota 契约）
DEPT_SUMMARY_SQL = """
    WITH ranked AS (
        SELECT qd.indicator_code, qd.dept_id, qd.period_start, qd.period_end,
               qd.value, qd.unit,
               qi.indicator_name, qi.category, qi.target_value,
               qi.threshold_low, qi.threshold_high,
               d.dept_name,
               ROW_NUMBER() OVER (PARTITION BY qd.indicator_code, qd.dept_id
                                  ORDER BY qd.period_start DESC) AS rn
        FROM `quota`.`t_quota_qc_data` qd
        LEFT JOIN `quota`.`t_quota_qc_ind` qi ON qd.indicator_code = qi.indicator_code AND qi.is_deleted = 0
        LEFT JOIN `public`.`department` d ON qd.dept_id = d.id AND d.is_deleted = 0
        {where}
    )
    SELECT * FROM ranked WHERE rn = 1
    ORDER BY category, indicator_code, (dept_name IS NOT NULL), dept_name
"""


async def list_indicators(req: QualityIndicatorQuery) -> list[dict]:
    """查询质量指标列表。"""
    where = "WHERE is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if req.category:
        where += f" AND category = ${idx}"
        args.append(req.category)
        idx += 1
    if req.is_active is not None:
        where += f" AND is_active = ${idx}"
        args.append(req.is_active)
        idx += 1
    return await _db.fetch(
        f"SELECT id, indicator_code, indicator_name, category, formula, data_source,"
        f" target_value, threshold_low, threshold_high, unit, refresh_cycle,"
        f" is_active FROM `quota`.`t_quota_qc_ind` {where} ORDER BY category, id",
        *args,
    )


async def list_data(req: QualityDataQuery) -> list[dict]:
    """查询质量指标数据明细。"""
    where = "WHERE qd.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if req.indicator_code:
        where += f" AND qd.indicator_code = ${idx}"
        args.append(req.indicator_code)
        idx += 1
    if req.dept_id:
        where += f" AND qd.dept_id = ${idx}"
        args.append(req.dept_id)
        idx += 1
    if req.start_date:
        where += f" AND qd.period_start >= ${idx}"
        args.append(req.start_date)
        idx += 1
    if req.end_date:
        where += f" AND qd.period_end <= ${idx}"
        args.append(req.end_date)
        idx += 1
    return await _db.fetch(
        f"SELECT qd.indicator_code, qd.dept_id, qd.period_start, qd.period_end,"
        f" qd.value, qd.unit, d.dept_name FROM `quota`.`t_quota_qc_data` qd"
        f" LEFT JOIN `public`.`department` d ON qd.dept_id = d.id AND d.is_deleted = 0"
        f" {where} ORDER BY qd.period_start DESC",
        *args,
    )


async def create_data(req: QualityDataCreate, user_id: int | None = None) -> dict | None:
    """质量指标数据录入（幂等 upsert），返回落库行；未查到返回 None。"""
    dept_id = req.dept_id if req.dept_id is not None else 0
    await _db.execute(
        """
        INSERT INTO `quota`.`t_quota_qc_data`
            (indicator_code, dept_id, period_start, period_end, value, unit,
             source_note, created_by)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
        ON DUPLICATE KEY UPDATE
            period_end = VALUES(period_end), value = VALUES(value),
            unit = VALUES(unit), source_note = VALUES(source_note),
            updated_at = NOW(), is_deleted = 0
        """,
        req.indicator_code, dept_id, req.period_start, req.period_end,
        req.value, req.unit, req.source_note, user_id,
    )
    return await _db.fetchrow(
        """
        SELECT id, indicator_code, dept_id, period_start, period_end, value, unit
        FROM `quota`.`t_quota_qc_data`
        WHERE indicator_code = $1 AND dept_id = $2 AND period_start = $3
          AND is_deleted = 0
        """,
        req.indicator_code, dept_id, req.period_start,
    )


async def fetch_indicator_meta(indicator_code: str) -> dict | None:
    """查询单个指标的元信息（名称/单位/目标值/阈值）。"""
    return await _db.fetchrow(INDICATOR_META_SQL, indicator_code)


async def fetch_trend_points(
    indicator_code: str, months: int, dept_id: int | None = None,
) -> list[dict]:
    """按月聚合趋势点（近 N 个月，月对齐窗口；dept_id 提供时过滤科室）。"""
    dept_clause = ""
    args: list[Any] = [indicator_code, months]
    if dept_id:
        dept_clause = "  AND qd.dept_id = $3"
        args.append(dept_id)
    return await _db.fetch(
        TREND_POINTS_SQL.format(dept_clause=dept_clause), *args,
    )


async def fetch_dept_summary(req: QualityDeptSummaryQuery) -> list[dict]:
    """科室质量汇总：各科室（指标）最近一期指标值及阈值元信息。"""
    where = "WHERE qd.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if req.indicator_code:
        where += f" AND qd.indicator_code = ${idx}"
        args.append(req.indicator_code)
        idx += 1
    if req.dept_id:
        where += f" AND qd.dept_id = ${idx}"
        args.append(req.dept_id)
        idx += 1
    return await _db.fetch(
        DEPT_SUMMARY_SQL.format(where=where), *args,
    )


# ============================================================
# 医政过程指标自动取数（数据源归位 administration，2026-11-04）
# 质量看板汇总不再依赖手工填报：7 项指标按科室（dept_id=0 为全院）实时计算，
# 口径与 administration 业务状态机一致；手术安全核查无对应业务数据源，仍保留手工。
# 跨库读契约见 docs/数据库Schema所有权与变更约定.md 3.1。
# ============================================================
AUTO_ADMIN_METRICS_SQL = """
SELECT 'SV_DONE' AS indicator_code, IFNULL(x.dept_id, 0) AS dept_id, d.dept_name, x.value
FROM (
    SELECT s.dept_id, ROUND(SUM(s.result IS NOT NULL) / NULLIF(COUNT(*), 0) * 100, 2) AS value
    FROM `admin`.`t_admin_superv_rec` s
    WHERE s.is_deleted = 0
    GROUP BY s.dept_id WITH ROLLUP
) x LEFT JOIN `public`.`department` d ON d.id = x.dept_id AND d.is_deleted = 0
UNION ALL
SELECT 'SV_FIX', IFNULL(x.dept_id, 0), d.dept_name, x.value
FROM (
    SELECT s.dept_id,
           ROUND(SUM(s.status = 3) / NULLIF(SUM(s.status IN (2, 3)), 0) * 100, 2) AS value
    FROM `admin`.`t_admin_superv_rec` s
    WHERE s.is_deleted = 0
    GROUP BY s.dept_id WITH ROLLUP
) x LEFT JOIN `public`.`department` d ON d.id = x.dept_id AND d.is_deleted = 0
UNION ALL
SELECT 'INC_FIX', IFNULL(x.dept_id, 0), d.dept_name, x.value
FROM (
    SELECT i.dept_id,
           ROUND(SUM(i.status IN (3, 4)) / NULLIF(COUNT(*), 0) * 100, 2) AS value
    FROM `admin`.`t_admin_incident` i
    WHERE i.is_deleted = 0
    GROUP BY i.dept_id WITH ROLLUP
) x LEFT JOIN `public`.`department` d ON d.id = x.dept_id AND d.is_deleted = 0
UNION ALL
SELECT 'CRED_VALID', IFNULL(x.dept_id, 0), d.dept_name, x.value
FROM (
    SELECT p.dept_id,
           ROUND(SUM(c.status = 1 AND (c.expiry_date IS NULL OR c.expiry_date >= CURDATE()))
                 / NULLIF(SUM(c.status IN (1, 2)), 0) * 100, 2) AS value
    FROM `admin`.`t_admin_credential` c
    JOIN `admin`.`t_admin_physician` p ON p.id = c.physician_id AND p.is_deleted = 0
    WHERE c.is_deleted = 0
    GROUP BY p.dept_id WITH ROLLUP
) x LEFT JOIN `public`.`department` d ON d.id = x.dept_id AND d.is_deleted = 0
UNION ALL
SELECT 'CRED_EXP', IFNULL(x.dept_id, 0), d.dept_name, x.value
FROM (
    SELECT p.dept_id, SUM(c.status = 2) AS value
    FROM `admin`.`t_admin_credential` c
    JOIN `admin`.`t_admin_physician` p ON p.id = c.physician_id AND p.is_deleted = 0
    WHERE c.is_deleted = 0
    GROUP BY p.dept_id WITH ROLLUP
) x LEFT JOIN `public`.`department` d ON d.id = x.dept_id AND d.is_deleted = 0
UNION ALL
SELECT 'CONSULT_TIME', IFNULL(x.dept_id, 0), d.dept_name, x.value
FROM (
    SELECT k.apply_dept_id AS dept_id,
           ROUND(SUM(k.status = 3 AND k.consulted_at <= k.required_time)
                 / NULLIF(SUM(k.status = 3), 0) * 100, 2) AS value
    FROM `admin`.`t_admin_consult` k
    WHERE k.is_deleted = 0
    GROUP BY k.apply_dept_id WITH ROLLUP
) x LEFT JOIN `public`.`department` d ON d.id = x.dept_id AND d.is_deleted = 0
UNION ALL
SELECT 'CONSULT_DONE', IFNULL(x.dept_id, 0), d.dept_name, x.value
FROM (
    SELECT k.apply_dept_id AS dept_id,
           ROUND(SUM(k.status = 3) / NULLIF(SUM(k.status <> 4), 0) * 100, 2) AS value
    FROM `admin`.`t_admin_consult` k
    WHERE k.is_deleted = 0
    GROUP BY k.apply_dept_id WITH ROLLUP
) x LEFT JOIN `public`.`department` d ON d.id = x.dept_id AND d.is_deleted = 0
"""


async def fetch_admin_metrics() -> list[dict]:
    """医政过程指标自动取数（按科室 + 全院汇总行）。"""
    return await _db.fetch(AUTO_ADMIN_METRICS_SQL)


async def fetch_units_map() -> dict[str, str]:
    """指标编码 → 单位（展示层补齐自动取数行的单位）。"""
    rows = await _db.fetch(
        "SELECT indicator_code, unit FROM `quota`.`t_quota_qc_ind` WHERE is_deleted = 0"
    )
    return {r["indicator_code"]: (r["unit"] or "") for r in rows}
