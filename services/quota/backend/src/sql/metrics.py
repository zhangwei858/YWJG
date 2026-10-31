"""指标监控中心原生 SQL（S7 重收敛：自 services/metrics_service.py 搬入）。

- 跨域表在 SQL 中显式写 `` `库名`.`表名` ``（MySQL 无 search_path）。
- 参数一律 $n 编号占位符（由 ywjg_common.sqlbind 渲染为 MySQL 字面量）；
  动态 UPDATE 经 build_metric_update 按显式提交字段拼接（参数化），禁止字符串拼接用户输入。
"""
from __future__ import annotations

from typing import Any

# MetricUpdate 字段名 -> t_quota_metric 列名（description 落 definition 列）。
# 服务层保留"未提供任何字段"的校验（异常归服务层），列映射的唯一来源在本模块。
METRIC_UPDATE_COLUMNS = {
    "metric_name": "metric_name",
    "category": "metric_group",
    "unit": "unit",
    "direction": "direction",
    "description": "definition",
    "calculation_formula": "calculation_formula",
    "data_source": "data_source",
    "target_value": "target_value",
    "warning_low": "warning_low",
    "warning_high": "warning_high",
    "is_active": "is_active",
}

# 配置列表与详情共用同一份列，避免"列表缺字段、编辑弹窗回填成空"（QUOTA-021）
_METRIC_SELECT_COLUMNS = """
        id, metric_code, metric_name, metric_group, unit, direction,
        definition, calculation_formula, data_source, target_value,
        warning_low, warning_high, weight, refresh_cycle, is_active, sort_order,
        created_at, updated_at
"""


def metrics_list_sql() -> str:
    """指标配置列表。"""
    return f"""
        SELECT {_METRIC_SELECT_COLUMNS}
        FROM t_quota_metric
        WHERE is_deleted = 0
          AND ($1 IS NULL OR metric_group = $1)
        ORDER BY sort_order, id
        """


def metric_id_by_code_sql() -> str:
    """按编码取指标 id（唯一性校验 / 存在性校验共用）。"""
    return "SELECT id FROM t_quota_metric WHERE metric_code = $1 AND is_deleted = 0"


def metric_full_by_code_sql() -> str:
    """按编码取指标 id/编码/单位（数据录入前置校验）。"""
    return "SELECT id, metric_code, unit FROM t_quota_metric WHERE metric_code = $1 AND is_deleted = 0"


def metric_insert_sql() -> str:
    """创建指标配置。

    weight / refresh_cycle / target_value / warning_* 不列出：走 DDL 默认值
    （weight=1.00、refresh_cycle='monthly'、目标与预警带为 NULL，由 PUT 或 targets 维护）。
    """
    return """
        INSERT INTO t_quota_metric
          (metric_code, metric_name, metric_group, unit, direction,
           definition, calculation_formula, data_source, created_by)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
        """


def metric_update_sql(
    metric_code: str, cols: list[tuple[str, Any]], operator_id: int
) -> tuple[str, list[Any]]:
    """按显式提交的字段拼 UPDATE（$1=编码，$2..$n=SET 值，末位=updated_by）。

    cols 为 (列名, 值) 有序对，由服务层按 METRIC_UPDATE_COLUMNS 映射并完成
    "未提供任何字段"校验后传入。不用 COALESCE 固定全列：那样既无法把字段改回
    NULL，也会让未提交的列被 NULL 覆盖（QUOTA-004 同型缺陷）。
    """
    set_clause = ", ".join(f"{col} = ${i + 2}" for i, (col, _) in enumerate(cols))
    last = len(cols) + 2
    sql = (
        f"UPDATE t_quota_metric SET {set_clause}, updated_by = ${last}, updated_at = NOW() "
        "WHERE metric_code = $1 AND is_deleted = 0"
    )
    return sql, [metric_code] + [value for _, value in cols] + [operator_id]


def metric_data_list_sql() -> str:
    """指标数据列表（分页；$4=OFFSET $5=LIMIT，与实参顺序对应）。"""
    return """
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


def metric_data_count_sql() -> str:
    """指标数据总数（与列表同条件）。"""
    return """
        SELECT COUNT(*) AS total FROM t_quota_metric_data qmd
        JOIN t_quota_metric qmc ON qmd.metric_id = qmc.id AND qmc.is_deleted = 0
        WHERE qmd.is_deleted = 0
          AND ($1 IS NULL OR qmc.metric_code = $1)
          AND ($2 IS NULL OR qmd.report_dept_id = $2)
          AND ($3 IS NULL OR qmc.metric_group = $3)
        """


def metric_data_upsert_sql() -> str:
    """录入指标数据：同 (指标, 科室, 自然月) 重复录入按覆盖处理，不再插第二条。

    幂等靠 V5 唯一键 uk_metric_data_metric_dept_period + ON DUPLICATE KEY UPDATE
    （与 quality_service.create_quality_data 同法）。软删行仍占键位，重新录入即复活。
    """
    return """
        INSERT INTO t_quota_metric_data
          (metric_id, report_dept_id, report_period, actual_value,
           data_source, remark, created_by)
        VALUES ($1, $2, $3, $4, $5, $6, $7)
        ON DUPLICATE KEY UPDATE actual_value = VALUES(actual_value),
                      data_source = VALUES(data_source),
                      remark = VALUES(remark),
                      updated_by = VALUES(created_by),
                      updated_at = NOW(),
                      is_deleted = 0, id = LAST_INSERT_ID(id)
        """


def metric_data_by_id_sql() -> str:
    """按 id 取指标数据（删除前置校验）。"""
    return "SELECT id, metric_id FROM t_quota_metric_data WHERE id = $1 AND is_deleted = 0"


def metric_data_soft_delete_sql() -> str:
    """指标数据软删。"""
    return "UPDATE t_quota_metric_data SET is_deleted = 1, updated_by = $2, updated_at = NOW() WHERE id = $1"


def targets_list_sql() -> str:
    """指标目标列表。"""
    return """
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


def target_upsert_sql() -> str:
    """创建/覆盖指标目标：同 (指标, 科室, 年份) 走唯一键覆盖。"""
    return """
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


def target_by_id_sql() -> str:
    """按 id 取指标目标（更新/删除前置校验共用）。"""
    return "SELECT id FROM t_quota_metric_tgt WHERE id = $1 AND is_deleted = 0"


def target_update_sql() -> str:
    """更新指标目标（入参 warning_low/high 落 passing_threshold/excellent_threshold 列）。"""
    return """
        UPDATE t_quota_metric_tgt
        SET target_value = COALESCE($2, target_value),
            passing_threshold = COALESCE($3, passing_threshold),
            excellent_threshold = COALESCE($4, excellent_threshold),
            updated_by = $5,
            updated_at = NOW()
        WHERE id = $1 AND is_deleted = 0
        """


def target_soft_delete_sql() -> str:
    """指标目标软删。"""
    return "UPDATE t_quota_metric_tgt SET is_deleted = 1, updated_by = $2, updated_at = NOW() WHERE id = $1"


def dashboard_sql() -> str:
    """指标看板：聚合所有指标的当前值+达标判定。

    口径：
    - 未传 dept_id 看"全院"= 只看 report_dept_id=0 的数据/目标，不把各科室的值混进来；
    - 同键并列（同月多条、同年多条目标）按 id 倒序取最新一条，避免 ROW_NUMBER 无
      tie-break 时同一份数据两次打开看板显示不同值；
    - 目标优先取当年年度目标（t_quota_metric_tgt），缺省回落到指标配置里的
      target_value/warning_low/warning_high（此前配置级目标查出来却从不参与判定）。
    """
    return """
        WITH latest_data AS (
            SELECT metric_id, actual_value, report_period,
                   ROW_NUMBER() OVER (
                       PARTITION BY metric_id
                       ORDER BY report_period DESC, id DESC
                   ) rn
            FROM t_quota_metric_data
            WHERE is_deleted = 0 AND report_dept_id = COALESCE($1, 0)
        ),
        latest_tgt AS (
            SELECT metric_id, target_value AS target_year_value, passing_threshold, excellent_threshold, target_year,
                   ROW_NUMBER() OVER (
                       PARTITION BY metric_id
                       ORDER BY target_year DESC, id DESC
                   ) rn
            FROM t_quota_metric_tgt
            WHERE is_deleted = 0 AND report_dept_id = COALESCE($1, 0)
              AND target_year = YEAR(CURDATE())
        )
        SELECT qmc.id AS metric_id, qmc.metric_code, qmc.metric_name,
               qmc.metric_group AS category, qmc.unit, qmc.direction,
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


def dept_name_sql() -> str:
    """科室名（未指定科室时服务层回"全院"）。"""
    return "SELECT dept_name FROM `public`.`department` WHERE id = $1 AND is_deleted = 0"
