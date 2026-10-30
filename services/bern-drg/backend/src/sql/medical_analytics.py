"""运营决策中心 SQL（medical_analytics_service 专用）：大写常量存静态 SQL，builder 拼装动态片段。

S7 收敛：原 service 内联 SQL 逐字节平移至此（$n 编号占位符、跨库全限定写法、
REGEXP 花括号与反斜杠转义原样保留），service 层只做编排（调 builder、传参、处理结果）。
模板填充用 _render 记号替换（SQL 含 REGEXP `{4}` 等字面花括号，不能走 str.format）。

P1-2 读路径切换：medical_record_fact / v_drg_mr_wide 的报表读路径改为物化平表
t_drg_mr_flat（V8 迁移物化，drg_case_batch 跑批末尾 sp_refresh_mr_flat 全量刷新）；
month_key / discharge_date 用平表真实列（刷新期按原归一口径计算），v_drg_mr_wide
路径的费用/天数清洗表达式（REGEXP 守卫，DOUBLE 聚合语义）逐字保留以维持数值口径，
仅数据源换表。两个视图保留不动（其他潜在消费方兼容）。
"""
from __future__ import annotations

from typing import Any


def _render(template: str, **kwargs: str) -> str:
    """模板填充：按 {name} 记号做字面替换（SQL 内含 REGEXP 字面花括号，禁用 str.format）。"""
    for key, value in kwargs.items():
        template = template.replace("{" + key + "}", value)
    return template


# =====================================================
# 筛选字典（get_filters）
# =====================================================

FILTERS_DEPARTMENTS_SQL = """
        SELECT d.dept_code, d.dept_name, COUNT(*) AS discharges
        FROM t_drg_mr_flat f
        JOIN t_drg_dept_dict d ON d.dept_code = f.dept_code AND d.is_deleted = 0
        WHERE 1 = 1 {where}
        GROUP BY d.dept_code, d.dept_name
        ORDER BY discharges DESC
        """

FILTERS_MONTHS_SQL = """
        SELECT DISTINCT month_key FROM t_drg_mr_flat
        WHERE 1 = 1 {where}
        ORDER BY month_key
        """


def month_range_where(
    month_start: str | None, month_end: str | None,
) -> tuple[str, list[str]]:
    """筛选字典月份区间条件：month_key >= $1 / month_key <= $2（自增占位符）。

    返回 (where 片段, 参数列表)；两个边界均缺省时 where 为空串。
    """
    where = ""
    args: list[str] = []
    if month_start:
        where += f" AND month_key >= ${len(args) + 1}"
        args.append(month_start)
    if month_end:
        where += f" AND month_key <= ${len(args) + 1}"
        args.append(month_end)
    return where, args


def filters_departments_query(
    month_start: str | None, month_end: str | None,
) -> tuple[str, list[str]]:
    """科室出院量统计查询（t_drg_mr_flat × t_drg_dept_dict）。"""
    where, args = month_range_where(month_start, month_end)
    return _render(FILTERS_DEPARTMENTS_SQL, where=where), args


def filters_months_query(
    month_start: str | None, month_end: str | None,
) -> tuple[str, list[str]]:
    """可用月份去重列表查询。"""
    where, args = month_range_where(month_start, month_end)
    return _render(FILTERS_MONTHS_SQL, where=where), args


# =====================================================
# 病组/病种列表（get_disease_groups）
# =====================================================

# 病组列表排序字段白名单（防注入）
DISEASE_GROUP_SORTS = {"case_count", "avg_los", "avg_cost", "death_count"}

DISEASE_GROUPS_TOTAL_SQL = """
        SELECT COUNT(*) FROM (
            SELECT 1 FROM t_drg_mr_flat f
            WHERE f.dx_code IS NOT NULL AND f.dx_name IS NOT NULL AND f.dx_name <> '-'
            {where}
            GROUP BY f.dx_code, f.dx_name
        ) t
        """

DISEASE_GROUPS_LIST_SQL = """
        SELECT
            f.dx_code,
            f.dx_name,
            COUNT(*) AS case_count,
            ROUND(AVG(f.los_days), 1) AS avg_los,
            ROUND(AVG(f.total_cost), 0) AS avg_cost,
            COALESCE(SUM(CASE WHEN f.is_death THEN 1 ELSE 0 END), 0) AS death_count,
            COALESCE(SUM(CASE WHEN f.has_surgery THEN 1 ELSE 0 END), 0) AS surgery_count,
            COUNT(DISTINCT f.dept_code) AS dept_count
        FROM t_drg_mr_flat f
        WHERE f.dx_code IS NOT NULL AND f.dx_name IS NOT NULL AND f.dx_name <> '-'
        {where}
        GROUP BY f.dx_code, f.dx_name
        ORDER BY {order_by}
        LIMIT {limit_ph} OFFSET {offset_ph}
        """


def disease_groups_where(
    month_key: str | None, dept_code: str | None, keyword: str | None,
) -> tuple[str, list[str]]:
    """病组列表筛选条件：月份/科室等值 + 诊断名称模糊（自增占位符）。"""
    where = ""
    args: list[str] = []
    if month_key:
        where += f" AND f.month_key = ${len(args) + 1}"
        args.append(month_key)
    if dept_code:
        where += f" AND f.dept_code = ${len(args) + 1}"
        args.append(dept_code)
    if keyword:
        where += f" AND f.dx_name LIKE ${len(args) + 1}"
        args.append(f"%{keyword}%")
    return where, args


def disease_groups_order_by(sort: str, order: str) -> str:
    """列表排序片段：sort 走白名单（非法回退 case_count），order=='asc' → ASC 否则 DESC。"""
    sort_col = sort if sort in DISEASE_GROUP_SORTS else "case_count"
    order_dir = "ASC" if order == "asc" else "DESC"
    return f"{sort_col} {order_dir}, f.dx_name"


def disease_groups_total_query(
    where: str, args: list[str],
) -> tuple[str, list[str]]:
    """病组列表总数（子查询按 dx_code/dx_name 去重统计）。"""
    return _render(DISEASE_GROUPS_TOTAL_SQL, where=where), args


def disease_groups_list_query(
    where: str, args: list[str], sort: str, order: str,
    page_size: int, offset: int,
) -> tuple[str, list[Any]]:
    """病组列表分页查询：ORDER BY 白名单片段，LIMIT/OFFSET 占位符接在筛选参数之后。"""
    sql = _render(
        DISEASE_GROUPS_LIST_SQL,
        where=where,
        order_by=disease_groups_order_by(sort, order),
        limit_ph=f"${len(args) + 1}",
        offset_ph=f"${len(args) + 2}",
    )
    return sql, [*args, page_size, offset]


# =====================================================
# 病组详情 / 入组推理共用的 disease_stats 内联子查询
# =====================================================

# 原 service 两处内联（详情基础信息、推理按编码查诊断名）逐字节相同的中间子查询。
# P1-2：数据源改平表 t_drg_mr_flat——出院时间合法性守卫取消（平表刷新期已按同一
# 守卫预过滤，行集一致）；month_key/discharge_date 用平表真实列；费用/天数清洗
# 表达式（REGEXP 守卫、字符串→DOUBLE 聚合语义）逐字保留以维持数值口径。
DISEASE_STATS_SUBSQL = """\
    SELECT dx_code, dx_name,
           COUNT(*) AS case_count,
           ROUND(AVG(los_days), 1) AS avg_los,
           ROUND(AVG(total_cost), 0) AS avg_cost,
           COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS death_count,
           COALESCE(SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END), 0) AS surgery_count,
           COUNT(DISTINCT dept_code) AS dept_count
    FROM (
    SELECT mr.id,
           mr.`出院科别` AS dept_code,
           COALESCE(d.dept_name, ('科室' || mr.`出院科别`)) AS dept_name,
           mr.discharge_date,
           mr.month_key,
           CASE WHEN mr.`实际住院（天）` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`实际住院（天）` ELSE NULL END AS los_days,
           CASE WHEN mr.`住院总费用` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`住院总费用` ELSE NULL END AS total_cost,
           CASE WHEN mr.`住院总费用其中自付金额` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`住院总费用其中自付金额` ELSE NULL END AS self_pay,
           mr.`离院方式` AS discharge_way,
           (mr.`离院方式` = '5') AS is_death,
           (mr.`离院方式` = '4') AS is_noncompliant,
           NULLIF(mr.`出院主要诊断编码`, '') AS dx_code,
           NULLIF(mr.`出院主要诊断名称`, '') AS dx_name,
           NULLIF(mr.`主要手术操作名称`, '') AS surgery_name,
           NULLIF(mr.`主要手术操作编码`, '') AS surgery_code,
           NULLIF(mr.`主要手术操作级别`, '-') AS surgery_level,
           (COALESCE(mr.`主要手术操作级别`, '-') <> '-') AS has_surgery,
           NULLIF(mr.`医疗付费方式`, '') AS pay_way,
           NULLIF(mr.`入院途径`, '') AS admission_way,
           NULLIF(mr.`年龄（岁）`, '') AS age,
           NULLIF(mr.`性别`, '') AS gender,
           NULLIF(mr.`病案质量`, '') AS record_quality,
           NULLIF(mr.`是否为日间手术`, '') AS day_surgery
    FROM t_drg_mr_flat mr
    LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0) fact
    WHERE dx_code IS NOT NULL
    GROUP BY dx_code, dx_name
) disease_stats"""

DISEASE_GROUP_DETAIL_SQL = """
        SELECT dx_code, dx_name, case_count, avg_los, avg_cost,
               death_count, surgery_count, dept_count
        FROM (
{disease_stats}
        WHERE dx_code = $1
        """

INFERENCE_DX_NAME_SQL = """
            SELECT dx_name FROM (
{disease_stats}
            WHERE dx_code = $1 LIMIT 1
            """


def disease_group_detail_query(dx_code: str) -> tuple[str, list[str]]:
    """病组详情基础信息（嵌套 disease_stats 聚合后按 dx_code 等值取行）。"""
    return _render(DISEASE_GROUP_DETAIL_SQL, disease_stats=DISEASE_STATS_SUBSQL), [dx_code]


def inference_dx_name_query(dx_code: str) -> tuple[str, list[str]]:
    """入组推理：按诊断编码反查病案主要诊断名称（取 1 行）。"""
    return _render(INFERENCE_DX_NAME_SQL, disease_stats=DISEASE_STATS_SUBSQL), [dx_code]


# =====================================================
# 病组详情附属查询（月度趋势 / 科室分布 / 费用构成）
# =====================================================

DETAIL_MONTHLY_SQL = """
        SELECT month_key,
               COUNT(*) AS case_count,
               ROUND(AVG(los_days), 1) AS avg_los,
               ROUND(AVG(total_cost), 0) AS avg_cost,
               COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS death_count
        FROM t_drg_mr_flat
        WHERE dx_code = $1 AND dx_name IS NOT NULL AND dx_name <> '-'
        GROUP BY month_key
        ORDER BY month_key
        """

DETAIL_DEPT_DIST_SQL = """
        SELECT dept_code, dept_name, COUNT(*) AS case_count
        FROM t_drg_mr_flat
        WHERE dx_code = $1 AND dx_name IS NOT NULL AND dx_name <> '-'
        GROUP BY dept_code, dept_name
        ORDER BY case_count DESC
        """

COST_BREAKDOWN_SQL = """
        SELECT {select_parts}
        FROM t_drg_mr_flat
        WHERE `出院主要诊断编码` = $1
        """

# 费用构成列映射：显示名 -> medical_record 中文列名
COST_BREAKDOWN_COLS: list[tuple[str, str]] = [
    ("一般医疗服务费", "1.一般医疗服务费"),
    ("一般治疗操作费", "2.一般治疗操作费"),
    ("护理费", "3.护理费"),
    ("病理诊断费", "5.病理诊断费"),
    ("实验室诊断费", "6.实验室诊断费"),
    ("影像学诊断费", "7.影像学诊断费"),
    ("手术治疗费", "10.手术治疗费"),
    ("西药费", "13.西药费"),
    ("中成药费", "14.中成药费"),
    ("中草药费", "15.中草药费"),
    ("康复费", "11.康复费"),
    ("其他费", "24.其他费："),
]


def cost_breakdown_select() -> str:
    """费用构成 SELECT 片段：各费用列均值（纯数字正则守卫），别名 c0..cN。"""
    return ", ".join(
        f"ROUND(AVG(CASE WHEN `{col}` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN `{col}` END), 2) AS `c{i}`"
        for i, (_, col) in enumerate(COST_BREAKDOWN_COLS)
    )


def cost_breakdown_query(dx_code: str) -> tuple[str, list[str]]:
    """病组费用构成查询（t_drg_mr_flat 按出院主要诊断编码等值取均值行；
    费用分量清洗表达式逐字保留维持 DOUBLE 聚合数值口径）。"""
    return _render(COST_BREAKDOWN_SQL, select_parts=cost_breakdown_select()), [dx_code]


# =====================================================
# DRG 入组推理目录匹配（get_drg_inference）
# =====================================================

CATALOG_MATCH_BY_NAME_SQL = """
            SELECT drg_code, drg_name, adrg_code, adrg_name, mdc_code, mdc_name, specialty
            FROM t_drg_cn_catalog
            WHERE is_active = 1 AND is_deleted = 0
              AND (drg_name LIKE $1 OR adrg_name LIKE $1 OR mdc_name LIKE $1)
            ORDER BY drg_code
            LIMIT $2
            """

CATALOG_MATCH_BY_MDC_SQL = """
                SELECT drg_code, drg_name, adrg_code, adrg_name, mdc_code, mdc_name, specialty
                FROM t_drg_cn_catalog
                WHERE is_active = 1 AND is_deleted = 0 AND mdc_code = $1
                ORDER BY drg_code
                LIMIT $2
                """


# =====================================================
# 医务监管指标报表（_calc_period_stats / 结构报表）
# =====================================================

# 报表期间过滤片段生成器 -------------------------------------------------


def period_month_where(month_key: str | None) -> tuple[str, list[Any]]:
    """指标报表期间过滤：P1-2 改用平表真实列（month_key='YYYY-MM' → $1，
    原 REPLACE+SUBSTRING_INDEX 归一表达式取消）。"""
    if month_key:
        return (" AND mr.month_key = $1", [month_key])
    return "", []


PERIOD_BASE_STATS_SQL = """
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN COALESCE(mr.`主要手术操作级别`, '-') <> '-' THEN 1 ELSE 0 END), 0) AS surgeries,
            COALESCE(SUM(CASE WHEN NULLIF(mr.`主要手术操作级别`, '-') = '4' THEN 1 ELSE 0 END), 0) AS level4,
            ROUND(AVG(CASE WHEN mr.`住院总费用` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`住院总费用` ELSE NULL END), 2) AS avg_cost,
            ROUND(AVG(CASE WHEN mr.`13.西药费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`13.西药费` ELSE NULL END), 2) AS avg_drug_cost,
            ROUND(AVG(COALESCE(CASE WHEN mr.`22.治疗用一次性医用材料费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`22.治疗用一次性医用材料费` ELSE NULL END, 0)
               + COALESCE(CASE WHEN mr.`23.手术用一次性医用材料费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`23.手术用一次性医用材料费` ELSE NULL END, 0)), 2) AS avg_material_cost,
            ROUND(AVG(CASE WHEN mr.`10.手术治疗费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`10.手术治疗费` ELSE NULL END), 2) AS avg_surgery_cost,
            ROUND(AVG(CASE WHEN mr.`23.手术用一次性医用材料费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`23.手术用一次性医用材料费` ELSE NULL END), 2) AS avg_surgery_material_cost
        FROM t_drg_mr_flat mr
        WHERE mr.`出院时间` REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$'{month_where}
    """

PERIOD_MINIMAL_SQL = """
        SELECT COUNT(*) AS cnt
        FROM t_drg_mr_flat mr
        WHERE mr.`出院时间` REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$'{month_where}
          AND EXISTS (
            SELECT 1 FROM t_drg_surgery_catalog s
            WHERE s.is_minimally_invasive = 1 AND s.is_deleted = 0
              AND (s.procedure_name = mr.`主要手术操作名称` OR s.procedure_code = mr.`主要手术操作编码`)
          )
    """


def period_base_stats_query(month_key: str | None) -> tuple[str, list[Any]]:
    """期间基础统计 + 费用指标（t_drg_mr_flat，费用分量 COALESCE 兜底；
    严格斜杠守卫保留——行集 ⊂ 平表行集，维持原口径）。"""
    month_where, args = period_month_where(month_key)
    return _render(PERIOD_BASE_STATS_SQL, month_where=month_where), args


def period_minimal_query(month_key: str | None) -> tuple[str, list[Any]]:
    """微创手术例数（EXISTS 命中微创目录，避免行膨胀）。"""
    month_where, args = period_month_where(month_key)
    return _render(PERIOD_MINIMAL_SQL, month_where=month_where), args


# DRG 疾病结构报表（已开展/未开展） ---------------------------------------

DRG_STRUCTURE_ACTIVE_LIST_SQL = """
            SELECT g.drg_code, g.drg_name, g.weight_total AS weight,
                   g.case_count, g.avg_length_of_stay, g.avg_cost,
                   g.risk_level,
                   g.mdc_code,
                   c.mdc_name
            FROM drg.t_drg_group g
            JOIN drg.t_drg_cn_catalog c ON c.drg_code = g.drg_code AND c.is_deleted = 0
            WHERE g.is_deleted = 0{period_filter}
            ORDER BY g.weight_total DESC
            LIMIT {limit_ph} OFFSET {offset_ph}
        """

DRG_STRUCTURE_ACTIVE_COUNT_SQL = (
    "SELECT COUNT(*) FROM drg.t_drg_group g WHERE g.is_deleted = 0{period_filter}"
)

DRG_STRUCTURE_INACTIVE_LIST_SQL = """
            SELECT d.drg_code, d.drg_name, w.weight_rw AS weight,
                   NULL AS case_count, NULL AS avg_length_of_stay,
                   NULL AS avg_cost, NULL AS risk_level,
                   d.mdc_code, m.mdc_name
            FROM drg.t_drg_cn_drg d
            LEFT JOIN drg.t_drg_cn_drg_weight w ON w.drg_code = d.drg_code
            LEFT JOIN drg.t_drg_cn_mdc m ON m.mdc_code = d.mdc_code
            WHERE d.is_deleted = 0
              AND NOT EXISTS (
                SELECT 1 FROM drg.t_drg_group g
                WHERE g.drg_code = d.drg_code AND g.is_deleted = 0{period_filter}
              )
            ORDER BY d.drg_code
            LIMIT {limit_ph} OFFSET {offset_ph}
        """

DRG_STRUCTURE_INACTIVE_COUNT_SQL = """
            SELECT COUNT(*) FROM drg.t_drg_cn_drg d
            WHERE d.is_deleted = 0
              AND NOT EXISTS (
                SELECT 1 FROM t_drg_group g
                WHERE g.drg_code = d.drg_code AND g.is_deleted = 0{period_filter}
              )
        """


def structure_period_filter(month_key: str | None) -> tuple[str, list[Any]]:
    """结构报表周期过滤：analysis_period 与 month_key 同为 'YYYY-MM' 口径（$1）。"""
    if month_key:
        return (" AND g.analysis_period = $1", [month_key])
    return "", []


def drg_structure_active_list_query(
    month_key: str | None, page_size: int, offset: int,
) -> tuple[str, list[Any]]:
    """已开展 DRG 列表（本院有病例，JOIN 国标目录补 mdc_name）。"""
    period_filter, period_args = structure_period_filter(month_key)
    sql = _render(
        DRG_STRUCTURE_ACTIVE_LIST_SQL,
        period_filter=period_filter,
        limit_ph=f"${len(period_args) + 1}",
        offset_ph=f"${len(period_args) + 2}",
    )
    return sql, [*period_args, page_size, offset]


def drg_structure_active_count_query(month_key: str | None) -> tuple[str, list[Any]]:
    """已开展 DRG 总数。"""
    period_filter, period_args = structure_period_filter(month_key)
    return _render(DRG_STRUCTURE_ACTIVE_COUNT_SQL, period_filter=period_filter), period_args


def drg_structure_inactive_list_query(
    month_key: str | None, page_size: int, offset: int,
) -> tuple[str, list[Any]]:
    """未开展 DRG 列表（国标目录 NOT EXISTS 本院病组，权重/ MDC 目录补齐）。"""
    period_filter, period_args = structure_period_filter(month_key)
    sql = _render(
        DRG_STRUCTURE_INACTIVE_LIST_SQL,
        period_filter=period_filter,
        limit_ph=f"${len(period_args) + 1}",
        offset_ph=f"${len(period_args) + 2}",
    )
    return sql, [*period_args, page_size, offset]


def drg_structure_inactive_count_query(month_key: str | None) -> tuple[str, list[Any]]:
    """未开展 DRG 总数。"""
    period_filter, period_args = structure_period_filter(month_key)
    return _render(DRG_STRUCTURE_INACTIVE_COUNT_SQL, period_filter=period_filter), period_args


# =====================================================
# DRG 运行统计 / 病案查询（DRG-03 / DRG-04）
# =====================================================

DRG_STATISTICS_SQL = """
        SELECT COUNT(*) AS case_count,
               ROUND(AVG(los_days), 2) AS avg_los,
               ROUND(SUM(total_cost), 2) AS total_cost,
               ROUND(AVG(total_cost), 2) AS avg_cost,
               COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS death_count,
               COALESCE(SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END), 0) AS surgery_count,
               COALESCE(SUM(CASE WHEN day_surgery = '1' THEN 1 ELSE 0 END), 0) AS day_surgery_count
        FROM t_drg_mr_flat
        WHERE ($1 IS NULL OR YEAR(discharge_date) = $1)
          AND ($2 IS NULL OR dept_code = $2)
        """

RECORDS_WHERE = """
        WHERE ($1 IS NULL OR m.`病案号` LIKE '%' || $1 || '%')
          AND ($2 IS NULL OR f.dx_code LIKE $2 || '%')
    """

RECORDS_COUNT_SQL = f"""
        SELECT COUNT(*) AS total
        FROM t_drg_mr_flat f
        JOIN t_drg_mr m ON m.id = f.id AND m.is_deleted = 0
        {RECORDS_WHERE}
        """

RECORDS_LIST_SQL = f"""
        SELECT f.id AS record_id,
               m.`病案号` AS patient_no,
               m.`姓名` AS patient_name,
               f.dept_code,
               f.dept_name,
               f.discharge_date,
               f.los_days,
               f.total_cost,
               f.dx_code,
               f.dx_name,
               f.surgery_name,
               f.is_death
        FROM t_drg_mr_flat f
        JOIN t_drg_mr m ON m.id = f.id AND m.is_deleted = 0
        {RECORDS_WHERE}
        ORDER BY (f.discharge_date IS NULL), f.discharge_date DESC, f.id DESC
        LIMIT $3 OFFSET $4
        """
