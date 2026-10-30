"""质量分析原生 SQL（S7 收敛：自 services/quality_service.py 搬入）。

说明：
- t_quota_qc_ind 无 sort_order 列，按编码稳定排序。
- 趋势基于物化视图 `public`.`mv_quality_trend_monthly`；
  录入后调用存储过程刷新（失败仅告警不影响主流程）。
"""
from __future__ import annotations

from typing import Any, Optional


def indicator_where(
    category: Optional[str],
    is_active: Optional[bool],
) -> tuple[str, list[Any]]:
    """指标列表过滤片段（参数化防注入，编号随实参个数递增）。"""
    where = "WHERE is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if category:
        where += f" AND category = ${idx}"
        args.append(category)
        idx += 1
    if is_active is not None:
        where += f" AND is_active = ${idx}"
        args.append(is_active)
        idx += 1
    return where, args


def indicator_list_sql(where: str) -> str:
    """质量指标列表。"""
    return f"""
        SELECT id, indicator_code, indicator_name, category, formula, data_source,
               target_value, threshold_low, threshold_high, unit, refresh_cycle,
               is_active, created_at, updated_at
        FROM t_quota_qc_ind
        {where}
        -- t_quota_qc_ind 无 sort_order 列，按编码稳定排序
        ORDER BY category, indicator_code, id
        """


def data_where(
    indicator_code: Optional[str],
    dept_id: Optional[int],
    start_date: Any = None,
    end_date: Any = None,
) -> tuple[str, list[Any]]:
    """指标数据过滤片段（编号随实参个数递增）。"""
    where = "WHERE qd.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if indicator_code:
        where += f" AND qd.indicator_code = ${idx}"
        args.append(indicator_code)
        idx += 1
    if dept_id:
        where += f" AND qd.dept_id = ${idx}"
        args.append(dept_id)
        idx += 1
    if start_date:
        where += f" AND qd.period_start >= ${idx}"
        args.append(start_date)
        idx += 1
    if end_date:
        where += f" AND qd.period_end <= ${idx}"
        args.append(end_date)
        idx += 1
    return where, args, idx


def data_list_sql(where: str, idx: int) -> str:
    """指标数据分页列表（P2-7：分页 LIMIT，默认 20 条/页、上限 100）。"""
    return f"""
        SELECT qd.id, qd.indicator_code, qd.dept_id, qd.period_start, qd.period_end,
               qd.value, qd.unit, qd.source_note, qd.created_at,
               qi.indicator_name, qi.category, qi.target_value, qi.threshold_low, qi.threshold_high,
               d.dept_name
        FROM t_quota_qc_data qd
        LEFT JOIN t_quota_qc_ind qi ON qd.indicator_code = qi.indicator_code
        LEFT JOIN `public`.`department` d ON qd.dept_id = d.id
        {where}
        ORDER BY qd.period_start DESC, qd.indicator_code
        LIMIT ${idx} OFFSET ${idx + 1}
        """


# 录入前校验：指标存在（取 unit 兜底）
QUALITY_INDICATOR_CODE_UNIT = (
    "SELECT indicator_code, unit FROM t_quota_qc_ind WHERE indicator_code = $1 AND is_deleted = 0"
)

# 趋势查询前校验：指标存在（取展示元数据）
QUALITY_INDICATOR_META = (
    "SELECT indicator_code, indicator_name, unit, target_value, threshold_low, threshold_high "
    "FROM t_quota_qc_ind WHERE indicator_code = $1 AND is_deleted = 0"
)

# 指标数据 upsert（UNIQUE(indicator_code, dept_id, period_start, period_end)）
QUALITY_DATA_UPSERT = """
            INSERT INTO t_quota_qc_data (indicator_code, dept_id, period_start, period_end, value, unit, source_note, created_by)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            ON DUPLICATE KEY UPDATE value = VALUES(value), unit = VALUES(unit), source_note = VALUES(source_note),
                          updated_at = NOW(), id = LAST_INSERT_ID(id)
            """

# 录入后同步刷新物化视图
QUALITY_REFRESH_MV_TREND = "CALL public.sp_refresh_mv_quality_trend_monthly()"

# 趋势：物化视图近 N 个月（month 截止值由 service 按中国时区计算）
QUALITY_TREND_MONTHLY = """
        SELECT indicator_code, dept_id, month, avg_value, max_value, min_value
        FROM `public`.`mv_quality_trend_monthly`
        WHERE indicator_code = $1
            AND dept_id = COALESCE($2, 0)
            AND month >= $3
        ORDER BY month ASC
        """


def dept_summary_where(
    indicator_code: Optional[str],
    dept_id: Optional[int],
) -> tuple[str, list[Any]]:
    """科室汇总过滤片段（编号随实参个数递增）。"""
    where = "WHERE qd.is_deleted = 0"
    args: list[Any] = []
    idx = 1
    if indicator_code:
        where += f" AND qd.indicator_code = ${idx}"
        args.append(indicator_code)
        idx += 1
    if dept_id:
        where += f" AND qd.dept_id = ${idx}"
        args.append(dept_id)
        idx += 1
    return where, args


def dept_summary_sql(where: str) -> str:
    """科室质量汇总：各科室最近一期指标值（ROW_NUMBER 取最新期）。"""
    return f"""
        WITH ranked AS (
            SELECT qd.indicator_code, qd.dept_id, qd.period_start, qd.period_end,
                   qd.value, qd.unit,
                   qi.indicator_name, qi.category, qi.target_value,
                   qi.threshold_low, qi.threshold_high,
                   d.dept_name,
                   ROW_NUMBER() OVER (PARTITION BY qd.indicator_code, qd.dept_id ORDER BY qd.period_start DESC) rn
            FROM t_quota_qc_data qd
            LEFT JOIN t_quota_qc_ind qi ON qd.indicator_code = qi.indicator_code
            LEFT JOIN `public`.`department` d ON qd.dept_id = d.id
            {where}
        )
        SELECT * FROM ranked WHERE rn = 1
        ORDER BY category, indicator_code, (dept_name IS NOT NULL), dept_name
        """
