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
FROM t_quota_metric
WHERE is_deleted = 0
  AND ($1 IS NULL OR metric_group = $1)
ORDER BY sort_order, id
"""

METRICS_COUNT = """
SELECT COUNT(*) AS total FROM t_quota_metric WHERE is_deleted = 0
"""

METRICS_COUNT_BY_GROUP = """
SELECT metric_group AS category, COUNT(*) AS total
FROM t_quota_metric WHERE is_deleted = 0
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
FROM t_quota_metric
WHERE metric_code = $1 AND is_deleted = 0
"""

METRIC_INSERT = """
INSERT INTO t_quota_metric
  (metric_code, metric_name, metric_group, unit, target_value,
   warning_low, warning_high, weight, refresh_cycle, created_by)
VALUES ($1, $2, $3, $4, $5, $6, $7, 1.00, 'monthly', $8)
"""

METRIC_UPDATE = """
UPDATE t_quota_metric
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
FROM t_quota_metric_data qmd
JOIN t_quota_metric qmc ON qmd.metric_id = qmc.id AND qmc.is_deleted = 0
LEFT JOIN `public`.`department` d ON qmd.report_dept_id = d.id AND d.is_deleted = 0
WHERE qmd.is_deleted = 0
  AND ($1 IS NULL OR qmc.metric_code = $1)
  AND ($2 IS NULL OR qmd.report_dept_id = $2)
  AND ($3 IS NULL OR qmc.metric_group = $3)
ORDER BY qmd.report_period DESC, qmc.metric_code
LIMIT $5 OFFSET $4
"""

METRICS_DATA_COUNT = """
SELECT COUNT(*) AS total FROM t_quota_metric_data qmd
JOIN t_quota_metric qmc ON qmd.metric_id = qmc.id AND qmc.is_deleted = 0
WHERE qmd.is_deleted = 0
  AND ($1 IS NULL OR qmc.metric_code = $1)
  AND ($2 IS NULL OR qmd.report_dept_id = $2)
  AND ($3 IS NULL OR qmc.metric_group = $3)
"""

METRICS_DATA_INSERT = """
INSERT INTO t_quota_metric_data
  (metric_id, report_dept_id, report_period, actual_value, baseline_value,
   compare_result, data_source, remark, created_by)
VALUES ($1, $2, $3, $4, $5, 0, $6, $7, $8)
"""

METRICS_DATA_DELETE = """
UPDATE t_quota_metric_data SET is_deleted = 1, updated_at = NOW()
WHERE id = $1 AND is_deleted = 0
"""

# 获取指标最新数据（用于看板）
METRICS_LATEST_DATA = """
WITH latest_data AS (
    SELECT metric_id, actual_value, report_period,
           ROW_NUMBER() OVER (PARTITION BY metric_id ORDER BY report_period DESC) rn
    FROM t_quota_metric_data
    WHERE is_deleted = 0 AND ($1 IS NULL OR report_dept_id = $1)
),
latest_tgt AS (
    SELECT metric_id, target_value AS target_year_value, passing_threshold, excellent_threshold, target_year,
           ROW_NUMBER() OVER (PARTITION BY metric_id ORDER BY target_year DESC) rn
    FROM t_quota_metric_tgt
    WHERE is_deleted = 0 AND ($1 IS NULL OR report_dept_id = $1)
      AND target_year = YEAR(CURDATE())
)
SELECT qmc.id AS metric_id, qmc.metric_code, qmc.metric_name,
       qmc.metric_group AS category, qmc.unit, qmc.target_value,
       qmc.warning_low, qmc.warning_high,
       qmd.actual_value, qmd.report_period,
       qmt.target_year_value,
       qmt.passing_threshold, qmt.excellent_threshold,
       qmt.target_year
FROM t_quota_metric qmc
LEFT JOIN latest_data qmd ON qmd.metric_id = qmc.id AND qmd.rn = 1
LEFT JOIN latest_tgt qmt ON qmt.metric_id = qmc.id AND qmt.rn = 1
WHERE qmc.is_deleted = 0
  AND qmc.is_active = 1
ORDER BY qmc.sort_order, qmc.metric_code
"""

# 趋势数据
METRICS_TREND = """
SELECT qmc.metric_code, qmc.metric_name,
       qmd.report_period, qmd.actual_value, qmd.baseline_value,
       qmt.target_value AS target_year_value
FROM t_quota_metric qmc
JOIN t_quota_metric_data qmd ON qmd.metric_id = qmc.id AND qmd.is_deleted = 0
LEFT JOIN t_quota_metric_tgt qmt ON qmt.metric_id = qmc.id
    AND qmt.target_year = YEAR(qmd.report_period)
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
FROM t_quota_metric qmc
JOIN t_quota_metric_data qmd ON qmd.metric_id = qmc.id AND qmd.is_deleted = 0
WHERE JSON_CONTAINS($1, JSON_QUOTE(qmc.metric_code))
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
FROM t_quota_metric_tgt qmt
JOIN t_quota_metric qmc ON qmt.metric_id = qmc.id AND qmc.is_deleted = 0
LEFT JOIN `public`.`department` d ON qmt.report_dept_id = d.id AND d.is_deleted = 0
WHERE qmt.is_deleted = 0
  AND ($1 IS NULL OR qmc.metric_code = $1)
  AND ($2 IS NULL OR qmt.report_dept_id = $2)
ORDER BY qmc.metric_code, qmt.target_year DESC
"""

METRICS_TARGET_INSERT = """
INSERT INTO t_quota_metric_tgt
  (metric_id, report_dept_id, target_year, target_value,
   passing_threshold, excellent_threshold, created_by)
VALUES ($1, $2, $3, $4, $5, $6, $7)
"""

METRICS_TARGET_UPDATE = """
UPDATE t_quota_metric_tgt
SET target_value = COALESCE($2, target_value),
    passing_threshold = COALESCE($3, passing_threshold),
    excellent_threshold = COALESCE($4, excellent_threshold),
    updated_by = $5,
    updated_at = NOW()
WHERE id = $1 AND is_deleted = 0
"""

METRICS_TARGET_DELETE = """
UPDATE t_quota_metric_tgt SET is_deleted = 1, updated_at = NOW()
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
        WHEN qmt.target_value IS NOT NULL THEN 1
        ELSE 0
    END) AS metrics_with_target
FROM t_quota_metric qmc
LEFT JOIN t_quota_metric_data qmd ON qmd.metric_id = qmc.id AND qmd.is_deleted = 0
    AND qmd.report_period = (
        SELECT MAX(qd2.report_period) FROM t_quota_metric_data qd2
        WHERE qd2.metric_id = qmc.id AND qd2.is_deleted = 0
    )
-- $1 为目标年度，不传则取当年（t_quota_metric_tgt 只有 target_value，没有 target_year_value）
LEFT JOIN t_quota_metric_tgt qmt ON qmt.metric_id = qmc.id
    AND qmt.target_year = COALESCE($1, YEAR(CURDATE()))
    AND qmt.is_deleted = 0
"""
