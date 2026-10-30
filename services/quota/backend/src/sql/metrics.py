"""指标监控中心原生 SQL（P2-1④：service 内联 SQL 收敛至此，消除双份死代码）。

口径说明：
- t_quota_metric 无 direction/description 独立列：create/update 的 description
  落 definition 列；direction 由看板按编码推断（见 metrics_service._get_direction）。
- t_quota_metric_tgt 无 is_national 列：目标创建的 is_national 标记暂不落库。
"""
from __future__ import annotations

# =====================================================
# 指标配置 CRUD
# =====================================================
METRICS_LIST = """
SELECT id, metric_code, metric_name, metric_group, unit, target_value,
       warning_low, warning_high, weight, refresh_cycle, is_active, sort_order
FROM t_quota_metric
WHERE is_deleted = 0
  AND ($1 IS NULL OR metric_group = $1)
ORDER BY sort_order, id
"""

METRIC_BY_CODE = """
SELECT id, metric_code, metric_name, metric_group, unit, target_value,
       warning_low, warning_high, weight, refresh_cycle, is_active, sort_order,
       definition, calculation_formula, data_source, created_at, updated_at
FROM t_quota_metric
WHERE metric_code = $1 AND is_deleted = 0
"""

METRIC_EXISTS_BY_CODE = """
SELECT id FROM t_quota_metric WHERE metric_code = $1 AND is_deleted = 0
"""

METRIC_INSERT = """
INSERT INTO t_quota_metric
  (metric_code, metric_name, metric_group, unit, definition, data_source,
   target_value, warning_low, warning_high, refresh_cycle, created_by)
VALUES ($1, $2, $3, $4, $5, $6, NULL, NULL, NULL, 'monthly', $7)
"""

METRICS_DATA_LIST = """
SELECT qmd.id, qmc.metric_code, qmc.metric_name, qmc.metric_group AS category,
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
  (metric_id, report_dept_id, report_period, actual_value,
   data_source, remark, created_by)
VALUES ($1, $2, $3, $4, $5, $6, $7)
"""

METRICS_DATA_EXISTS = """
SELECT id, metric_id FROM t_quota_metric_data WHERE id = $1 AND is_deleted = 0
"""

METRICS_DATA_DELETE = """
UPDATE t_quota_metric_data SET is_deleted = 1, updated_by = $2, updated_at = NOW() WHERE id = $1
"""

# 看板：指标最新数据 + 年度目标
METRICS_DASHBOARD = """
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
       qmc.metric_group AS category, qmc.unit,
       qmc.target_value, qmc.warning_low, qmc.warning_high,
       qmd.actual_value, qmd.report_period,
       qmt.target_year_value,
       qmt.passing_threshold, qmt.excellent_threshold,
       qmt.target_year
FROM t_quota_metric qmc
LEFT JOIN latest_data qmd ON qmd.metric_id = qmc.id AND qmd.rn = 1
LEFT JOIN latest_tgt qmt ON qmt.metric_id = qmc.id AND qmt.rn = 1
WHERE qmc.is_deleted = 0 AND qmc.is_active = 1
ORDER BY qmc.sort_order, qmc.metric_code
"""

# =====================================================
# 指标目标 CRUD
# =====================================================
METRICS_TARGETS_LIST = """
SELECT qmt.id, qmc.metric_code, qmc.metric_name,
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

METRIC_EXISTS_FOR_TARGET = """
SELECT id FROM t_quota_metric WHERE metric_code = $1 AND is_deleted = 0
"""

METRICS_TARGET_INSERT = """
INSERT INTO t_quota_metric_tgt
  (metric_id, report_dept_id, target_year, target_value,
   passing_threshold, excellent_threshold, created_by)
VALUES ($1, $2, $3, $4, $5, $6, $7)
ON DUPLICATE KEY UPDATE target_value = VALUES(target_value),
                      passing_threshold = VALUES(passing_threshold),
                      excellent_threshold = VALUES(excellent_threshold),
                      updated_by = VALUES(created_by),
                      updated_at = NOW(), id = LAST_INSERT_ID(id)
"""

METRICS_TARGET_EXISTS = """
SELECT id FROM t_quota_metric_tgt WHERE id = $1 AND is_deleted = 0
"""

METRICS_TARGET_DELETE = """
UPDATE t_quota_metric_tgt SET is_deleted = 1, updated_by = $2, updated_at = NOW() WHERE id = $1
"""

DEPT_NAME_BY_ID = """
SELECT dept_name FROM `public`.`department` WHERE id = $1 AND is_deleted = 0
"""


# =====================================================
# 动态更新（S7 补齐收敛：原 service 内联残段）
# =====================================================


def metric_update_sql(set_clauses: list[str], n_args: int) -> str:
    """按传入字段动态更新指标配置（P2-2：按 model_fields_set 精确更新，
    未传字段不进 SET；显式提交 null 的可空数值字段置 NULL）。

    n_args 为含 updated_by/metric_code 在内的参数总数：
    updated_by 占位符为 n_args-1，metric_code 占位符为 n_args。
    """
    return f"""
            UPDATE t_quota_metric
            SET {', '.join(set_clauses)},
                updated_by = ${n_args - 1},
                updated_at = NOW()
            WHERE metric_code = ${n_args} AND is_deleted = 0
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
