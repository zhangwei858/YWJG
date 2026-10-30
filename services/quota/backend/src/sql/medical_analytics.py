"""运营决策中心原生 SQL（S7 收敛：自 services/medical_analytics_service.py 搬入）。

口径说明：
- 病案读模型 `drg`.`t_drg_mr_flat`（P1-2 由 drg.medical_record_fact / drg.v_drg_mr_wide
  切换为 bern-drg 的物化平表：V8 迁移建表，drg_case_batch 跑批末尾
  sp_refresh_mr_flat 全量刷新；列语义与原视图逐列一致，随批可见增量）。
- 跨库只读表一律 `` `库名`.`表名` `` 全限定（MySQL 无 search_path）。
- 参数一律 $n 编号占位符（由 ywjg_common.sqlbind 渲染为 MySQL 字面量）；
  动态条件经 builder 函数拼接静态片段，禁止拼接用户输入（排序/告警类型走白名单）。
"""
from __future__ import annotations

from typing import Any, Optional

# ============================================================
# 口径常量
# ============================================================

# 低风险(近似)死亡率口径：按低风险病种关键词近似匹配
# （本期无独立低风险病种字典，第5期可接入官方低风险病种清单精化）
LOW_RISK_KEYWORDS = "阑尾炎|剖宫产|正常分娩|白内障|疝|鞘膜积液|包皮环切|扁桃体"

# ============================================================
# 视图迁移：原 MEDICAL_RECORD_FACT / DEPT_MONTHLY_STATS
# 已移入后端 SQL，以下常量为唯一口径来源（P2-1：内联重复处统一引用本常量）。
# P1-2：数据源改平表 t_drg_mr_flat——清洗表达式（REGEXP 守卫、字符串→DOUBLE 聚合
# 语义）与出院时间守卫逐字保留（平表已按守卫预过滤，守卫为幂等冗余，行集一致）。
# ============================================================
_MEDICAL_RECORD_FACT_SELECT = """SELECT mr.id,
           mr.`出院科别` AS dept_code,
           COALESCE(d.dept_name, ('科室' || mr.`出院科别`)) AS dept_name,
           STR_TO_DATE(REPLACE(SUBSTRING_INDEX(mr.`出院时间`, ' ', 1), '/', '-'), '%Y-%m-%d') AS discharge_date,
           DATE_FORMAT(STR_TO_DATE(REPLACE(SUBSTRING_INDEX(mr.`出院时间`, ' ', 1), '/', '-'), '%Y-%m-%d'),'%Y-%m') AS month_key,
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
    FROM `drg`.`t_drg_mr_flat` mr
    LEFT JOIN `drg`.`t_drg_dept_dict` d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
    WHERE mr.`出院时间` REGEXP '^[0-9]{4}[/-][0-9]{1,2}[/-][0-9]{1,2}'"""

DEPT_MONTHLY_STATS = f"""SELECT dept_code, dept_name, month_key,
           COUNT(*) AS discharges,
           COALESCE(SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END), 0) AS surgeries,
           COALESCE(SUM(CASE WHEN surgery_level = '4' THEN 1 ELSE 0 END), 0) AS level4_surgeries,
           ROUND(AVG(los_days), 1) AS avg_los,
           ROUND(AVG(total_cost), 0) AS avg_cost,
           COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS deaths,
           COALESCE(SUM(CASE WHEN is_noncompliant THEN 1 ELSE 0 END), 0) AS noncompliant
    FROM ({_MEDICAL_RECORD_FACT_SELECT}) fact
    GROUP BY dept_code, dept_name, month_key"""


def p90_sql(where: str = "") -> str:
    """P90 标量子查询：MySQL 无 PERCENTILE_CONT，按 PG 连续分位数定义取
    rn = 0.9*(n-1)+1 处相邻两名的均值。"""
    return ("(SELECT AVG(t.total_cost) FROM ("
            "SELECT total_cost, ROW_NUMBER() OVER (ORDER BY total_cost) AS rn, "
            f"COUNT(*) OVER () AS n FROM `drg`.`t_drg_mr_flat` WHERE total_cost IS NOT NULL{where}) t "
            "WHERE t.rn IN (FLOOR(0.9 * (t.n - 1) + 1), CEIL(0.9 * (t.n - 1) + 1)))")


def p90_scalar_sql() -> str:
    """P90 阈值标量查询（仅用于响应展示，过滤已在各查询内完成）。"""
    return f"SELECT {p90_sql()} AS p90"


# ============================================================
# 全院监测总览（get_overview / get_filters）
# ============================================================


def overview_where(
    month_start: Optional[str],
    month_end: Optional[str],
    dept_code: Optional[str],
) -> tuple[str, list[str]]:
    """总览/性别年龄过滤片段：month_key 区间 + dept_code（参数化防注入）。

    编号随实参个数递增（跳过任一条件时不得空洞）。
    """
    where = ""
    args: list[str] = []
    if month_start:
        args.append(month_start)
        where += f" AND month_key >= ${len(args)}"
    if month_end:
        args.append(month_end)
        where += f" AND month_key <= ${len(args)}"
    if dept_code:
        args.append(dept_code)
        where += f" AND dept_code = ${len(args)}"
    return where, args


def overview_union_sql() -> str:
    """四路 UNION ALL 聚合片段（0=KPI 1=月度 2=付费方式 3=入院途径）。

    MySQL 无 GROUPING SETS/GROUPING()：4 种聚合各写一段 SELECT 再 UNION ALL，
    gset 手工标来源，未用到的维度补 NULL 对齐列。
    """
    measures = f"""
                COUNT(*) AS cnt,
                ROUND(AVG(los_days), 1) AS avg_los,
                ROUND(AVG(total_cost), 0) AS avg_cost,
                COALESCE(SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END), 0) AS surgeries,
                COALESCE(SUM(CASE WHEN surgery_level = '4' THEN 1 ELSE 0 END), 0) AS level4,
                COALESCE(SUM(CASE WHEN m.is_minimal > 0 THEN 1 ELSE 0 END), 0) AS minimal,
                COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS deaths,
                COALESCE(SUM(CASE WHEN is_noncompliant THEN 1 ELSE 0 END), 0) AS noncompliant,
                COALESCE(SUM(CASE WHEN dx_name REGEXP '{LOW_RISK_KEYWORDS}' THEN 1 ELSE 0 END), 0) AS low_risk_total,
                COALESCE(SUM(CASE WHEN is_death AND dx_name REGEXP '{LOW_RISK_KEYWORDS}' THEN 1 ELSE 0 END), 0) AS low_risk_deaths
            FROM filtered f
            LEFT JOIN mvi m ON m.id = f.id"""
    dims = ("month_key", "pay_way", "admission_way")
    parts = []
    for gset, dim in enumerate(("", *dims)):
        cols = ", ".join(d if d == dim else f"CAST(NULL AS CHAR) AS {d}" for d in dims)
        group = f" GROUP BY {dim}" if dim else ""
        parts.append(f"SELECT {gset} AS gset, {cols},{measures}{group}")
    return " UNION ALL ".join(parts)


def overview_main_sql(where: str) -> str:
    """全院监测总览主查询：CTE 过滤 + 转换一次完成，微创用 LEFT JOIN 替代
    EXISTS 标量子查询，四路聚合 UNION ALL 一次返回。"""
    return f"""
        WITH filtered AS (
            SELECT id, month_key, pay_way, admission_way, gender, age,
                   los_days, total_cost, has_surgery, surgery_level,
                   is_death, is_noncompliant, dx_name,
                   surgery_name, surgery_code
            FROM `drg`.`t_drg_mr_flat` f
            WHERE 1 = 1 {where}
        ),
        mvi AS (
            SELECT f.id,
                   COUNT(DISTINCT s.id) AS is_minimal
            FROM filtered f
            LEFT JOIN `drg`.`t_drg_surgery_catalog` s
                ON s.is_minimally_invasive = 1 AND s.is_deleted = 0
                AND (s.procedure_name = f.surgery_name OR s.procedure_code = f.surgery_code)
            GROUP BY f.id
        )
        {overview_union_sql()}
        ORDER BY gset, month_key, pay_way, admission_way
        """


def gender_age_sql(where: str) -> str:
    """性别年龄分布（独立轻量查询，数据量小，避免主查询复杂化）。"""
    return f"""
        SELECT gender,
               CASE WHEN a.age_num < 18 THEN '<18'
                    WHEN a.age_num < 30 THEN '18-29'
                    WHEN a.age_num < 45 THEN '30-44'
                    WHEN a.age_num < 60 THEN '45-59'
                    WHEN a.age_num < 75 THEN '60-74'
                    ELSE '75+' END AS age_group,
               COUNT(*) AS cnt
        FROM (
            SELECT gender,
                   CASE WHEN age REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN age ELSE NULL END AS age_num
            FROM `drg`.`t_drg_mr_flat`
            WHERE 1 = 1 {where}
        ) a
        WHERE a.age_num IS NOT NULL
        GROUP BY 1, 2
        ORDER BY cnt DESC, 1
        """


def month_range_where(
    month_start: Optional[str],
    month_end: Optional[str],
) -> tuple[str, list[str]]:
    """筛选字典月份区间过滤片段（编号随实参个数递增）。"""
    where = ""
    args: list[str] = []
    if month_start:
        where += f" AND month_key >= ${len(args) + 1}"
        args.append(month_start)
    if month_end:
        where += f" AND month_key <= ${len(args) + 1}"
        args.append(month_end)
    return where, args


def filters_dept_sql(where: str) -> str:
    """筛选字典：科室列表（含出院量）。"""
    return f"""
        SELECT d.dept_code, d.dept_name, COUNT(*) AS discharges
        FROM `drg`.`t_drg_mr_flat` f
        JOIN `drg`.`t_drg_dept_dict` d ON d.dept_code = f.dept_code AND d.is_deleted = 0
        WHERE 1 = 1 {where}
        GROUP BY d.dept_code, d.dept_name
        ORDER BY discharges DESC
        """


def filters_month_sql(where: str) -> str:
    """筛选字典：月份列表。"""
    return f"""
        SELECT DISTINCT month_key FROM `drg`.`t_drg_mr_flat`
        WHERE 1 = 1 {where}
        ORDER BY month_key
        """


# ============================================================
# task-010：DRG 病组分析 + 科室分析
# ============================================================


def disease_group_where(
    month_key: Optional[str],
    dept_code: Optional[str],
    keyword: Optional[str],
) -> tuple[str, list[str]]:
    """病组列表过滤片段（month_key/dept_code/关键词 LIKE，参数化防注入）。"""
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


def disease_group_count_sql(where: str) -> str:
    """病组总数（子查询去重统计）。"""
    return f"""
        SELECT COUNT(*) FROM (
            SELECT 1 FROM `drg`.`t_drg_mr_flat` f
            WHERE f.dx_code IS NOT NULL AND f.dx_name IS NOT NULL AND f.dx_name <> '-'
            {where}
            GROUP BY f.dx_code, f.dx_name
        ) t
        """


def disease_group_list_sql(where: str, sort_col: str, order_dir: str, n_args: int) -> str:
    """病组列表主查询（排序字段走白名单后传入，LIMIT 占位符接在筛选参数之后）。"""
    return f"""
        SELECT
            f.dx_code,
            f.dx_name,
            COUNT(*) AS case_count,
            ROUND(AVG(f.los_days), 1) AS avg_los,
            ROUND(AVG(f.total_cost), 0) AS avg_cost,
            COALESCE(SUM(CASE WHEN f.is_death THEN 1 ELSE 0 END), 0) AS death_count,
            COALESCE(SUM(CASE WHEN f.has_surgery THEN 1 ELSE 0 END), 0) AS surgery_count,
            COUNT(DISTINCT f.dept_code) AS dept_count
        FROM `drg`.`t_drg_mr_flat` f
        WHERE f.dx_code IS NOT NULL AND f.dx_name IS NOT NULL AND f.dx_name <> '-'
        {where}
        GROUP BY f.dx_code, f.dx_name
        ORDER BY {sort_col} {order_dir}, f.dx_name
        LIMIT ${n_args + 1} OFFSET ${n_args + 2}
        """


def month_eq_where(month_key: Optional[str]) -> tuple[str, list[str]]:
    """month_key 等值过滤片段（不传月份返回空片段与空参数）。"""
    where = ""
    args: list[str] = []
    if month_key:
        where = " AND month_key = $1"
        args.append(month_key)
    return where, args


def dept_stats_sql(where: str) -> str:
    """科室对比主查询：DEPT_MONTHLY_STATS 按科室聚合
    （住院日/费用按出院量加权平均）。"""
    return f"""
        SELECT
            dept_code,
            dept_name,
            SUM(discharges) AS discharges,
            SUM(surgeries) AS surgeries,
            SUM(level4_surgeries) AS level4_surgeries,
            SUM(deaths) AS deaths,
            SUM(noncompliant) AS noncompliant,
            ROUND(SUM(avg_los * discharges) / NULLIF(SUM(discharges), 0), 1) AS avg_los,
            ROUND(SUM(avg_cost * discharges) / NULLIF(SUM(discharges), 0), 0) AS avg_cost
        FROM ({DEPT_MONTHLY_STATS}) dept_stats
        WHERE 1 = 1 {where}
        GROUP BY dept_code, dept_name
        """


def dept_minimal_sql(month_key: Optional[str]) -> tuple[str, list[str]]:
    """微创手术数（按科室）——EXISTS 标量子查询：目录表可能一名多码，
    直接 JOIN 会让 COUNT(*) 翻倍。"""
    mvi_where = ""
    if month_key:
        mvi_where = " AND f.month_key = $1"
        mvi_args: list[str] = [month_key]
    else:
        mvi_args = []
    sql = f"""
        SELECT f.dept_code, COUNT(*) AS minimal
        FROM `drg`.`t_drg_mr_flat` f
        WHERE EXISTS (
            SELECT 1 FROM `drg`.`t_drg_surgery_catalog` s
            WHERE s.is_minimally_invasive = 1 AND s.is_deleted = 0
              AND (s.procedure_name = f.surgery_name OR s.procedure_code = f.surgery_code)
        ){mvi_where}
        GROUP BY f.dept_code
        """
    return sql, mvi_args


# ============================================================
# task-011: 国考指标监测
# ============================================================

GOUKAO_IND_LIST = """
        SELECT indicator_code, indicator_name, indicator_type,
               is_national, unit, formula, data_source, notes,
               orientation, sort_order
        FROM `drg`.`t_drg_perf_ind`
        WHERE is_deleted = 0
        ORDER BY sort_order
        """

GOUKAO_IND_BY_CODE = """
        SELECT indicator_code, indicator_name, indicator_type,
               is_national, unit, formula, data_source, notes,
               orientation, sort_order
        FROM `drg`.`t_drg_perf_ind`
        WHERE indicator_code = $1 AND is_deleted = 0
        """


def guokao_kpi_sql(where: str) -> str:
    """国考基础 KPI（出院量/手术/四级/日间/平均住院日）。"""
    return f"""
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END), 0) AS surgeries,
            COALESCE(SUM(CASE WHEN surgery_level = '4' THEN 1 ELSE 0 END), 0) AS level4,
            COALESCE(SUM(CASE WHEN day_surgery = '1' THEN 1 ELSE 0 END), 0) AS day_surgery,
            ROUND(AVG(los_days), 1) AS avg_los
        FROM `drg`.`t_drg_mr_flat` f
        WHERE 1=1 {where}
        """


def guokao_mvi_sql(where: str) -> str:
    """微创手术数（使用 EXISTS 避免行膨胀）。"""
    return f"""
        SELECT COUNT(*) AS minimal
        FROM `drg`.`t_drg_mr_flat` f
        WHERE 1=1 {where}
          AND EXISTS (
            SELECT 1 FROM `drg`.`t_drg_surgery_catalog` s
            WHERE s.is_minimally_invasive = 1 AND s.is_deleted = 0
              AND (s.procedure_name = f.surgery_name OR s.procedure_code = f.surgery_code)
          )
        """


def guokao_low_risk_sql(where: str) -> str:
    """低风险死亡率（近似：关键词命中病例的死亡占比）。"""
    return f"""
        SELECT
            COALESCE(SUM(CASE WHEN dx_name REGEXP $1 THEN 1 ELSE 0 END), 0) AS low_risk_total,
            COALESCE(SUM(CASE WHEN is_death AND dx_name REGEXP $1 THEN 1 ELSE 0 END), 0) AS low_risk_deaths
        FROM `drg`.`t_drg_mr_flat` f
        WHERE 1=1 {where}
        """


def guokao_single_disease_sql(where: str) -> str:
    """单病种质量控制（近似：命中单病种目录的病例中死亡数为0的比例）。"""
    return f"""
        SELECT
            COUNT(*) AS total_sd,
            COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS sd_deaths
        FROM `drg`.`t_drg_mr_flat` f
        WHERE 1=1 {where}
          AND EXISTS (
            SELECT 1 FROM `drg`.`t_drg_single_disease` sd
            WHERE sd.is_deleted = 0
              AND (f.dx_name LIKE '%' || sd.keywords || '%')
          )
        """


# 国考指标详情：月度趋势 + 微创 + 单病种 + 科室分布
GOUKAO_MONTHLY_TREND = """
            SELECT month_key,
                   COUNT(*) AS total,
                   COALESCE(SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END), 0) AS surgeries,
                   COALESCE(SUM(CASE WHEN surgery_level = '4' THEN 1 ELSE 0 END), 0) AS level4,
                   COALESCE(SUM(CASE WHEN day_surgery = '1' THEN 1 ELSE 0 END), 0) AS day_surgery,
                   ROUND(AVG(los_days), 1) AS avg_los,
                   COALESCE(SUM(CASE WHEN dx_name REGEXP $1 THEN 1 ELSE 0 END), 0) AS low_risk_total,
                   COALESCE(SUM(CASE WHEN is_death AND dx_name REGEXP $1 THEN 1 ELSE 0 END), 0) AS low_risk_deaths
            FROM `drg`.`t_drg_mr_flat`
            GROUP BY month_key
            ORDER BY month_key
            """

GOUKAO_MVI_BY_MONTH = """
            SELECT f.month_key, COUNT(*) AS minimal
            FROM `drg`.`t_drg_mr_flat` f
            WHERE EXISTS (
                SELECT 1 FROM `drg`.`t_drg_surgery_catalog` s
                WHERE s.is_minimally_invasive = 1 AND s.is_deleted = 0
                  AND (s.procedure_name = f.surgery_name OR s.procedure_code = f.surgery_code)
            )
            GROUP BY f.month_key
            """

GOUKAO_SD_BY_MONTH = """
            SELECT f.month_key,
                   COUNT(*) AS sd_total,
                   COALESCE(SUM(CASE WHEN f.is_death THEN 1 ELSE 0 END), 0) AS sd_deaths
            FROM `drg`.`t_drg_mr_flat` f
            WHERE EXISTS (
                SELECT 1 FROM `drg`.`t_drg_single_disease` sd
                WHERE sd.is_deleted = 0
                  AND (f.dx_name LIKE '%' || sd.keywords || '%')
            )
            GROUP BY f.month_key
            """

GOUKAO_DEPT_TOP = """
            SELECT dept_code, dept_name, COUNT(*) AS cnt
            FROM `drg`.`t_drg_mr_flat`
            GROUP BY dept_code, dept_name
            ORDER BY cnt DESC
            LIMIT 10
            """


# ============================================================
# task-014: 病案明细查询 + 导出（get_records，P1-1 手术级别下推）
# ============================================================


def records_where(
    month_key: Optional[str],
    dept_code: Optional[str],
    keyword: Optional[str],
    has_surgery: Optional[int],
    discharge_way: Optional[str],
    min_los: Optional[float],
    max_los: Optional[float],
    min_cost: Optional[float],
    max_cost: Optional[float],
    surgery_level: Optional[str],
) -> tuple[str, list[Any], int]:
    """病案明细过滤片段（P1-1：手术级别条件下推 SQL，过滤后再分页/计数）。

    返回 (where, args, 下一个占位符编号 idx)。
    """
    where = ""
    args: list[Any] = []
    idx = 1

    if month_key:
        where += f" AND month_key = ${idx}"
        args.append(month_key)
        idx += 1
    if dept_code:
        where += f" AND dept_code = ${idx}"
        args.append(dept_code)
        idx += 1
    if keyword:
        terms = [t.strip() for t in keyword.split(",") if t.strip()]
        if terms:
            # 多关键词（逗号分隔）= 任一命中：括号包住 OR，每个词一个独立占位符
            where += " AND (" + " OR ".join(f"dx_name LIKE ${idx + i}" for i in range(len(terms))) + ")"
            args.extend(f"%{t}%" for t in terms)
            idx += len(terms)
    if has_surgery is not None:
        where += f" AND has_surgery = ${idx}"
        args.append(bool(has_surgery))
        idx += 1
    if discharge_way:
        where += f" AND discharge_way = ${idx}"
        args.append(discharge_way)
        idx += 1
    if min_los is not None:
        where += f" AND los_days >= ${idx}"
        args.append(str(min_los))
        idx += 1
    if max_los is not None:
        where += f" AND los_days <= ${idx}"
        args.append(str(max_los))
        idx += 1
    if min_cost is not None:
        where += f" AND total_cost >= ${idx}"
        args.append(str(min_cost))
        idx += 1
    if max_cost is not None:
        where += f" AND total_cost <= ${idx}"
        args.append(str(max_cost))
        idx += 1
    if surgery_level:
        # P1-1：手术级别条件下推（api 层已 ge=1 le=4 校验，参数化绑定）
        where += f" AND surgery_level = ${idx}"
        args.append(str(surgery_level))
        idx += 1

    return where, args, idx


def records_count_sql(where: str) -> str:
    """病案明细总数（与列表同条件）。"""
    return f"SELECT COUNT(*) FROM `drg`.`t_drg_mr_flat` WHERE 1=1 {where}"


def records_list_sql(where: str, sort_col: str, order_dir: str, idx: int) -> str:
    """病案明细分页列表（排序字段走白名单后传入）。"""
    return f"""
        SELECT id, id AS patient_no, dept_name, dx_code, dx_name,
               surgery_name, surgery_level, los_days, total_cost, self_pay,
               discharge_way, discharge_date, gender, age, pay_way, admission_way,
               record_quality
        FROM `drg`.`t_drg_mr_flat`
        WHERE 1=1 {where}
        ORDER BY {sort_col} {order_dir}
        LIMIT ${idx} OFFSET ${idx + 1}
        """


# ============================================================
# task-012: 医疗质量监测（P1-2 四类告警条件下推）
# ============================================================


def month_dept_eq_where(
    month_key: Optional[str],
    dept_code: Optional[str],
) -> tuple[str, list[str]]:
    """质量监测过滤片段：month_key/dept_code 等值（编号随实参个数递增）。"""
    where = ""
    args: list[str] = []
    if month_key:
        args.append(month_key)
        where += f" AND month_key = ${len(args)}"
    if dept_code:
        args.append(dept_code)
        where += f" AND dept_code = ${len(args)}"
    return where, args


def quality_summary_sql(where: str) -> str:
    """医疗质量 KPI 汇总（高额判定在 SQL 里用 P90 子查询内联，口径同 p90_sql）。"""
    return f"""
        SELECT
            COUNT(*) AS total_cases,
            COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS death_count,
            COALESCE(SUM(CASE WHEN is_noncompliant THEN 1 ELSE 0 END), 0) AS noncompliant_count,
            COALESCE(SUM(CASE WHEN los_days >= 60 THEN 1 ELSE 0 END), 0) AS long_stay_count,
            COALESCE(SUM(CASE WHEN total_cost > {p90_sql(where)} THEN 1 ELSE 0 END), 0) AS high_cost_count,
            COALESCE(SUM(CASE WHEN is_death OR is_noncompliant THEN 1 ELSE 0 END), 0) AS replan_count,
            COALESCE(SUM(CASE WHEN record_quality = '甲' THEN 1 ELSE 0 END), 0) AS quality_jia,
            COALESCE(SUM(CASE WHEN record_quality = '乙' THEN 1 ELSE 0 END), 0) AS quality_yi,
            COALESCE(SUM(CASE WHEN record_quality = '丙' THEN 1 ELSE 0 END), 0) AS quality_bing,
            COALESCE(SUM(CASE WHEN record_quality IS NULL OR record_quality = '' THEN 1 ELSE 0 END), 0) AS quality_unrated
        FROM `drg`.`t_drg_mr_flat`
        WHERE 1=1 {where}
        """


def quality_alert_where(
    alert_type: str,
    month_key: Optional[str],
    dept_code: Optional[str],
    keyword: Optional[str],
) -> tuple[str, list[Any], int]:
    """异常病例过滤片段（P1-2：四类告警条件下推 SQL，过滤后再计数/分页）。

    告警口径（与 quality_summary_sql 一致）：
    - death：离院方式=5（死亡）
    - noncompliant：离院方式=4（非医嘱离院）
    - long_stay：住院天数 >= 60
    - high_cost：总费用 > 全局 P90（P90 子查询内联进 WHERE，口径同 p90_sql）
    - replan：死亡或非医嘱离院（31 日内再住院计划的近似口径）
    - all：不加告警条件

    返回 (where, args, 下一个占位符编号 idx)。
    """
    # 构建 WHERE 子句
    where_clauses = ["1=1"]
    args: list[Any] = []
    idx = 1

    if month_key:
        where_clauses.append(f"month_key = ${idx}")
        args.append(month_key)
        idx += 1
    if dept_code:
        where_clauses.append(f"dept_code = ${idx}")
        args.append(dept_code)
        idx += 1
    if keyword:
        where_clauses.append(f"(id LIKE ${idx} OR dx_name LIKE ${idx})")
        args.append(f"%{keyword}%")
        idx += 1

    # 告警类型条件下推（各分支均为静态 SQL 片段，无注入面）
    if alert_type == "death":
        where_clauses.append("is_death")
    elif alert_type == "noncompliant":
        where_clauses.append("is_noncompliant")
    elif alert_type == "long_stay":
        where_clauses.append("los_days >= 60")
    elif alert_type == "high_cost":
        where_clauses.append(f"total_cost > {p90_sql()}")
    elif alert_type == "replan":
        where_clauses.append("(is_death OR is_noncompliant)")

    where = " AND ".join(where_clauses)
    return where, args, idx


def quality_alert_count_sql(where: str) -> str:
    """异常病例总数（与列表同条件，口径一致）。"""
    return f"SELECT COUNT(*) AS cnt FROM `drg`.`t_drg_mr_flat` WHERE {where}"


def quality_alert_list_sql(where: str, idx: int) -> str:
    """异常病例明细分页列表。"""
    return f"""
        SELECT id, id AS patient_no, dept_name, dx_name, los_days, total_cost,
               discharge_way, discharge_date, gender, age,
               is_death, is_noncompliant
        FROM `drg`.`t_drg_mr_flat`
        WHERE {where}
        ORDER BY discharge_date DESC, id DESC
        LIMIT ${idx} OFFSET ${idx + 1}
        """


def quality_trends_sql() -> str:
    """质量趋势按月聚合（高额费用用一次性算出的 P90 阈值 $1，LIMIT $2）。"""
    return f"""
        SELECT month_key,
               COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS deaths,
               COALESCE(SUM(CASE WHEN is_noncompliant THEN 1 ELSE 0 END), 0) AS noncompliant,
               COALESCE(SUM(CASE WHEN los_days >= 60 THEN 1 ELSE 0 END), 0) AS long_stay,
               COALESCE(SUM(CASE WHEN total_cost > $1 THEN 1 ELSE 0 END), 0) AS high_cost,
            COALESCE(SUM(CASE WHEN is_death OR is_noncompliant THEN 1 ELSE 0 END), 0) AS replan
        FROM `drg`.`t_drg_mr_flat`
        GROUP BY month_key
        ORDER BY month_key DESC
        LIMIT ${2}
        """


# ============================================================
# task-013: 单病种质量监测
# ============================================================


def single_disease_where(system_name: Optional[str]) -> tuple[str, list[str], int]:
    """单病种列表过滤片段（目录表软删过滤 + 可选系统分类）。

    返回 (where, args, 下一个占位符编号 idx)。
    """
    where_clauses = ["sd.is_deleted = 0"]
    args: list[str] = []
    idx = 1
    if system_name:
        where_clauses.append(f"sd.system_name = ${idx}")
        args.append(system_name)
        idx += 1
    return " AND ".join(where_clauses), args, idx


def single_disease_base_sql(where: str, order_dir: str) -> str:
    """单病种列表主查询（JSON_TABLE 拆分关键词目录做 LIKE 匹配）。"""
    return f"""
        SELECT sd.disease_code, sd.disease_name, sd.system_name,
               COALESCE(SUM(CASE WHEN f.dx_name IS NOT NULL THEN 1 ELSE 0 END), 0) AS case_count,
               ROUND(AVG(f.los_days), 1) AS avg_los,
               ROUND(AVG(f.total_cost), 0) AS avg_cost,
               COALESCE(SUM(CASE WHEN f.is_death THEN 1 ELSE 0 END), 0) AS death_count
        FROM `drg`.`t_drg_single_disease` sd
        LEFT JOIN `drg`.`t_drg_mr_flat` f ON f.dx_name IS NOT NULL
            AND EXISTS (
                SELECT 1 FROM JSON_TABLE(
                    CONCAT('["', REPLACE(sd.keywords, ',', '","'), '"]'),
                    '$[*]' COLUMNS(kw VARCHAR(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')
                ) AS jt
                WHERE f.dx_name LIKE '%' || TRIM(jt.kw) || '%'
            )
        WHERE {where}
        GROUP BY sd.disease_code, sd.disease_name, sd.system_name
        ORDER BY `case_count` {order_dir}, sd.disease_code
    """


def single_disease_count_sql(system_name: Optional[str], idx: int, args: list) -> str:
    """单病种总数（含无病例的）。

    注意与历史行为逐字一致：system_name 条件占位符沿用调用方编号 idx，
    且命中时向调用方 args 追加一次 system_name（沿用旧实现的参数序列）。
    """
    total_sql = f"SELECT COUNT(*) AS cnt FROM `drg`.`t_drg_single_disease` WHERE is_deleted = 0"
    if system_name:
        total_sql += f" AND system_name = ${idx}"
        args.append(system_name)
    return total_sql


def single_disease_page_sql(base_sql: str, idx: int) -> str:
    """单病种分页：在列表主查询后接 LIMIT/OFFSET（占位符接在筛选参数之后）。"""
    return f"{base_sql} LIMIT ${idx} OFFSET ${idx + 1}"


SINGLE_DISEASE_SYSTEMS = "SELECT system_name, COUNT(*) AS cnt FROM `drg`.`t_drg_single_disease` WHERE is_deleted = 0 GROUP BY system_name ORDER BY cnt DESC"

SINGLE_DISEASE_BY_CODE = "SELECT disease_code, disease_name, system_name, keywords FROM `drg`.`t_drg_single_disease` WHERE disease_code = $1 AND is_deleted = 0"

SINGLE_DISEASE_MONTHLY = """
        SELECT f.month_key, COUNT(*) AS case_count,
               ROUND(AVG(f.los_days), 1) AS avg_los,
               ROUND(AVG(f.total_cost), 0) AS avg_cost,
               COALESCE(SUM(CASE WHEN f.is_death THEN 1 ELSE 0 END), 0) AS death_count
        FROM `drg`.`t_drg_mr_flat` f
        WHERE EXISTS (
            SELECT 1 FROM JSON_TABLE(
                CONCAT('["', REPLACE($1, ',', '","'), '"]'),
                '$[*]' COLUMNS(kw VARCHAR(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')
            ) AS jt
            WHERE f.dx_name LIKE '%' || TRIM(jt.kw) || '%'
        )
        GROUP BY f.month_key
        ORDER BY f.month_key
        """

SINGLE_DISEASE_DEPT_DIST = """
        SELECT dept_code, dept_name, COUNT(*) AS case_count
        FROM `drg`.`t_drg_mr_flat` f
        WHERE EXISTS (
            SELECT 1 FROM JSON_TABLE(
                CONCAT('["', REPLACE($1, ',', '","'), '"]'),
                '$[*]' COLUMNS(kw VARCHAR(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')
            ) AS jt
            WHERE f.dx_name LIKE '%' || TRIM(jt.kw) || '%'
        )
        GROUP BY dept_code, dept_name
        ORDER BY case_count DESC
        LIMIT 10
        """

SINGLE_DISEASE_TOP_CASES = """
        SELECT id, dept_name, los_days, total_cost, is_death
        FROM `drg`.`t_drg_mr_flat` f
        WHERE EXISTS (
            SELECT 1 FROM JSON_TABLE(
                CONCAT('["', REPLACE($1, ',', '","'), '"]'),
                '$[*]' COLUMNS(kw VARCHAR(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')
            ) AS jt
            WHERE f.dx_name LIKE '%' || TRIM(jt.kw) || '%'
        )
        ORDER BY discharge_date DESC
        LIMIT 20
        """


# ============================================================
# task-014: 病案明细查询（get_medical_records，导出走游标分批复用）
# ============================================================


def medical_records_where(
    month_key: Optional[str],
    dept_code: Optional[str],
    keyword: Optional[str],
    has_surgery: Optional[int],
    discharge_way: Optional[str],
    min_los: Optional[float],
    max_los: Optional[float],
    min_cost: Optional[float],
    max_cost: Optional[float],
) -> tuple[str, list[Any], int]:
    """病案明细（导出口径）过滤片段。返回 (where, args, 下一个占位符编号 idx)。"""
    where_clauses = ["1=1"]
    args: list[Any] = []
    idx = 1

    if month_key:
        where_clauses.append(f"month_key = ${idx}")
        args.append(month_key)
        idx += 1
    if dept_code:
        where_clauses.append(f"dept_code = ${idx}")
        args.append(dept_code)
        idx += 1
    if keyword:
        where_clauses.append(f"(id LIKE ${idx} OR dx_name LIKE ${idx})")
        args.append(f"%{keyword}%")
        idx += 1
    if has_surgery is not None:
        where_clauses.append(f"has_surgery = ${idx}")
        args.append(bool(has_surgery))
        idx += 1
    if discharge_way:
        where_clauses.append(f"discharge_way = ${idx}")
        args.append(discharge_way)
        idx += 1
    if min_los is not None:
        where_clauses.append(f"los_days >= ${idx}")
        args.append(min_los)
        idx += 1
    if max_los is not None:
        where_clauses.append(f"los_days <= ${idx}")
        args.append(max_los)
        idx += 1
    if min_cost is not None:
        where_clauses.append(f"total_cost >= ${idx}")
        args.append(min_cost)
        idx += 1
    if max_cost is not None:
        where_clauses.append(f"total_cost <= ${idx}")
        args.append(max_cost)
        idx += 1

    where = " AND ".join(where_clauses)
    return where, args, idx


def medical_records_count_sql(where: str) -> str:
    """病案明细（导出口径）总数。"""
    return f"SELECT COUNT(*) AS cnt FROM `drg`.`t_drg_mr_flat` WHERE {where}"


def medical_records_list_sql(where: str, sort_col: str, order_dir: str, idx: int) -> str:
    """病案明细（导出口径）分页列表（ORDER BY 附加 id 决定序稳定翻页）。"""
    return f"""
        SELECT id, id AS patient_no, dept_name, dx_code, dx_name,
               surgery_name, surgery_level, los_days, total_cost, self_pay,
               discharge_way, discharge_date, gender, age, pay_way, admission_way, record_quality
        FROM `drg`.`t_drg_mr_flat`
        WHERE {where}
        ORDER BY {sort_col} {order_dir}, id {order_dir}
        LIMIT ${idx} OFFSET ${idx + 1}
        """


# ============================================================
# 医务监管指标报表（费用控制 / 医疗服务，查 t_drg_mr_flat 物化平表）
# ============================================================


def wide_month_where(month_key: Optional[str]) -> tuple[str, list]:
    """平表月份过滤：P1-2 改用真实列 mr.month_key（原 REPLACE+SUBSTRING_INDEX
    月份归一解析取消，归一口径已在刷新期物化进 month_key 列）。

    费用控制报表与 HQMS 单病种报表共用同一月份口径。
    """
    where = ""
    args: list = []
    if month_key:
        where = " AND mr.month_key = $1"
        args.append(month_key)
    return where, args


def period_stats_base_sql(where: str) -> str:
    """基础统计 + 费用指标（从 t_drg_mr_flat 平表查询）。

    P2-4：同时返回费用合计（sum_*），供药占比/耗材占比按 SUM/SUM 口径计算
    （与 HQMS 单病种报表对齐，避免 AVG/AVG 分子分母病例集不一致导致的口径偏差）。
    严格斜杠守卫保留：其行集 ⊂ 平表行集（平表守卫更宽），维持原口径不变。
    """
    return f"""
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN COALESCE(mr.`主要手术操作级别`, '-') <> '-' THEN 1 ELSE 0 END), 0) AS surgeries,
            COALESCE(SUM(CASE WHEN NULLIF(mr.`主要手术操作级别`, '-') = '4' THEN 1 ELSE 0 END), 0) AS level4,
            ROUND(AVG(CASE WHEN mr.`住院总费用` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`住院总费用` ELSE NULL END), 2) AS avg_cost,
            ROUND(AVG(CASE WHEN mr.`13.西药费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`13.西药费` ELSE NULL END), 2) AS avg_drug_cost,
            ROUND(AVG(CASE WHEN mr.`22.治疗用一次性医用材料费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`22.治疗用一次性医用材料费` ELSE NULL END
               + CASE WHEN mr.`23.手术用一次性医用材料费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`23.手术用一次性医用材料费` ELSE NULL END), 2) AS avg_material_cost,
            ROUND(AVG(CASE WHEN mr.`10.手术治疗费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`10.手术治疗费` ELSE NULL END), 2) AS avg_surgery_cost,
            ROUND(AVG(CASE WHEN mr.`23.手术用一次性医用材料费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`23.手术用一次性医用材料费` ELSE NULL END), 2) AS avg_surgery_material_cost,
            COALESCE(SUM(CASE WHEN mr.`住院总费用` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`住院总费用` ELSE NULL END), 0) AS sum_cost,
            COALESCE(SUM(CASE WHEN mr.`13.西药费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`13.西药费` ELSE NULL END), 0) AS sum_drug_cost,
            COALESCE(SUM(CASE WHEN mr.`22.治疗用一次性医用材料费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`22.治疗用一次性医用材料费` ELSE NULL END
               + CASE WHEN mr.`23.手术用一次性医用材料费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`23.手术用一次性医用材料费` ELSE NULL END), 0) AS sum_material_cost
        FROM `drg`.`t_drg_mr_flat` mr
        WHERE mr.`出院时间` REGEXP '^[0-9]{{4}}/[0-9]{{1,2}}/[0-9]{{1,2}}$'{where}
    """


def period_stats_mvi_sql(mvi_where: str) -> str:
    """微创手术数（使用 EXISTS 避免行膨胀）。"""
    return f"""
        SELECT COUNT(*) AS cnt
        FROM `drg`.`t_drg_mr_flat` mr
        WHERE mr.`出院时间` REGEXP '^[0-9]{{4}}/[0-9]{{1,2}}/[0-9]{{1,2}}$'{mvi_where}
          AND EXISTS (
            SELECT 1 FROM `drg`.`t_drg_surgery_catalog` s
            WHERE s.is_minimally_invasive = 1 AND s.is_deleted = 0
              AND (s.procedure_name = mr.`主要手术操作名称` OR s.procedure_code = mr.`主要手术操作编码`)
          )
    """


# ============================================================
# DRG 疾病结构报表（已开展/未开展）
# ============================================================


def drg_period_filter(month_key: Optional[str]) -> tuple[str, list]:
    """P2-5：active 分支按 t_drg_group.analysis_period（'YYYY-MM'，有索引
    idx_drg_analysis_period）过滤当月病组，未传月份保持全周期口径。"""
    period_filter = " AND g.analysis_period = $1" if month_key else ""
    period_args: list = [month_key] if month_key else []
    return period_filter, period_args


def drg_active_list_sql(period_filter: str, n_args: int) -> str:
    """本院有病例的 DRG 列表（LIMIT 占位符接在周期参数之后）。"""
    return f"""
            SELECT g.drg_code, g.drg_name, g.weight_total AS weight,
                   g.case_count, g.avg_length_of_stay, g.avg_cost,
                   g.risk_level,
                   g.mdc_code,
                   c.mdc_name
            FROM drg.t_drg_group g
            JOIN drg.t_drg_cn_catalog c ON c.drg_code = g.drg_code AND c.is_deleted = 0
            WHERE g.is_deleted = 0{period_filter}
            ORDER BY g.weight_total DESC
            LIMIT ${n_args + 1} OFFSET ${n_args + 2}
        """


def drg_active_count_sql(period_filter: str) -> str:
    """本院有病例的 DRG 总数。"""
    return f"SELECT COUNT(*) FROM drg.t_drg_group g WHERE g.is_deleted = 0{period_filter}"


DRG_INACTIVE_LIST = """
            SELECT d.drg_code, d.drg_name, w.weight_rw AS weight,
                   NULL AS case_count, NULL AS avg_length_of_stay,
                   NULL AS avg_cost, NULL AS risk_level,
                   d.mdc_code, m.mdc_name
            FROM drg.t_drg_cn_drg d
            LEFT JOIN drg.t_drg_cn_drg_weight w ON w.drg_code = d.drg_code
            LEFT JOIN drg.t_drg_cn_mdc m ON m.mdc_code = d.mdc_code
            WHERE d.is_deleted = 0
              AND NOT EXISTS (
                SELECT 1 FROM drg.t_drg_group g WHERE g.drg_code = d.drg_code AND g.is_deleted = 0
              )
            ORDER BY d.drg_code
            LIMIT ${1} OFFSET ${2}
        """

DRG_INACTIVE_COUNT = """
            SELECT COUNT(*) FROM drg.t_drg_cn_drg d
            WHERE d.is_deleted = 0
              AND NOT EXISTS (
                SELECT 1 FROM drg.t_drg_group g WHERE g.drg_code = d.drg_code AND g.is_deleted = 0
              )
        """


# ============================================================
# HQMS 单病种质量报表（规则表 drg.t_drg_hqms_single_disease）
# ============================================================


def hqms_num(col: str) -> str:
    """数值列清洗：脏数据（非数字）置 NULL 后参与聚合。"""
    return (
        f"CASE WHEN mr.`{col}` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`{col}` ELSE NULL END"
    )


HQMS_RULES_CTE = """
        SELECT disease_code, disease_name, 'HQMS' AS system_name,
               icd_dx, icd_oper, exclude_dx, age_from, age_to
        FROM drg.t_drg_hqms_single_disease WHERE is_deleted = 0
          AND (icd_dx IS NOT NULL OR icd_oper IS NOT NULL)
    """


def hqms_report_sql(where: str) -> str:
    """HQMS 单病种质量报表主查询（ICD 编码前缀 JSON_TABLE 匹配 + 排除规则 + 年龄区间）。

    P1-2：数据源改平表 t_drg_mr_flat；JSON_TABLE 拆的是规则侧前缀清单，病案侧
    命中列为 出院主要诊断编码 / 主要手术操作编码（主诊断/主手术，平表直通列），
    与 all_dx_codes（其他诊断全集）语义不同，故匹配列保持不变、口径逐条对齐。
    严格斜杠守卫保留：其行集 ⊂ 平表行集，维持原口径。

    匹配规则（与 HQMS 目录 seed 数据配套）：
    - icd_dx 非空：出院主要诊断编码 LIKE '前缀%'
    - icd_oper 非空：主要手术操作编码 LIKE '前缀%'
    - exclude_dx 非空：出院主要诊断编码 NOT LIKE '排除前缀%'
    - age_from/age_to：年龄（岁）区间约束
    """
    return f"""
        WITH rules AS ({HQMS_RULES_CTE}),
        matched AS (
            SELECT mr.id AS mr_id, r.disease_code
            FROM `drg`.`t_drg_mr_flat` mr
            JOIN rules r ON TRUE
            WHERE mr.`出院时间` REGEXP '^[0-9]{{4}}/[0-9]{{1,2}}/[0-9]{{1,2}}$'{where}
              AND (
                  (r.icd_dx IS NOT NULL
                   AND EXISTS (
                       SELECT 1 FROM JSON_TABLE(
                           CONCAT('["', REPLACE(r.icd_dx, ',', '","'), '"]'),
                           '$[*]' COLUMNS(p VARCHAR(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')
                       ) AS jt
                       WHERE mr.`出院主要诊断编码` LIKE TRIM(jt.p) || '%'
                   ))
                  OR (r.icd_oper IS NOT NULL AND r.icd_dx IS NULL
                      AND EXISTS (
                          SELECT 1 FROM JSON_TABLE(
                              CONCAT('["', REPLACE(r.icd_oper, ',', '","'), '"]'),
                              '$[*]' COLUMNS(p VARCHAR(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')
                          ) AS jt
                          WHERE mr.`主要手术操作编码` LIKE TRIM(jt.p) || '%'
                      ))
                  OR (r.icd_dx IS NOT NULL AND r.icd_oper IS NOT NULL
                      AND EXISTS (
                          SELECT 1 FROM JSON_TABLE(
                              CONCAT('["', REPLACE(r.icd_dx, ',', '","'), '"]'),
                              '$[*]' COLUMNS(p VARCHAR(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')
                          ) AS jt
                          WHERE mr.`出院主要诊断编码` LIKE TRIM(jt.p) || '%'
                      )
                      AND EXISTS (
                          SELECT 1 FROM JSON_TABLE(
                              CONCAT('["', REPLACE(r.icd_oper, ',', '","'), '"]'),
                              '$[*]' COLUMNS(p VARCHAR(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')
                          ) AS jt
                          WHERE mr.`主要手术操作编码` LIKE TRIM(jt.p) || '%'
                      ))
              )
              AND (r.exclude_dx IS NULL
                   OR NOT EXISTS (
                       SELECT 1 FROM JSON_TABLE(
                           CONCAT('["', REPLACE(r.exclude_dx, ',', '","'), '"]'),
                           '$[*]' COLUMNS(p VARCHAR(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')
                       ) AS jt
                       WHERE mr.`出院主要诊断编码` LIKE TRIM(jt.p) || '%'
                   ))
              AND (r.age_from IS NULL
                   OR (mr.`年龄（岁）` REGEXP '^[0-9]+$'
                       AND CAST(mr.`年龄（岁）` AS SIGNED) >= r.age_from))
              AND (r.age_to IS NULL
                   OR (mr.`年龄（岁）` REGEXP '^[0-9]+$'
                       AND CAST(mr.`年龄（岁）` AS SIGNED) <= r.age_to))
        )
        SELECT r.disease_code, r.disease_name, r.system_name,
               COUNT(*) AS total,
               COALESCE(SUM(CASE WHEN mr.`离院方式` = '5' THEN 1 ELSE 0 END), 0) AS deaths,
               COALESCE(SUM(CASE WHEN {hqms_num('其中：抗菌药物费')} > 0 THEN 1 ELSE 0 END), 0) AS antibiotic_used,
               ROUND(AVG({hqms_num('实际住院（天）')}), 2) AS avg_los,
               ROUND(AVG({hqms_num('住院总费用')}), 2) AS avg_cost,
               ROUND(AVG({hqms_num('13.西药费')} + {hqms_num('14.中成药费')} + {hqms_num('15.中草药费')}), 2) AS avg_drug,
               ROUND(AVG({hqms_num('22.治疗用一次性医用材料费')} + {hqms_num('23.手术用一次性医用材料费')}), 2) AS avg_material,
               ROUND(SUM({hqms_num('13.西药费')} + {hqms_num('14.中成药费')} + {hqms_num('15.中草药费')})
                     / NULLIF(SUM({hqms_num('住院总费用')}), 0) * 100, 2) AS drug_ratio,
               ROUND(SUM({hqms_num('22.治疗用一次性医用材料费')} + {hqms_num('23.手术用一次性医用材料费')})
                     / NULLIF(SUM({hqms_num('住院总费用')}), 0) * 100, 2) AS material_ratio
        FROM matched m
        JOIN `drg`.`t_drg_mr_flat` mr ON mr.id = m.mr_id
        JOIN rules r ON r.disease_code = m.disease_code
        GROUP BY r.disease_code, r.disease_name, r.system_name
        HAVING COUNT(*) > 0
        ORDER BY total DESC
    """
