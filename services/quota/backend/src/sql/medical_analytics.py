"""运营决策中心原生 SQL（S7 重收敛：自 services/medical_analytics_service.py 搬入）。

口径说明：
- 病案读模型 `drg`.`mv_medical_record_fact`（V13 物化表，实时口径见
  `drg`.`medical_record_fact_src`，批末由 bern-drg runners 刷新）；宽表兼容视图
  `drg`.`v_drg_mr_wide` 供费用控制 / HQMS 报表取费用分项列。
- 跨库表一律 `` `库名`.`表名` `` 全限定（MySQL 无 search_path）。
- 参数一律 $n 编号占位符（由 ywjg_common.sqlbind 渲染为 MySQL 字面量）；
  动态条件经本模块 builder 函数拼接静态片段并参数化，排序/告警类型走白名单，
  禁止拼接用户输入。
- 本模块只拼 SQL；取值/达标判定等口径辅助函数（_pct/_guokao_* 等）留在服务层。
"""
from __future__ import annotations

from typing import Any, Optional

# ============================================================
# 口径常量
# ============================================================

# 低风险组判定：病例所属病组 risk_level=1（与 bern-drg 质量报表同口径）。
# 关联键：t_drg_main.record_id=病例 id，病组按 (drg_code, analysis_period) 对齐出院月份；
# 真库全期核对（2025-09~2026-10）与 t_drg_group 汇总口径逐月完全一致。
def low_risk_case_predicate(alias: str = "f") -> str:
    return (
        "EXISTS (SELECT 1 FROM `drg`.`t_drg_main` lrm "
        "JOIN `drg`.`t_drg_group` lrg ON lrg.drg_code = lrm.drg_code "
        f"AND lrg.analysis_period = {alias}.month_key AND lrg.risk_level = 1 AND lrg.is_deleted = 0 "
        f"WHERE lrm.record_id = {alias}.id)"
    )

# ============================================================
# 视图迁移：原 MEDICAL_RECORD_FACT / DEPT_MONTHLY_STATS / DISEASE_GROUP_STATS
# 已移入后端 SQL，以下常量供后续查询引用
# ============================================================
MEDICAL_RECORD_FACT = """SELECT mr.id,
           mr.`出院科别` AS dept_code,
           COALESCE(d.dept_name, ('科室' || mr.`出院科别`)) AS dept_name,
           STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d') AS discharge_date,
           DATE_FORMAT(STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d'),'%Y-%m') AS month_key,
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
    FROM `drg`.`v_drg_mr_wide` mr
    LEFT JOIN `drg`.`t_drg_dept_dict` d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
    WHERE mr.`出院时间` REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$'"""

DEPT_MONTHLY_STATS = """SELECT dept_code, dept_name, month_key,
           COUNT(*) AS discharges,
           COALESCE(SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END), 0) AS surgeries,
           COALESCE(SUM(CASE WHEN surgery_level = '4' THEN 1 ELSE 0 END), 0) AS level4_surgeries,
           ROUND(AVG(los_days), 1) AS avg_los,
           ROUND(AVG(total_cost), 0) AS avg_cost,
           COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS deaths,
           COALESCE(SUM(CASE WHEN is_noncompliant THEN 1 ELSE 0 END), 0) AS noncompliant
    FROM (
    SELECT mr.id,
           mr.`出院科别` AS dept_code,
           COALESCE(d.dept_name, ('科室' || mr.`出院科别`)) AS dept_name,
           STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d') AS discharge_date,
           DATE_FORMAT(STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d'),'%Y-%m') AS month_key,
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
    FROM `drg`.`v_drg_mr_wide` mr
    LEFT JOIN `drg`.`t_drg_dept_dict` d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
    WHERE mr.`出院时间` REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$') fact
    GROUP BY dept_code, dept_name, month_key"""

DISEASE_GROUP_STATS = """SELECT dx_code, dx_name,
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
           STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d') AS discharge_date,
           DATE_FORMAT(STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d'),'%Y-%m') AS month_key,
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
    FROM `drg`.`v_drg_mr_wide` mr
    LEFT JOIN `drg`.`t_drg_dept_dict` d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
    WHERE mr.`出院时间` REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$') fact
    WHERE dx_code IS NOT NULL
    GROUP BY dx_code, dx_name"""

# 单病种命中判据：`t_drg_single_disease.keywords` 是逗号分隔的多关键词，必须拆词逐词匹配。
# 整串当模式（LIKE '%' || keywords || '%'）时 `心肌梗死,STEMI` 这类目录项永远匹配不上，
# 该病种的全部病例都不进分母。本片段供**从病例出发**的查询用（国考 PF010 的 SUM(CASE WHEN …)，
# 外层病例表别名必须是 f）；单病种列表/详情（get_single_diseases / get_single_disease_detail）
# 是从目录出发 LEFT JOIN 病例，方向相反，用同规则的内联写法。三处拆词规则（逗号分隔 + TRIM +
# LIKE）必须同步改，否则口径再次分裂——这就是 QUOTA-033 的病灶。
_SD_HIT = """EXISTS (
            SELECT 1 FROM `drg`.`t_drg_single_disease` sd
            JOIN JSON_TABLE(
                CONCAT('["', REPLACE(sd.keywords, ',', '","'), '"]'),
                '$[*]' COLUMNS(kw VARCHAR(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')
            ) jt ON TRUE
            WHERE sd.is_deleted = 0 AND TRIM(sd.keywords) <> ''
              AND f.dx_name LIKE '%' || TRIM(jt.kw) || '%'
        )"""


def p90_sql(where: str = "") -> str:
    """P90 标量子查询：MySQL 无 PERCENTILE_CONT，按 PG 连续分位数定义取
    rn = 0.9*(n-1)+1 处相邻两名的均值。"""
    return ("(SELECT AVG(t.total_cost) FROM ("
            "SELECT total_cost, ROW_NUMBER() OVER (ORDER BY total_cost) AS rn, "
            f"COUNT(*) OVER () AS n FROM `drg`.`mv_medical_record_fact` WHERE total_cost IS NOT NULL{where}) t "
            "WHERE t.rn IN (FLOOR(0.9 * (t.n - 1) + 1), CEIL(0.9 * (t.n - 1) + 1)))")


# 病案首页（`drg`.`v_drg_mr_wide`，别名固定为 mr）的费用列是 VARCHAR 且大量留空，
# 以下四个片段统一"脏值置 NULL"的清洗与多分项求和口径，供费用控制与 HQMS 两张报表共用。
_MONEY_RE = "^[0-9]+(\\\\.[0-9]+)?$"

# 数值列清洗：非数字（空串/中文占位）置 NULL 后参与聚合
_mr_num = lambda col: (
    f"CASE WHEN mr.`{col}` REGEXP '{_MONEY_RE}' THEN mr.`{col}` ELSE NULL END"
)

# QUOTA-018 多分项费用求和：`AVG(a + b + c)` 只要有一项为空整行即 NULL。
# 病案首页的 14.中成药费/15.中草药费/23.手术用一次性材料费 大量留空，改前这些病例整体退出分子，
# avg_drug / avg_material / 药占比被系统性低估（缺的是"分项"而不是"整笔费用"）。
# 口径：行内只要有任一分项可解析，缺失分项按 0 计并让该行参与统计；全部分项都不可解析的行
# 视为"无该项数据"，不进均值分母（与 HQMS 报送一致）。
_mr_any = lambda cols: "(" + " OR ".join(
    f"mr.`{c}` REGEXP '{_MONEY_RE}'" for c in cols) + ")"
_mr_comp_sum = lambda cols: "(" + " + ".join(
    f"COALESCE({_mr_num(c)}, 0)" for c in cols) + ")"
_mr_avg = lambda cols: (
    f"AVG(CASE WHEN {_mr_any(cols)} THEN {_mr_comp_sum(cols)} END)"
)

# 分项列集：费用控制报表只用耗材两项，HQMS 单病种用药费三项 + 耗材两项。
# 两个报表共用同一份定义，避免"耗材口径在一边补了 23 列、另一边没补"。
_MATERIAL_COLS = ('22.治疗用一次性医用材料费', '23.手术用一次性医用材料费')
_DRUG_COLS = ('13.西药费', '14.中成药费', '15.中草药费')

# 国考分组原始计数：月度趋势与科室分布共用。$1 固定留给低风险关键词正则
# （两条查询都只传这一个实参，编号被引用两次属正常复用，不是 QUOTA-002 的共用缺陷）。
_GUOKAO_AGG_COLUMNS = f"""
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN f.has_surgery THEN 1 ELSE 0 END), 0) AS surgeries,
            COALESCE(SUM(CASE WHEN f.surgery_level = '4' THEN 1 ELSE 0 END), 0) AS level4,
            COALESCE(SUM(CASE WHEN f.day_surgery = '1' THEN 1 ELSE 0 END), 0) AS day_surgery,
            ROUND(AVG(f.los_days), 1) AS avg_los,
            COALESCE(SUM(CASE WHEN (EXISTS (
                SELECT 1 FROM `drg`.`t_drg_surgery_catalog` s
                WHERE s.procedure_name = f.surgery_name
                  AND s.is_minimally_invasive = 1 AND s.is_deleted = 0
            ) OR EXISTS (
                SELECT 1 FROM `drg`.`t_drg_surgery_catalog` s
                WHERE s.procedure_code = f.surgery_code
                  AND s.is_minimally_invasive = 1 AND s.is_deleted = 0
            )) THEN 1 ELSE 0 END), 0) AS minimal,
            COALESCE(SUM(CASE WHEN {low_risk_case_predicate('f')} THEN 1 ELSE 0 END), 0) AS low_risk_total,
            COALESCE(SUM(CASE WHEN f.is_death AND {low_risk_case_predicate('f')} THEN 1 ELSE 0 END), 0) AS low_risk_deaths,
            COALESCE(SUM(CASE WHEN {_SD_HIT} THEN 1 ELSE 0 END), 0) AS sd_total,
            COALESCE(SUM(CASE WHEN {_SD_HIT} AND f.is_death THEN 1 ELSE 0 END), 0) AS sd_deaths
"""

# ============================================================
# 排序/类型白名单（防注入；校验仍在服务层，映射表达式收口在本模块）
# ============================================================

# 病组列表排序字段白名单（防注入）
DISEASE_GROUP_SORTS = {"case_count", "avg_los", "avg_cost", "death_count"}
# 科室对比排序字段白名单
DEPT_STATS_SORTS = {
    "discharges", "surgeries", "surgery_rate", "level4_rate", "minimal_rate",
    "avg_los", "avg_cost", "deaths", "death_rate", "noncompliant_rate",
}
# 病案明细排序字段白名单
RECORDS_SORTS = {
    "discharge_date", "los_days", "total_cost", "self_pay",
    "case_count", "dept_name", "dx_name", "patient_no", "surgery_level",
}
# alert_type 白名单
ALERT_TYPE_WHITELIST = {"death", "noncompliant", "long_stay", "high_cost", "replan", "all"}

# 单病种列表排序字段白名单：值为可直接进 ORDER BY 的表达式，与 SELECT 别名同名；
# death_rate 用 death_count/case_count 原值排序，与接口返回的百分比口径单调等价
SINGLE_DISEASE_SORTS = {
    "case_count": "`case_count`",
    "avg_los": "`avg_los`",
    "avg_cost": "`avg_cost`",
    "death_rate": "(`death_count` / NULLIF(`case_count`, 0))",
}


# ============================================================
# 全院监测总览（get_overview / get_filters）
# ============================================================


def overview_where(
    month_start: Optional[str],
    month_end: Optional[str],
    dept_code: Optional[str],
) -> tuple[str, list[str]]:
    """总览/性别年龄共用过滤片段：参数化，编号随实参个数递增（跳过任一条件时不得空洞）。"""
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


def overview_sql(where: str) -> str:
    """全院监测总览：单次 CTE 聚合替代 5 次串行视图扫描。

    - CTE 过滤 + 转换一次完成（微创标记），后续聚合不再重复计算
    - 微创手术用 LEFT JOIN 替代 EXISTS 标量子查询
    - 4 种聚合（KPI / 月度 / 付费 / 入院）用 UNION ALL 一次返回（MySQL 无 GROUPING SETS）
    """
    # MySQL 无 GROUPING SETS/GROUPING()：4 种聚合各写一段 SELECT 再 UNION ALL，
    # gset 手工标来源（0=KPI 1=月度 2=付费方式 3=入院途径），未用到的维度补 NULL 对齐列
    measures = f"""
                COUNT(*) AS cnt,
                ROUND(AVG(los_days), 1) AS avg_los,
                ROUND(AVG(total_cost), 0) AS avg_cost,
                COALESCE(SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END), 0) AS surgeries,
                COALESCE(SUM(CASE WHEN surgery_level = '4' THEN 1 ELSE 0 END), 0) AS level4,
                COALESCE(SUM(CASE WHEN m.is_minimal > 0 THEN 1 ELSE 0 END), 0) AS minimal,
                COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS deaths,
                COALESCE(SUM(CASE WHEN is_noncompliant THEN 1 ELSE 0 END), 0) AS noncompliant,
                COALESCE(SUM(CASE WHEN {low_risk_case_predicate('f')} THEN 1 ELSE 0 END), 0) AS low_risk_total,
                COALESCE(SUM(CASE WHEN is_death AND {low_risk_case_predicate('f')} THEN 1 ELSE 0 END), 0) AS low_risk_deaths
            FROM filtered f
            LEFT JOIN mvi m ON m.id = f.id"""
    dims = ("month_key", "pay_way", "admission_way")
    parts = []
    for gset, dim in enumerate(("", *dims)):
        cols = ", ".join(d if d == dim else f"CAST(NULL AS CHAR) AS {d}" for d in dims)
        group = f" GROUP BY {dim}" if dim else ""
        parts.append(f"SELECT {gset} AS gset, {cols},{measures}{group}")
    union_sql = " UNION ALL ".join(parts)
    return f"""
        WITH filtered AS (
            SELECT id, month_key, pay_way, admission_way, gender, age,
                   los_days, total_cost, has_surgery, surgery_level,
                   is_death, is_noncompliant, dx_name,
                   surgery_name, surgery_code
            FROM `drg`.`mv_medical_record_fact` f
            WHERE 1 = 1 {where}
        ),
        mvi AS (
            SELECT f.id,
                   MAX(CASE WHEN EXISTS (
                       SELECT 1 FROM `drg`.`t_drg_surgery_catalog` s
                       WHERE s.procedure_name = f.surgery_name
                         AND s.is_minimally_invasive = 1 AND s.is_deleted = 0
                   ) OR EXISTS (
                       SELECT 1 FROM `drg`.`t_drg_surgery_catalog` s
                       WHERE s.procedure_code = f.surgery_code
                         AND s.is_minimally_invasive = 1 AND s.is_deleted = 0
                   ) THEN 1 ELSE 0 END) AS is_minimal
            FROM filtered f
            GROUP BY f.id
        )
        {union_sql}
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
            FROM `drg`.`mv_medical_record_fact`
            WHERE 1 = 1 {where}
        ) a
        WHERE a.age_num IS NOT NULL
        GROUP BY 1, 2
        ORDER BY cnt DESC, 1
        """


def filters_where(month_start: Optional[str], month_end: Optional[str]) -> tuple[str, list[str]]:
    """筛选字典过滤片段（与总览同参形式，编号随实参个数递增）。"""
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
        FROM `drg`.`mv_medical_record_fact` f
        JOIN `drg`.`t_drg_dept_dict` d ON d.dept_code = f.dept_code AND d.is_deleted = 0
        WHERE 1 = 1 {where}
        GROUP BY d.dept_code, d.dept_name
        ORDER BY discharges DESC
        """


def filters_month_sql(where: str) -> str:
    """筛选字典：月份列表。"""
    return f"""
        SELECT DISTINCT month_key FROM `drg`.`mv_medical_record_fact`
        WHERE 1 = 1 {where}
        ORDER BY month_key
        """


# =====================================================
# DRG 病组分析 + 科室分析（get_disease_groups / get_dept_stats）
# =====================================================


def disease_groups_where(
    month_key: Optional[str],
    dept_code: Optional[str],
    keyword: Optional[str],
) -> tuple[str, list[str]]:
    """病组列表过滤片段（与 DISEASE_GROUP_STATS 同口径聚合的条件）。"""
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


def disease_groups_total_sql(where: str) -> str:
    """病组总数（子查询去重统计）。"""
    return f"""
        SELECT COUNT(*) FROM (
            SELECT 1 FROM `drg`.`mv_medical_record_fact` f
            WHERE f.dx_code IS NOT NULL AND f.dx_name IS NOT NULL AND f.dx_name <> '-'
            {where}
            GROUP BY f.dx_code, f.dx_name
        ) t
        """


def disease_groups_list_sql(where: str, n_args: int, sort_col: str, order_dir: str) -> str:
    """病组分页列表（sort_col 经服务层白名单校验后传入）。"""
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
        FROM `drg`.`mv_medical_record_fact` f
        WHERE f.dx_code IS NOT NULL AND f.dx_name IS NOT NULL AND f.dx_name <> '-'
        {where}
        GROUP BY f.dx_code, f.dx_name
        ORDER BY {sort_col} {order_dir}, f.dx_name
        LIMIT ${n_args + 1} OFFSET ${n_args + 2}
        """


def dept_stats_where(month_key: Optional[str]) -> tuple[str, list[str]]:
    """科室对比过滤片段。"""
    where = ""
    args: list[str] = []
    if month_key:
        where += f" AND month_key = ${len(args) + 1}"
        args.append(month_key)
    return where, args


def dept_stats_sql(where: str) -> str:
    """科室对比主查询：DEPT_MONTHLY_STATS 按科室聚合（住院日/费用按出院量加权平均）。"""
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
        FROM (
SELECT dept_code, dept_name, month_key,
           COUNT(*) AS discharges,
           COALESCE(SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END), 0) AS surgeries,
           COALESCE(SUM(CASE WHEN surgery_level = '4' THEN 1 ELSE 0 END), 0) AS level4_surgeries,
           ROUND(AVG(los_days), 1) AS avg_los,
           ROUND(AVG(total_cost), 0) AS avg_cost,
           COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS deaths,
           COALESCE(SUM(CASE WHEN is_noncompliant THEN 1 ELSE 0 END), 0) AS noncompliant
    FROM (
    SELECT mr.id,
           mr.`出院科别` AS dept_code,
           COALESCE(d.dept_name, ('科室' || mr.`出院科别`)) AS dept_name,
           STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d') AS discharge_date,
           DATE_FORMAT(STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d'),'%Y-%m') AS month_key,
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
    FROM `drg`.`v_drg_mr_wide` mr
    LEFT JOIN `drg`.`t_drg_dept_dict` d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
    WHERE mr.`出院时间` REGEXP '^[0-9]{{4}}/[0-9]{{1,2}}/[0-9]{{1,2}}$') fact
    GROUP BY dept_code, dept_name, month_key
) dept_stats
        WHERE 1 = 1 {where}
        GROUP BY dept_code, dept_name
        """


def dept_stats_mvi_query(month_key: Optional[str]) -> tuple[str, list[str]]:
    """微创手术数过滤片段（按科室单独统计，防目录一名多码 JOIN 行膨胀）。"""
    mvi_where = ""
    if month_key:
        mvi_where = " AND f.month_key = $1"
        mvi_args: list[str] = [month_key]
    else:
        mvi_args = []
    return mvi_where, mvi_args


def dept_stats_mvi_sql(mvi_where: str) -> str:
    """微创手术数（按科室）——用 EXISTS 标量子查询：直接 JOIN 会让 COUNT(*) 翻倍。"""
    return f"""
        SELECT f.dept_code, COUNT(*) AS minimal
        FROM `drg`.`mv_medical_record_fact` f
        WHERE (EXISTS (
            SELECT 1 FROM `drg`.`t_drg_surgery_catalog` s
            WHERE s.procedure_name = f.surgery_name
              AND s.is_minimally_invasive = 1 AND s.is_deleted = 0
        ) OR EXISTS (
            SELECT 1 FROM `drg`.`t_drg_surgery_catalog` s
            WHERE s.procedure_code = f.surgery_code
              AND s.is_minimally_invasive = 1 AND s.is_deleted = 0
        )){mvi_where}
        GROUP BY f.dept_code
        """


# =====================================================
# 国考指标监测（get_guokao / get_guokao_detail）
# =====================================================


def guokao_defs_sql() -> str:
    """国考指标定义全集。"""
    return """
        SELECT indicator_code, indicator_name, indicator_type,
               is_national, unit, formula, data_source, notes,
               orientation, sort_order
        FROM `drg`.`t_drg_perf_ind`
        WHERE is_deleted = 0
        ORDER BY sort_order
        """


def guokao_def_by_code_sql() -> str:
    """按编码取国考指标定义。"""
    return """
        SELECT indicator_code, indicator_name, indicator_type,
               is_national, unit, formula, data_source, notes,
               orientation, sort_order
        FROM `drg`.`t_drg_perf_ind`
        WHERE indicator_code = $1 AND is_deleted = 0
        """


def guokao_where(month_key: Optional[str]) -> tuple[str, list[str]]:
    """国考 KPI 过滤片段（$1 固定给 month_key）。"""
    where = ""
    args: list[str] = []
    if month_key:
        where = " AND month_key = $1"
        args.append(month_key)
    return where, args


def guokao_kpi_sql(where: str) -> str:
    """国考基础 KPI。"""
    return f"""
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END), 0) AS surgeries,
            COALESCE(SUM(CASE WHEN surgery_level = '4' THEN 1 ELSE 0 END), 0) AS level4,
            COALESCE(SUM(CASE WHEN day_surgery = '1' THEN 1 ELSE 0 END), 0) AS day_surgery,
            ROUND(AVG(los_days), 1) AS avg_los
        FROM `drg`.`mv_medical_record_fact` f
        WHERE 1=1 {where}
        """


def guokao_mvi_sql(where: str) -> str:
    """国考微创手术数（使用 EXISTS 避免行膨胀）。"""
    return f"""
        SELECT COUNT(*) AS minimal
        FROM `drg`.`mv_medical_record_fact` f
        WHERE 1=1 {where}
          AND (EXISTS (
            SELECT 1 FROM `drg`.`t_drg_surgery_catalog` s
            WHERE s.procedure_name = f.surgery_name
              AND s.is_minimally_invasive = 1 AND s.is_deleted = 0
          ) OR EXISTS (
            SELECT 1 FROM `drg`.`t_drg_surgery_catalog` s
            WHERE s.procedure_code = f.surgery_code
              AND s.is_minimally_invasive = 1 AND s.is_deleted = 0
          ))
        """


def guokao_low_risk_query(where: str, args: list[str]) -> tuple[str, list[Any]]:
    """低风险死亡率计数（risk_level=1 病组口径，与 bern-drg 质量报表一致）。"""
    sql = f"""
        SELECT
            COALESCE(SUM(CASE WHEN {low_risk_case_predicate('f')} THEN 1 ELSE 0 END), 0) AS low_risk_total,
            COALESCE(SUM(CASE WHEN f.is_death AND {low_risk_case_predicate('f')} THEN 1 ELSE 0 END), 0) AS low_risk_deaths
        FROM `drg`.`mv_medical_record_fact` f
        WHERE 1=1 {where}
        """
    return sql, list(args)


def guokao_single_disease_sql(where: str) -> str:
    """国考单病种质控（近似：命中单病种目录的病例）。"""
    return f"""
        SELECT
            COUNT(*) AS total_sd,
            COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS sd_deaths
        FROM `drg`.`mv_medical_record_fact` f
        WHERE 1=1 {where}
          AND {_SD_HIT}
        """


def guokao_monthly_agg_sql() -> str:
    """国考指标月度趋势（月度趋势与科室分布共用 _GUOKAO_AGG_COLUMNS）。"""
    return f"""
            SELECT month_key AS grp, {_GUOKAO_AGG_COLUMNS}
            FROM `drg`.`mv_medical_record_fact` f
            GROUP BY month_key
            ORDER BY month_key
            """


def guokao_dept_agg_sql() -> str:
    """国考指标科室分布。"""
    return f"""
            SELECT dept_code AS grp_code, dept_name AS grp_name, {_GUOKAO_AGG_COLUMNS}
            FROM `drg`.`mv_medical_record_fact` f
            GROUP BY dept_code, dept_name
            """


# =====================================================
# 病案明细查询（get_records）
# =====================================================


def records_where(
    month_key: Optional[str],
    dept_code: Optional[str],
    keyword: Optional[str],
    has_surgery: Optional[int],
    surgery_level: Optional[str],
    discharge_way: Optional[str],
    min_los: Optional[float],
    max_los: Optional[float],
    min_cost: Optional[float],
    max_cost: Optional[float],
) -> tuple[str, list[Any], int]:
    """病案明细过滤片段：返回 (where, args, 下一个可用占位符编号)。

    - 多关键词（逗号分隔）= 任一命中：括号包住 OR，每个词一个独立占位符
    - surgery_level 条件下推 SQL（P1-1：原"分页后 Python 过滤"致翻页漏数/total 跳变）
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
    if surgery_level:
        # P1-1：手术级别条件下推 SQL（原"分页后 Python 过滤"致翻页漏数/total 跳变）
        where += f" AND surgery_level = ${idx}"
        args.append(str(surgery_level))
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
    return where, args, idx


def records_count_sql(where: str) -> str:
    """病案明细总数。"""
    return f"SELECT COUNT(*) FROM `drg`.`mv_medical_record_fact` WHERE 1=1 {where}"


def records_list_sql(where: str, idx: int, sort_col: str, order_dir: str) -> str:
    """病案明细分页列表（sort_col 经服务层白名单校验后传入）。"""
    return f"""
        SELECT id, id AS patient_no, dept_name, dx_code, dx_name,
               surgery_name, surgery_level, los_days, total_cost, self_pay,
               discharge_way, discharge_date, gender, age, pay_way, admission_way,
               record_quality
        FROM `drg`.`mv_medical_record_fact`
        WHERE 1=1 {where}
        ORDER BY {sort_col} {order_dir}, id {order_dir}
        LIMIT ${idx} OFFSET ${idx + 1}
        """


# =====================================================
# 医疗质量监测（get_quality_summary / get_quality_alerts / get_quality_trends）
# =====================================================


def quality_summary_where(month_key: Optional[str], dept_code: Optional[str]) -> tuple[str, list[str]]:
    """质量汇总过滤片段。"""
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
    """医疗质量KPI汇总（使用子查询获取 P90，避免参数占位符冲突）。

    QUOTA-026：阈值随聚合一起返回，无费用数据时如实给出 null（占位死值缺陷修复）。
    """
    return f"""
        SELECT
            COUNT(*) AS total_cases,
            COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS death_count,
            COALESCE(SUM(CASE WHEN is_noncompliant THEN 1 ELSE 0 END), 0) AS noncompliant_count,
            COALESCE(SUM(CASE WHEN los_days >= 60 THEN 1 ELSE 0 END), 0) AS long_stay_count,
            COALESCE(SUM(CASE WHEN total_cost > {p90_sql(where)} THEN 1 ELSE 0 END), 0) AS high_cost_count,
            {p90_sql(where)} AS p90_threshold,
            COALESCE(SUM(CASE WHEN is_death OR is_noncompliant THEN 1 ELSE 0 END), 0) AS replan_count,
            COALESCE(SUM(CASE WHEN record_quality = '甲' THEN 1 ELSE 0 END), 0) AS quality_jia,
            COALESCE(SUM(CASE WHEN record_quality = '乙' THEN 1 ELSE 0 END), 0) AS quality_yi,
            COALESCE(SUM(CASE WHEN record_quality = '丙' THEN 1 ELSE 0 END), 0) AS quality_bing,
            COALESCE(SUM(CASE WHEN record_quality IS NULL OR record_quality = '' THEN 1 ELSE 0 END), 0) AS quality_unrated
        FROM `drg`.`mv_medical_record_fact`
        WHERE 1=1 {where}
        """


def alerts_base_where(
    month_key: Optional[str],
    dept_code: Optional[str],
    keyword: Optional[str],
) -> tuple[list[str], list[Any], int]:
    """异常病例基础条件：返回 (where_clauses, args, 下一个可用占位符编号)。"""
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
    return where_clauses, args, idx


def alerts_p90_scope(where_clauses: list[str]) -> str:
    """P90 子查询的过滤片段：与 where_clauses 同源，但取 " AND …" 前缀形式
    （p90_sql 直接接在 "WHERE total_cost IS NOT NULL" 之后），并复用同一批实参，
    两侧口径天然一致。"""
    return "".join(f" AND {c}" for c in where_clauses[1:])


def alerts_where(where_clauses: list[str]) -> str:
    """where_clauses → 单条 WHERE 文本。"""
    return " AND ".join(where_clauses)


def alerts_p90_sql(p90_scope: str) -> str:
    """P90 阈值查询（QUOTA-009：按同一过滤范围计算，与汇总口径一致）。"""
    return f"SELECT {p90_sql(p90_scope)} AS p90"


def alert_predicate_clause(
    alert_type: str, idx: int, p90_threshold: Optional[float],
) -> tuple[Optional[str], list[Any], int]:
    """alert_type 判据下推片段（QUOTA-009：total 与 items 共用同一谓词集）。

    返回 (待追加的 clause 或 None 表示不追加, 追加参数, 新占位符编号)。
    QUOTA-026：空集（total_cost 全为 NULL）时 P90 为 NULL，高额口径无定义 →
    显式空集，不把 "total_cost > NULL" 的三值逻辑留给调用方猜。
    """
    if alert_type == "high_cost":
        if p90_threshold is None:
            return "0 = 1", [], idx
        return f"total_cost > ${idx}", [p90_threshold], idx + 1
    if alert_type == "death":
        return "is_death", [], idx
    if alert_type == "noncompliant":
        return "is_noncompliant", [], idx
    if alert_type == "long_stay":
        return "los_days >= 60", [], idx
    if alert_type == "replan":
        return "(is_death OR is_noncompliant)", [], idx
    return None, [], idx  # all


def alerts_count_sql(where: str) -> str:
    """异常病例总数。"""
    return f"SELECT COUNT(*) AS cnt FROM `drg`.`mv_medical_record_fact` WHERE {where}"


def alerts_list_sql(where: str, idx: int) -> str:
    """异常病例分页列表。"""
    return f"""
        SELECT id, id AS patient_no, dept_name, dx_name, los_days, total_cost,
               discharge_way, discharge_date, gender, age,
               is_death, is_noncompliant
        FROM `drg`.`mv_medical_record_fact`
        WHERE {where}
        ORDER BY discharge_date DESC
        LIMIT ${idx} OFFSET ${idx + 1}
        """


def p90_scalar_sql() -> str:
    """全局 P90 阈值标量查询（质量趋势用：先一次性算出，避免每行重跑子查询）。"""
    return f"SELECT {p90_sql()} AS p90"


def quality_trends_sql() -> str:
    """质量趋势按月聚合。

    QUOTA-026：P90 为 NULL（无费用数据）时显式加 `$1 IS NOT NULL` 守卫，
    不渲染成 `total_cost > NULL` 的三值逻辑静默计 0。
    """
    return """
        SELECT month_key,
               COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS deaths,
               COALESCE(SUM(CASE WHEN is_noncompliant THEN 1 ELSE 0 END), 0) AS noncompliant,
               COALESCE(SUM(CASE WHEN los_days >= 60 THEN 1 ELSE 0 END), 0) AS long_stay,
               COALESCE(SUM(CASE WHEN $1 IS NOT NULL AND total_cost IS NOT NULL AND total_cost > $1
                                 THEN 1 ELSE 0 END), 0) AS high_cost,
               COALESCE(SUM(CASE WHEN is_death OR is_noncompliant THEN 1 ELSE 0 END), 0) AS replan
        FROM `drg`.`mv_medical_record_fact`
        GROUP BY month_key
        ORDER BY month_key DESC
        LIMIT $2
        """


# =====================================================
# 单病种质量监测（get_single_diseases / get_single_disease_detail）
# =====================================================


def single_diseases_base_where(
    system_name: Optional[str],
    keyword: Optional[str],
) -> tuple[list[str], list[Any], int]:
    """单病种列表基础条件（目录口径）：返回 (where_clauses, args, 下一个可用占位符编号)。"""
    where_clauses = ["sd.is_deleted = 0"]
    args: list[Any] = []
    idx = 1

    if system_name:
        where_clauses.append(f"sd.system_name = ${idx}")
        args.append(system_name)
        idx += 1

    if keyword:
        terms = [t.strip() for t in keyword.split(",") if t.strip()]
        if terms:
            # 一个词一个占位符，病种名与目录关键词任一命中即可（前端搜索框提示"诊断名称"）
            where_clauses.append(
                "(" + " OR ".join(
                    f"(sd.disease_name LIKE ${idx + i} OR sd.keywords LIKE ${idx + i})"
                    for i in range(len(terms))
                ) + ")"
            )
            args.extend(f"%{t}%" for t in terms)
            idx += len(terms)
    return where_clauses, args, idx


def single_diseases_having(only_with_cases: bool) -> str:
    """HAVING 片段：keyword 与"仅显示有病例"都下推，避免 total 与页内容错位。"""
    return "HAVING case_count > 0" if only_with_cases else ""


def single_diseases_agg_sql(where_clauses: list[str], having: str) -> str:
    """单病种列表聚合主体（total 与分页读同一条 SQL）。

    先按 dx_name 汇总病案（约 4000 组）再与病种关键词 LIKE，
    避免 40 个病种 × 5.8 万病案逐对解析 JSON_TABLE（12.5s → 0.9s）。
    """
    return f"""
        SELECT disease_code, disease_name, system_name,
               SUM(cnt) AS case_count,
               ROUND(SUM(los_sum) / NULLIF(SUM(los_cnt), 0), 1) AS avg_los,
               ROUND(SUM(cost_sum) / NULLIF(SUM(cost_cnt), 0), 0) AS avg_cost,
               SUM(death_cnt) AS death_count
        FROM (
            -- 先按 dx_name 汇总病案（约 4000 组）再与病种关键词 LIKE，
            -- 避免 40 个病种 × 5.8 万病案逐对解析 JSON_TABLE（12.5s → 0.9s）
            SELECT DISTINCT sd.disease_code, sd.disease_name, sd.system_name,
                   dx.dx_name, dx.cnt, dx.los_cnt, dx.los_sum,
                   dx.cost_cnt, dx.cost_sum, dx.death_cnt
            FROM `drg`.`t_drg_single_disease` sd,
            JSON_TABLE(
                CONCAT('["', REPLACE(sd.keywords, ',', '","'), '"]'),
                '$[*]' COLUMNS(kw VARCHAR(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')
            ) AS jt
            JOIN (
                SELECT dx_name,
                       COUNT(*) AS cnt,
                       COUNT(los_days) AS los_cnt, SUM(los_days) AS los_sum,
                       COUNT(total_cost) AS cost_cnt, SUM(total_cost) AS cost_sum,
                       SUM(CASE WHEN is_death THEN 1 ELSE 0 END) AS death_cnt
                FROM `drg`.`mv_medical_record_fact`
                WHERE dx_name IS NOT NULL
                GROUP BY dx_name
            ) dx ON dx.dx_name LIKE CONCAT('%', TRIM(jt.kw), '%')
            WHERE {' AND '.join(where_clauses)}
        ) m
        GROUP BY disease_code, disease_name, system_name
        {having}
    """


def single_diseases_count_sql(agg_sql: str) -> str:
    """单病种总数（与分页同一条聚合 SQL）。"""
    return f"SELECT COUNT(*) AS cnt FROM ({agg_sql}) q"


def single_diseases_page_sql(agg_sql: str, sort_expr: str, order_dir: str, idx: int) -> str:
    """单病种分页（sort_expr 经服务层白名单映射后传入）。"""
    return f"{agg_sql} ORDER BY {sort_expr} {order_dir}, disease_code" \
           f" LIMIT ${idx} OFFSET ${idx + 1}"


def single_disease_systems_sql() -> str:
    """系统分类统计：目录口径，不随 keyword 变（页签计数用于导航而非结果集）。"""
    return "SELECT system_name, COUNT(*) AS cnt FROM `drg`.`t_drg_single_disease` " \
           "WHERE is_deleted = 0 GROUP BY system_name ORDER BY cnt DESC"


def single_disease_by_code_sql() -> str:
    """单病种目录按编码取详情。"""
    return "SELECT disease_code, disease_name, system_name, keywords FROM `drg`.`t_drg_single_disease` WHERE disease_code = $1 AND is_deleted = 0"


def _sd_keywords_hit_sql() -> str:
    """按目录 keywords（$1，逗号分隔多关键词）命中病例的 EXISTS 片段。"""
    return """EXISTS (
            SELECT 1 FROM JSON_TABLE(
                CONCAT('["', REPLACE($1, ',', '","'), '"]'),
                '$[*]' COLUMNS(kw VARCHAR(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')
            ) AS jt
            WHERE f.dx_name LIKE '%' || TRIM(jt.kw) || '%'
        )"""


def single_disease_monthly_sql() -> str:
    """单病种月度趋势。"""
    return f"""
        SELECT f.month_key, COUNT(*) AS case_count,
               ROUND(AVG(f.los_days), 1) AS avg_los,
               ROUND(AVG(f.total_cost), 0) AS avg_cost,
               COALESCE(SUM(CASE WHEN f.is_death THEN 1 ELSE 0 END), 0) AS death_count
        FROM `drg`.`mv_medical_record_fact` f
        WHERE {_sd_keywords_hit_sql()}
        GROUP BY f.month_key
        ORDER BY f.month_key
        """


def single_disease_dept_sql() -> str:
    """单病种科室分布（Top 10）。"""
    return f"""
        SELECT dept_code, dept_name, COUNT(*) AS case_count
        FROM `drg`.`mv_medical_record_fact` f
        WHERE {_sd_keywords_hit_sql()}
        GROUP BY dept_code, dept_name
        ORDER BY case_count DESC
        LIMIT 10
        """


def single_disease_top_sql() -> str:
    """单病种最新病例 Top 20。"""
    return f"""
        SELECT id, dept_name, los_days, total_cost, is_death
        FROM `drg`.`mv_medical_record_fact` f
        WHERE {_sd_keywords_hit_sql()}
        ORDER BY discharge_date DESC
        LIMIT 20
        """


# =====================================================
# 病案明细查询 v2（get_medical_records / export_medical_records）
# =====================================================


def medical_records_sort_col(sort: str) -> str:
    """病案明细排序列（白名单校验，未命中回退 discharge_date）。"""
    sort_whitelist = {"discharge_date", "los_days", "total_cost", "id"}
    return sort if sort in sort_whitelist else "discharge_date"


def medical_records_where_clauses(
    month_key: Optional[str],
    dept_code: Optional[str],
    keyword: Optional[str],
    has_surgery: Optional[int],
    discharge_way: Optional[str],
    min_los: Optional[float],
    max_los: Optional[float],
    min_cost: Optional[float],
    max_cost: Optional[float],
) -> tuple[list[str], list[Any], int]:
    """病案明细 v2 基础条件：返回 (where_clauses, args, 下一个可用占位符编号)。"""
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
    return where_clauses, args, idx


def medical_records_join_where(where_clauses: list[str]) -> str:
    """where_clauses → 单条 WHERE 文本。"""
    return " AND ".join(where_clauses)


def medical_records_count_sql(where: str) -> str:
    """病案明细 v2 总数。"""
    return f"SELECT COUNT(*) AS cnt FROM `drg`.`mv_medical_record_fact` WHERE {where}"


def medical_records_list_sql(where: str, idx: int, sort_col: str, order_dir: str) -> str:
    """病案明细 v2 分页列表（P1-5 导出依赖此处 ORDER BY 附加 id 决定序稳定翻页）。"""
    return f"""
        SELECT id, id AS patient_no, dept_name, dx_code, dx_name,
               surgery_name, surgery_level, los_days, total_cost, self_pay,
               discharge_way, discharge_date, gender, age, pay_way, admission_way, record_quality
        FROM `drg`.`mv_medical_record_fact`
        WHERE {where}
        ORDER BY {sort_col} {order_dir}, id {order_dir}
        LIMIT ${idx} OFFSET ${idx + 1}
        """


# ============================================================
# 医务监管指标报表（_calc_period_stats：费用控制 / 医疗服务共用）
# ============================================================


def period_stats_where(month_key: Optional[str]) -> tuple[str, list]:
    """报表期间过滤片段（v_drg_mr_wide 出院时间 → 月份）。"""
    where = ""
    args: list = []
    if month_key:
        where = " AND DATE_FORMAT(STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d'),'%Y-%m') = $1"
        args.append(month_key)
    return where, args


def period_stats_base_sql(where: str) -> str:
    """基础统计 + 费用指标（从 v_drg_mr_wide 兼容视图查询）。

    QUOTA-018：avg_material_cost 是"治疗用 + 手术用"两项之和，改前写成 AVG(a + b)，
    23 列留空的病例整行退出均值（与 HQMS 同一处缺陷）；改用共用的 _mr_avg 逐项兜底。
    """
    return f"""
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN COALESCE(mr.`主要手术操作级别`, '-') <> '-' THEN 1 ELSE 0 END), 0) AS surgeries,
            COALESCE(SUM(CASE WHEN NULLIF(mr.`主要手术操作级别`, '-') = '4' THEN 1 ELSE 0 END), 0) AS level4,
            ROUND(AVG({_mr_num('住院总费用')}), 2) AS avg_cost,
            ROUND(AVG({_mr_num('13.西药费')}), 2) AS avg_drug_cost,
            ROUND({_mr_avg(_MATERIAL_COLS)}, 2) AS avg_material_cost,
            ROUND(AVG({_mr_num('10.手术治疗费')}), 2) AS avg_surgery_cost,
            ROUND(AVG({_mr_num('23.手术用一次性医用材料费')}), 2) AS avg_surgery_material_cost
        FROM `drg`.`v_drg_mr_wide` mr
        WHERE mr.`出院时间` REGEXP '^[0-9]{{4}}/[0-9]{{1,2}}/[0-9]{{1,2}}$'{where}
    """


def period_stats_mvi_query(month_key: Optional[str]) -> tuple[str, list]:
    """报表微创手术数过滤片段。"""
    mvi_where = ""
    mvi_args: list = []
    if month_key:
        mvi_where = " AND DATE_FORMAT(STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d'),'%Y-%m') = $1"
        mvi_args.append(month_key)
    return mvi_where, mvi_args


def period_stats_mvi_sql(mvi_where: str) -> str:
    """报表微创手术数（使用 EXISTS 避免行膨胀）。"""
    return f"""
        SELECT COUNT(*) AS cnt
        FROM `drg`.`v_drg_mr_wide` mr
        WHERE mr.`出院时间` REGEXP '^[0-9]{{4}}/[0-9]{{1,2}}/[0-9]{{1,2}}$'{mvi_where}
          AND (EXISTS (
            SELECT 1 FROM `drg`.`t_drg_surgery_catalog` s
            WHERE s.procedure_name = mr.`主要手术操作名称`
              AND s.is_minimally_invasive = 1 AND s.is_deleted = 0
          ) OR EXISTS (
            SELECT 1 FROM `drg`.`t_drg_surgery_catalog` s
            WHERE s.procedure_code = mr.`主要手术操作编码`
              AND s.is_minimally_invasive = 1 AND s.is_deleted = 0
          ))
    """


# ============================================================
# HQMS 单病种质量报表（规则表 drg.t_drg_hqms_single_disease）
# ============================================================


def hqms_where(month_key: Optional[str]) -> tuple[str, list]:
    """HQMS 报表期间过滤片段。"""
    where = ""
    args: list = []
    if month_key:
        where = " AND DATE_FORMAT(STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d'),'%Y-%m') = $1"
        args.append(month_key)
    return where, args


def hqms_rules_cte() -> str:
    """HQMS 单病种规则 CTE（与 HQMS 目录 seed 数据配套）。"""
    return """
        SELECT disease_code, disease_name, 'HQMS' AS system_name,
               icd_dx, icd_oper, exclude_dx, age_from, age_to
        FROM drg.t_drg_hqms_single_disease WHERE is_deleted = 0
          AND (icd_dx IS NOT NULL OR icd_oper IS NOT NULL)
    """


def hqms_report_sql(where: str) -> str:
    """HQMS 单病种质量报表主查询：ICD 编码前缀精确匹配 + 年龄区间约束。

    匹配规则：
    - icd_dx 非空：出院主要诊断编码 LIKE '前缀%'
    - icd_oper 非空：主要手术操作编码 LIKE '前缀%'
    - exclude_dx 非空：出院主要诊断编码 NOT LIKE '排除前缀%'
    - age_from/age_to：年龄（岁）区间约束
    """
    rules_cte = hqms_rules_cte()
    return f"""
        WITH rules AS ({rules_cte}),
        matched AS (
            SELECT mr.id AS mr_id, r.disease_code
            FROM `drg`.`v_drg_mr_wide` mr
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
               COALESCE(SUM(CASE WHEN {_mr_num('其中：抗菌药物费')} > 0 THEN 1 ELSE 0 END), 0) AS antibiotic_used,
               ROUND(AVG({_mr_num('实际住院（天）')}), 2) AS avg_los,
               ROUND(AVG({_mr_num('住院总费用')}), 2) AS avg_cost,
               ROUND({_mr_avg(_DRUG_COLS)}, 2) AS avg_drug,
               ROUND({_mr_avg(_MATERIAL_COLS)}, 2) AS avg_material,
               ROUND(SUM({_mr_comp_sum(_DRUG_COLS)})
                     / NULLIF(SUM({_mr_num('住院总费用')}), 0) * 100, 2) AS drug_ratio,
               ROUND(SUM({_mr_comp_sum(_MATERIAL_COLS)})
                     / NULLIF(SUM({_mr_num('住院总费用')}), 0) * 100, 2) AS material_ratio
        FROM matched m
        JOIN `drg`.`v_drg_mr_wide` mr ON mr.id = m.mr_id
        JOIN rules r ON r.disease_code = m.disease_code
        GROUP BY r.disease_code, r.disease_name, r.system_name
        ORDER BY total DESC
    """
