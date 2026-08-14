"""指标监控中心原生 SQL。"""
from __future__ import annotations

# =====================================================
# 指标配置 CRUD
# =====================================================
METRICS_LIST = """
SELECT id, metric_code, metric_name, metric_group,
       CASE metric_group
           WHEN '效率' THEN '效率'
           WHEN '质量' THEN '质量'
           WHEN '安全' THEN '安全'
           WHEN '药事' THEN '药事'
           WHEN '护理' THEN '护理'
           WHEN '服务' THEN '服务'
           ELSE metric_group
       END AS category,
       unit, target_value, warning_low, warning_high,
       weight, refresh_cycle, is_active, sort_order
FROM quality_metric_config
WHERE is_deleted = 0
  AND ($1 IS NULL OR metric_group = $1)
ORDER BY sort_order, id
"""

METRICS_COUNT = """
SELECT COUNT(*) AS total FROM quality_metric_config WHERE is_deleted = 0
"""

METRICS_COUNT_BY_GROUP = """
SELECT metric_group AS category, COUNT(*) AS total
FROM quality_metric_config WHERE is_deleted = 0
GROUP BY metric_group
"""

METRIC_BY_CODE = """
SELECT id, metric_code, metric_name, metric_group,
       CASE metric_group
           WHEN '效率' THEN '效率'
           WHEN '质量' THEN '质量'
           WHEN '安全' THEN '安全'
           WHEN '药事' THEN '药事'
           WHEN '护理' THEN '护理'
           WHEN '服务' THEN '服务'
           ELSE metric_group
       END AS category,
       unit, target_value, warning_low, warning_high,
       weight, refresh_cycle, is_active, sort_order,
       definition, calculation_formula, data_source,
       created_at, updated_at
FROM quality_metric_config
WHERE metric_code = $1 AND is_deleted = 0
"""

METRIC_INSERT = """
INSERT INTO quality_metric_config
  (metric_code, metric_name, metric_group, unit, target_value,
   warning_low, warning_high, weight, refresh_cycle, created_by)
VALUES ($1, $2, $3, $4, $5, $6, $7, 1.00, 'monthly', $8)
RETURNING id
"""

METRIC_UPDATE = """
UPDATE quality_metric_config
SET metric_name = COALESCE($2, metric_name),
    metric_group = COALESCE($3, metric_group),
    unit = COALESCE($4, unit),
    target_value = COALESCE($5, target_value),
    warning_low = COALESCE($6, warning_low),
    warning_high = COALESCE($7, warning_high),
    is_active = COALESCE($8, is_active),
    updated_by = $9,
    updated_at = NOW()
WHERE metric_code = $1 AND is_deleted = 0
RETURNING id
"""

# =====================================================
# 指标数据 CRUD
# =====================================================
METRICS_DATA_LIST = """
SELECT qmd.id, qmd.metric_id, qmc.metric_code, qmc.metric_name, qmc.metric_group AS category,
       qmd.report_dept_id, d.dept_name,
       qmd.report_period, qmd.actual_value, qmd.baseline_value,
       qmd.compare_result, qmd.data_source, qmd.remark,
       qmd.created_at
FROM quality_metric_data qmd
JOIN quality_metric_config qmc ON qmd.metric_id = qmc.id AND qmc.is_deleted = 0
LEFT JOIN department d ON qmd.report_dept_id = d.id AND d.is_deleted = 0
WHERE qmd.is_deleted = 0
  AND ($1 IS NULL OR qmc.metric_code = $1)
  AND ($2 IS NULL OR qmd.report_dept_id = $2)
  AND ($3 IS NULL OR qmc.metric_group = $3)
ORDER BY qmd.report_period DESC, qmc.metric_code
OFFSET $4 LIMIT $5
"""

METRICS_DATA_COUNT = """
SELECT COUNT(*) AS total FROM quality_metric_data qmd
JOIN quality_metric_config qmc ON qmd.metric_id = qmc.id AND qmc.is_deleted = 0
WHERE qmd.is_deleted = 0
  AND ($1 IS NULL OR qmc.metric_code = $1)
  AND ($2 IS NULL OR qmd.report_dept_id = $2)
  AND ($3 IS NULL OR qmc.metric_group = $3)
"""

METRICS_DATA_INSERT = """
INSERT INTO quality_metric_data
  (metric_id, report_dept_id, report_period, actual_value, baseline_value,
   compare_result, data_source, remark, created_by)
VALUES ($1, $2, $3, $4, $5, 0, $6, $7, $8)
RETURNING id
"""

METRICS_DATA_DELETE = """
UPDATE quality_metric_data SET is_deleted = 1, updated_at = NOW()
WHERE id = $1 AND is_deleted = 0
"""

# 获取指标最新数据（用于看板）
METRICS_LATEST_DATA = """
SELECT qmc.id AS metric_id, qmc.metric_code, qmc.metric_name,
       qmc.metric_group AS category, qmc.unit, qmc.target_value,
       qmc.warning_low, qmc.warning_high,
       qmd.actual_value, qmd.report_period,
       qmt.target_value AS target_year_value,
       qmt.passing_threshold, qmt.excellent_threshold,
       qmt.target_year
FROM quality_metric_config qmc
LEFT JOIN LATERAL (
    SELECT actual_value, report_period
    FROM quality_metric_data
    WHERE metric_id = qmc.id
      AND ($1 IS NULL OR report_dept_id = $1)
      AND is_deleted = 0
    ORDER BY report_period DESC
    LIMIT 1
) qmd ON true
LEFT JOIN LATERAL (
    SELECT target_value AS target_year_value, passing_threshold, excellent_threshold, target_year
    FROM quality_metric_target
    WHERE metric_id = qmc.id
      AND ($1 IS NULL OR report_dept_id = $1)
      AND target_year = EXTRACT(YEAR FROM CURRENT_DATE)::int
      AND is_deleted = 0
    ORDER BY target_year DESC
    LIMIT 1
) qmt ON true
WHERE qmc.is_deleted = 0
  AND qmc.is_active = 1
ORDER BY qmc.sort_order, qmc.metric_code
"""

# 趋势数据
METRICS_TREND = """
SELECT qmc.metric_code, qmc.metric_name,
       qmd.report_period, qmd.actual_value, qmd.baseline_value,
       qmt.target_value AS target_year_value
FROM quality_metric_config qmc
JOIN quality_metric_data qmd ON qmd.metric_id = qmc.id AND qmd.is_deleted = 0
LEFT JOIN quality_metric_target qmt ON qmt.metric_id = qmc.id
    AND qmt.target_year = EXTRACT(YEAR FROM qmd.report_period::date)::int
    AND qmt.is_deleted = 0
WHERE qmc.metric_code = $1
  AND ($2 IS NULL OR qmd.report_dept_id = $2)
  AND qmd.report_period >= $3
  AND qmd.report_period <= $4
ORDER BY qmd.report_period ASC
"""

METRICS_TRENDS_MULTI = """
SELECT qmc.metric_code, qmc.metric_name,
       qmd.report_period, qmd.actual_value, qmd.baseline_value
FROM quality_metric_config qmc
JOIN quality_metric_data qmd ON qmd.metric_id = qmc.id AND qmd.is_deleted = 0
WHERE qmc.metric_code = ANY($1)
  AND ($2 IS NULL OR qmd.report_dept_id = $2)
  AND qmd.report_period >= $3
  AND qmd.report_period <= $4
ORDER BY qmc.metric_code, qmd.report_period ASC
"""

# =====================================================
# 指标目标 CRUD
# =====================================================
METRICS_TARGETS_LIST = """
SELECT qmt.id, qmt.metric_id, qmc.metric_code, qmc.metric_name,
       qmt.report_dept_id, d.dept_name,
       qmt.target_year, qmt.target_value,
       qmt.passing_threshold, qmt.excellent_threshold,
       qmt.created_at
FROM quality_metric_target qmt
JOIN quality_metric_config qmc ON qmt.metric_id = qmc.id AND qmc.is_deleted = 0
LEFT JOIN department d ON qmt.report_dept_id = d.id AND d.is_deleted = 0
WHERE qmt.is_deleted = 0
  AND ($1 IS NULL OR qmc.metric_code = $1)
  AND ($2 IS NULL OR qmt.report_dept_id = $2)
ORDER BY qmc.metric_code, qmt.target_year DESC
"""

METRICS_TARGET_INSERT = """
INSERT INTO quality_metric_target
  (metric_id, report_dept_id, target_year, target_value,
   passing_threshold, excellent_threshold, created_by)
VALUES ($1, $2, $3, $4, $5, $6, $7)
RETURNING id
"""

METRICS_TARGET_UPDATE = """
UPDATE quality_metric_target
SET target_value = COALESCE($2, target_value),
    passing_threshold = COALESCE($3, passing_threshold),
    excellent_threshold = COALESCE($4, excellent_threshold),
    updated_by = $5,
    updated_at = NOW()
WHERE id = $1 AND is_deleted = 0
RETURNING id
"""

METRICS_TARGET_DELETE = """
UPDATE quality_metric_target SET is_deleted = 1, updated_at = NOW()
WHERE id = $1 AND is_deleted = 0
"""

# =====================================================
# 汇总统计
# =====================================================
METRICS_SUMMARY = """
SELECT
    COUNT(DISTINCT qmc.id) AS total_metrics,
    SUM(CASE WHEN qmd.actual_value IS NOT NULL THEN 1 ELSE 0 END) AS metrics_with_data,
    SUM(CASE
        WHEN qmd.actual_value IS NULL THEN 0
        WHEN ($1 IS NOT NULL AND qmt.target_year_value IS NOT NULL) THEN 1
        WHEN ($1 IS NULL AND qmt.target_year_value IS NOT NULL) THEN 1
        ELSE 0
    END) AS metrics_with_target
FROM quality_metric_config qmc
LEFT JOIN quality_metric_data qmd ON qmd.metric_id = qmc.id AND qmd.is_deleted = 0
    AND qmd.report_period = (
        SELECT MAX(qd2.report_period) FROM quality_metric_data qd2
        WHERE qd2.metric_id = qmc.id AND qd2.is_deleted = 0
    )
LEFT JOIN quality_metric_target qmt ON qmt.metric_id = qmc.id
    AND qmt.target_year = EXTRACT(YEAR FROM CURRENT_DATE)::int
    AND qmt.is_deleted = 0
"""
