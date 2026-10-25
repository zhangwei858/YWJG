"""运营决策中心服务：全院监测总览、筛选字典。

设计稿 task-009 §C 后端 API。
全部 SQL 原生参数化；金额/比例统一 round 到 2 位小数；数值脏数据在视图中已置 NULL。
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Optional

from ..database import db

logger = logging.getLogger(__name__)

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


# 医疗付费方式编码 → 名称
PAY_WAY_MAP = {
    "1": "城镇职工",
    "2": "城镇居民",
    "3": "新农合",
    "4": "贫困救助",
    "5": "商业保险",
    "6": "全公费",
    "7": "全自费",
    "8": "其他",
    "9": "其他社会保险",
}

# 入院途径编码 → 名称
ADMISSION_WAY_MAP = {
    "1": "急诊",
    "2": "门诊",
    "3": "其他机构转入",
    "9": "其他",
}

# 低风险(近似)死亡率口径：按低风险病种关键词近似匹配
# （本期无独立低风险病种字典，第5期可接入官方低风险病种清单精化）
LOW_RISK_KEYWORDS = "阑尾炎|剖宫产|正常分娩|白内障|疝|鞘膜积液|包皮环切|扁桃体"

# 单病种命中判据：`t_drg_single_disease.keywords` 是逗号分隔的多关键词，必须拆词逐词匹配。
# 整串当模式（LIKE '%' || keywords || '%'）时 `心肌梗死,STEMI` 这类目录项永远匹配不上，
# 该病种的全部病例都不进分母。本片段供**从病例出发**的查询用（国考 PF010 的 SUM(CASE WHEN …)，
# 外层病例表别名必须是 f）；单病种列表/详情（`get_single_diseases` / `get_single_disease_detail`）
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


def _p90_sql(where: str = "") -> str:
    """P90 标量子查询：MySQL 无 PERCENTILE_CONT，按 PG 连续分位数定义取
    rn = 0.9*(n-1)+1 处相邻两名的均值。"""
    return ("(SELECT AVG(t.total_cost) FROM ("
            "SELECT total_cost, ROW_NUMBER() OVER (ORDER BY total_cost) AS rn, "
            f"COUNT(*) OVER () AS n FROM `drg`.`medical_record_fact` WHERE total_cost IS NOT NULL{where}) t "
            "WHERE t.rn IN (FLOOR(0.9 * (t.n - 1) + 1), CEIL(0.9 * (t.n - 1) + 1)))")


def _pct(numerator: Any, denominator: Any) -> float:
    """比例计算：分母为 0 时返回 0，结果 round 2 位小数。"""
    try:
        n, d = float(numerator), float(denominator)
    except (TypeError, ValueError):
        return 0.0
    return round(n / d * 100, 2) if d else 0.0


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


def _build_filters(
    month_start: Optional[str],
    month_end: Optional[str],
    dept_code: Optional[str],
    start_index: int = 1,
) -> tuple[str, list[str]]:
    """构造 WHERE 片段与参数列表（参数化防注入）。

    start_index: 占位符起始编号，避免与查询中已用的 $1 等冲突。
    """
    where = ""
    args: list[str] = []
    idx = start_index
    if month_start:
        where += f" AND month_key >= ${idx}"
        idx += 1
        args.append(month_start)
    if month_end:
        where += f" AND month_key <= ${idx}"
        idx += 1
        args.append(month_end)
    if dept_code:
        where += f" AND dept_code = ${idx}"
        args.append(dept_code)
    return where, args


async def get_overview(
    month_start: Optional[str] = None,
    month_end: Optional[str] = None,
    dept_code: Optional[str] = None,
) -> dict:
    """全院监测总览：KPI + 月度趋势 + 付费方式 + 入院途径 + 性别年龄。

    性能优化：用单次 CTE 聚合替代原来 5 次串行视图扫描。
    - CTE 过滤 + 转换一次完成（age::NUMERIC、微创标记），后续聚合不再重复计算
    - 微创手术用 LEFT JOIN 替代 EXISTS 标量子查询
    - 4 种聚合（KPI / 月度 / 付费 / 入院）用 UNION ALL 一次返回（MySQL 无 GROUPING SETS）
    - 性别年龄用独立轻量查询（数据量小，避免主查询复杂化）
    """
    # 过滤条件：参数化，编号随实参个数递增（跳过任一条件时不得空洞）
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
    union_sql = " UNION ALL ".join(parts)
    rows = await db.fetch(
        f"""
        WITH filtered AS (
            SELECT id, month_key, pay_way, admission_way, gender, age,
                   los_days, total_cost, has_surgery, surgery_level,
                   is_death, is_noncompliant, dx_name,
                   surgery_name, surgery_code
            FROM `drg`.`medical_record_fact` f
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
        """,
        *args,
    )

    # 从结果行中提取各聚合
    kpi_row = next((r for r in rows if r["gset"] == 0), None)
    trend_rows = [r for r in rows if r["gset"] == 1]
    pay_rows = [r for r in rows if r["gset"] == 2]
    adm_rows = [r for r in rows if r["gset"] == 3]

    if kpi_row is None:
        total = 0
        surgeries = 0
    else:
        total = int(kpi_row["cnt"]) if kpi_row["cnt"] else 0
        surgeries = int(kpi_row["surgeries"]) if kpi_row["surgeries"] else 0

    kpi = {
        "total_discharges": total,
        "surgery_count": surgeries,
        "surgery_rate": _pct(surgeries, total),
        "level4_surgery_rate": _pct(kpi_row["level4"] if kpi_row else None, surgeries),
        "minimally_invasive_rate": _pct(kpi_row["minimal"] if kpi_row else None, surgeries),
        "avg_los": round(float(kpi_row["avg_los"]), 1) if kpi_row and kpi_row["avg_los"] is not None else None,
        "avg_cost": round(float(kpi_row["avg_cost"]), 2) if kpi_row and kpi_row["avg_cost"] is not None else None,
        "death_rate": _pct(kpi_row["deaths"] if kpi_row else None, total),
        "noncompliant_rate": _pct(kpi_row["noncompliant"] if kpi_row else None, total),
        "low_risk_death_rate": _pct(
            kpi_row["low_risk_deaths"] if kpi_row else None,
            kpi_row["low_risk_total"] if kpi_row else None,
        ),
    }

    monthly_trend = [
        {
            "month": r["month_key"],
            "discharges": int(r["cnt"]),
            "avg_los": float(r["avg_los"]) if r["avg_los"] is not None else None,
            "avg_cost": float(r["avg_cost"]) if r["avg_cost"] is not None else None,
        }
        for r in trend_rows
    ]

    pay_distribution = [
        {
            "code": r["pay_way"] or "未知",
            "name": PAY_WAY_MAP.get(r["pay_way"], r["pay_way"] or "未知"),
            "count": int(r["cnt"]),
        }
        for r in pay_rows
    ]

    admission_distribution = [
        {
            "code": r["admission_way"] or "未知",
            "name": ADMISSION_WAY_MAP.get(r["admission_way"], r["admission_way"] or "未知"),
            "count": int(r["cnt"]),
        }
        for r in adm_rows
    ]

    # 性别年龄（独立查询，数据量小）
    gender_age_where = ""
    gender_age_args: list[str] = []
    if month_start:
        gender_age_args.append(month_start)
        gender_age_where += f" AND month_key >= ${len(gender_age_args)}"
    if month_end:
        gender_age_args.append(month_end)
        gender_age_where += f" AND month_key <= ${len(gender_age_args)}"
    if dept_code:
        gender_age_args.append(dept_code)
        gender_age_where += f" AND dept_code = ${len(gender_age_args)}"

    gender_age_rows = await db.fetch(
        f"""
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
            FROM `drg`.`medical_record_fact`
            WHERE 1 = 1 {gender_age_where}
        ) a
        WHERE a.age_num IS NOT NULL
        GROUP BY 1, 2
        ORDER BY cnt DESC, 1
        """,
        *gender_age_args,
    )
    gender_age = [
        {
            "gender": r["gender"] or "未知",
            "age_group": r["age_group"],
            "count": int(r["cnt"]),
        }
        for r in gender_age_rows
    ]

    return {
        "kpi": kpi,
        "monthly_trend": monthly_trend,
        "pay_distribution": pay_distribution,
        "admission_distribution": admission_distribution,
        "gender_age": gender_age,
    }


async def get_filters(
    month_start: Optional[str] = None,
    month_end: Optional[str] = None,
) -> dict:
    """筛选字典：科室列表（含出院量）+ 月份列表。"""
    where = ""
    args: list[str] = []
    if month_start:
        where += f" AND month_key >= ${len(args) + 1}"
        args.append(month_start)
    if month_end:
        where += f" AND month_key <= ${len(args) + 1}"
        args.append(month_end)

    dept_rows = await db.fetch(
        f"""
        SELECT d.dept_code, d.dept_name, COUNT(*) AS discharges
        FROM `drg`.`medical_record_fact` f
        JOIN `drg`.`t_drg_dept_dict` d ON d.dept_code = f.dept_code AND d.is_deleted = 0
        WHERE 1 = 1 {where}
        GROUP BY d.dept_code, d.dept_name
        ORDER BY discharges DESC
        """,
        *args,
    )
    month_rows = await db.fetch(
        f"""
        SELECT DISTINCT month_key FROM `drg`.`medical_record_fact`
        WHERE 1 = 1 {where}
        ORDER BY month_key
        """,
        *args,
    )
    return {
        "departments": [
            {
                "dept_code": r["dept_code"],
                "dept_name": r["dept_name"],
                "discharges": int(r["discharges"]),
            }
            for r in dept_rows
        ],
        "months": [r["month_key"] for r in month_rows],
    }


# =====================================================
# task-010：DRG 病组分析 + 科室分析
# =====================================================

# 病组列表排序字段白名单（防注入）
DISEASE_GROUP_SORTS = {"case_count", "avg_los", "avg_cost", "death_count"}
# 科室对比排序字段白名单
DEPT_STATS_SORTS = {
    "discharges", "surgeries", "surgery_rate", "level4_rate", "minimal_rate",
    "avg_los", "avg_cost", "deaths", "death_rate", "noncompliant_rate",
}


def _to_float(value: Any) -> float | None:
    """安全转 float：None/非法值返回 None。"""
    try:
        return round(float(value), 2) if value is not None else None
    except (TypeError, ValueError):
        return None


async def get_disease_groups(
    month_key: Optional[str] = None,
    dept_code: Optional[str] = None,
    page: int = 1,
    page_size: int = 15,
    sort: str = "case_count",
    order: str = "desc",
    keyword: Optional[str] = None,
) -> dict:
    """病组/病种列表（分页 + 排序 + 筛选 + 关键词）。

    数据源 MEDICAL_RECORD_FACT（与 DISEASE_GROUP_STATS 同口径聚合），
    支持按月份/科室筛选；排序字段走白名单防注入。
    """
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

    # 排序字段白名单校验；order == 'asc' -> ASC，否则 DESC
    sort_col = sort if sort in DISEASE_GROUP_SORTS else "case_count"
    order_dir = "ASC" if order == "asc" else "DESC"

    # 总数（子查询去重统计）
    total = await db.fetchval(
        f"""
        SELECT COUNT(*) FROM (
            SELECT 1 FROM `drg`.`medical_record_fact` f
            WHERE f.dx_code IS NOT NULL AND f.dx_name IS NOT NULL AND f.dx_name <> '-'
            {where}
            GROUP BY f.dx_code, f.dx_name
        ) t
        """,
        *args,
    )
    total = int(total or 0)

    offset = max(0, (page - 1) * page_size)
    rows = await db.fetch(
        f"""
        SELECT
            f.dx_code,
            f.dx_name,
            COUNT(*) AS case_count,
            ROUND(AVG(f.los_days), 1) AS avg_los,
            ROUND(AVG(f.total_cost), 0) AS avg_cost,
            COALESCE(SUM(CASE WHEN f.is_death THEN 1 ELSE 0 END), 0) AS death_count,
            COALESCE(SUM(CASE WHEN f.has_surgery THEN 1 ELSE 0 END), 0) AS surgery_count,
            COUNT(DISTINCT f.dept_code) AS dept_count
        FROM `drg`.`medical_record_fact` f
        WHERE f.dx_code IS NOT NULL AND f.dx_name IS NOT NULL AND f.dx_name <> '-'
        {where}
        GROUP BY f.dx_code, f.dx_name
        ORDER BY {sort_col} {order_dir}, f.dx_name
        LIMIT ${len(args) + 1} OFFSET ${len(args) + 2}
        """,
        *args,
        page_size,
        offset,
    )
    items = []
    for r in rows:
        case_count = int(r["case_count"])
        items.append({
            "dx_code": r["dx_code"],
            "dx_name": r["dx_name"],
            "case_count": case_count,
            "avg_los": _to_float(r["avg_los"]),
            "avg_cost": _to_float(r["avg_cost"]),
            "death_count": int(r["death_count"]),
            "death_rate": _pct(r["death_count"], case_count),
            "surgery_count": int(r["surgery_count"]),
            "dept_count": int(r["dept_count"]),
        })
    return {"total": total, "items": items}


async def get_dept_stats(
    month_key: Optional[str] = None,
    sort: str = "discharges",
    order: str = "desc",
) -> dict:
    """科室对比：出院量/手术/四级/微创/住院日/费用/死亡/非医嘱离院。

    主数据来自 DEPT_MONTHLY_STATS 按科室聚合（住院日/费用按出院量加权平均），
    微创手术数从 MEDICAL_RECORD_FACT join 微创目录单独统计。
    """
    where = ""
    args: list[str] = []
    if month_key:
        where += f" AND month_key = ${len(args) + 1}"
        args.append(month_key)

    rows = await db.fetch(
        f"""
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
        """,
        *args,
    )

    # 微创手术数（按科室）——用 EXISTS 标量子查询：目录表可能一名多码，直接 JOIN 会让 COUNT(*) 翻倍
    mvi_where = ""
    if month_key:
        mvi_where = " AND f.month_key = $1"
        mvi_args: list[str] = [month_key]
    else:
        mvi_args = []
    mvi_rows = await db.fetch(
        f"""
        SELECT f.dept_code, COUNT(*) AS minimal
        FROM `drg`.`medical_record_fact` f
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
        """,
        *mvi_args,
    )
    minimal_map = {r["dept_code"]: int(r["minimal"]) for r in mvi_rows}

    items = []
    for r in rows:
        discharges = int(r["discharges"])
        surgeries = int(r["surgeries"])
        minimal = minimal_map.get(r["dept_code"], 0)
        items.append({
            "dept_code": r["dept_code"],
            "dept_name": r["dept_name"],
            "discharges": discharges,
            "surgeries": surgeries,
            "surgery_rate": _pct(surgeries, discharges),
            "level4_rate": _pct(r["level4_surgeries"], discharges),
            "minimal_rate": _pct(minimal, discharges),
            "minimal_count": minimal,
            "avg_los": _to_float(r["avg_los"]),
            "avg_cost": _to_float(r["avg_cost"]),
            "deaths": int(r["deaths"]),
            "death_rate": _pct(r["deaths"], discharges),
            "noncompliant_rate": _pct(r["noncompliant"], discharges),
        })

    # Python 端排序（数据量小，避免复杂 SQL；白名单校验）
    sort_key = sort if sort in DEPT_STATS_SORTS else "discharges"
    items.sort(
        key=lambda x: (x.get(sort_key) is None, x.get(sort_key) or 0),
        reverse=(order != "asc"),
    )
    return {"total": len(items), "items": items}


# =====================================================
# task-011: 国考指标监测
# =====================================================

# 国考指标维度映射（按指标编码范围）
GOUKAO_DIMENSION_MAP = {
    "PF001": "运营效率", "PF002": "运营效率", "PF003": "运营效率", "PF004": "医疗质量",
    "PF005": "医疗质量", "PF006": "医疗质量", "PF007": "运营效率", "PF008": "医疗质量",
    "PF009": "医疗质量", "PF010": "医疗质量", "PF011": "运营效率", "PF012": "运营效率",
    "PF013": "持续发展", "PF014": "医疗质量", "PF015": "持续发展", "PF016": "持续发展",
    "PF017": "持续发展", "PF018": "持续发展", "PF019": "持续发展", "PF020": "持续发展",
    "PF021": "持续发展", "PF022": "运营效率", "PF023": "运营效率", "PF024": "运营效率",
    "PF025": "运营效率", "PF026": "持续发展", "PF027": "运营效率", "PF028": "运营效率",
    "PF029": "运营效率", "PF030": "运营效率", "PF031": "运营效率", "PF032": "运营效率",
    "PF033": "运营效率", "PF034": "运营效率", "PF035": "运营效率", "PF036": "运营效率",
    "PF037": "运营效率", "PF038": "满意度评价", "PF039": "满意度评价",
    "PF040": "运营效率", "PF041": "持续发展", "PF042": "持续发展",
    "PF043": "持续发展", "PF044": "持续发展", "PF045": "持续发展",
    "PF046": "持续发展", "PF047": "持续发展", "PF048": "持续发展",
    "PF049": "持续发展", "PF050": "持续发展", "PF051": "持续发展",
    "PF052": "持续发展", "PF053": "满意度评价", "PF054": "满意度评价",
    "PF055": "满意度评价", "PF100": "运营效率",
}

# 国考可计算指标方法映射
COMPUTABLE_INDICATORS: dict[str, str] = {
    "PF004": "surgery_rate",      # 出院患者手术占比
    "PF005": "minimally_invasive_rate",  # 出院患者微创手术占比
    "PF006": "level4_rate",       # 出院患者四级手术比例
    "PF024": "day_surgery_rate",  # 日间手术比例
    "PF026": "avg_los",           # 平均住院日
    "PF014": "low_risk_death_rate",  # 低风险组死亡率（近似）
    "PF010": "single_disease_rate",  # 单病种质量控制（近似）
}

# 国考指标值与达标判定：方法名 → 原始计数算值 / 阈值。总览、月度趋势、科室分布三处共用
# 同一段代码——只在其中一处抄方法链，新指标（PF010/PF014）在详情里就恒 None（QUOTA-025）。
_GUOKAO_DENOMINATOR = {
    "surgery_rate": "total",
    "minimally_invasive_rate": "surgeries",
    "level4_rate": "surgeries",
    "day_surgery_rate": "total",
    "avg_los": "total",
    "low_risk_death_rate": "low_risk_total",
    "single_disease_rate": "sd_total",
}

# 达标阈值（近似判定，无外部目标值配置）：(阈值, 方向)，"le" 为越小越好
_GUOKAO_THRESHOLDS = {
    "surgery_rate": (50, "ge"),
    "minimally_invasive_rate": (10, "ge"),
    "level4_rate": (4, "ge"),
    "day_surgery_rate": (10, "ge"),
    "avg_los": (9.5, "le"),
    "low_risk_death_rate": (5, "le"),
    "single_disease_rate": (95, "ge"),
}


def _guokao_value(method: str, c: dict) -> Optional[float]:
    """按方法名从原始计数算国考指标值；比率类分母为 0 时按 _pct 口径返回 0。"""
    if method == "surgery_rate":
        return _pct(c["surgeries"], c["total"])
    if method == "minimally_invasive_rate":
        return _pct(c["minimal"], c["surgeries"])
    if method == "level4_rate":
        return _pct(c["level4"], c["surgeries"])
    if method == "day_surgery_rate":
        return _pct(c["day_surgery"], c["total"])
    if method == "avg_los":
        return c["avg_los"]
    if method == "low_risk_death_rate":
        return _pct(c["low_risk_deaths"], c["low_risk_total"])
    if method == "single_disease_rate":
        return _pct(c["sd_total"] - c["sd_deaths"], c["sd_total"])
    return None


def _guokao_status(method: str, value: Optional[float]) -> str:
    th = _GUOKAO_THRESHOLDS.get(method)
    if th is None:
        return "待采集"
    limit, direction = th
    if value is None:  # 仅 avg_los 无数据时为 None，沿原判定的"未达标"
        return "未达标"
    return "达标" if (value <= limit if direction == "le" else value >= limit) else "未达标"


def _guokao_counts(r: dict) -> dict:
    """聚合行 → 数值字典（NULL 计数按 0，avg_los 保持 None 以区分"无数据"）。"""
    return {
        "total": int(r["total"] or 0),
        "surgeries": int(r["surgeries"] or 0),
        "level4": int(r["level4"] or 0),
        "day_surgery": int(r["day_surgery"] or 0),
        "minimal": int(r["minimal"] or 0),
        "low_risk_total": int(r["low_risk_total"] or 0),
        "low_risk_deaths": int(r["low_risk_deaths"] or 0),
        "sd_total": int(r["sd_total"] or 0),
        "sd_deaths": int(r["sd_deaths"] or 0),
        "avg_los": float(r["avg_los"]) if r["avg_los"] is not None else None,
    }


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
            COALESCE(SUM(CASE WHEN f.dx_name REGEXP $1 THEN 1 ELSE 0 END), 0) AS low_risk_total,
            COALESCE(SUM(CASE WHEN f.is_death AND f.dx_name REGEXP $1 THEN 1 ELSE 0 END), 0) AS low_risk_deaths,
            COALESCE(SUM(CASE WHEN {_SD_HIT} THEN 1 ELSE 0 END), 0) AS sd_total,
            COALESCE(SUM(CASE WHEN {_SD_HIT} AND f.is_death THEN 1 ELSE 0 END), 0) AS sd_deaths
"""


async def get_guokao(month_key: Optional[str] = None) -> dict:
    """国考指标总览：从 t_drg_perf_ind 读取定义，对可计算指标实时计算。"""
    # 1. 读取所有指标定义
    rows = await db.fetch(
        """
        SELECT indicator_code, indicator_name, indicator_type,
               is_national, unit, formula, data_source, notes,
               orientation, sort_order
        FROM `drg`.`t_drg_perf_ind`
        WHERE is_deleted = 0
        ORDER BY sort_order
        """
    )
    
    # 2. 获取 KPI 数据（用于可计算指标）
    where = ""
    args: list[str] = []
    if month_key:
        where = " AND month_key = $1"
        args.append(month_key)
    
    # 基础 KPI
    kpi_row = await db.fetchrow(
        f"""
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END), 0) AS surgeries,
            COALESCE(SUM(CASE WHEN surgery_level = '4' THEN 1 ELSE 0 END), 0) AS level4,
            COALESCE(SUM(CASE WHEN day_surgery = '1' THEN 1 ELSE 0 END), 0) AS day_surgery,
            ROUND(AVG(los_days), 1) AS avg_los
        FROM `drg`.`medical_record_fact` f
        WHERE 1=1 {where}
        """,
        *args,
    )
    
    total = int(kpi_row["total"]) if kpi_row["total"] else 0
    surgeries = int(kpi_row["surgeries"]) if kpi_row["surgeries"] else 0
    level4 = int(kpi_row["level4"]) if kpi_row["level4"] else 0
    day_surgery = int(kpi_row["day_surgery"]) if kpi_row["day_surgery"] else 0
    avg_los = float(kpi_row["avg_los"]) if kpi_row["avg_los"] else None
    
    # 微创手术数（使用 EXISTS 避免行膨胀）
    mvi_row = await db.fetchrow(
        f"""
        SELECT COUNT(*) AS minimal
        FROM `drg`.`medical_record_fact` f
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
        """,
        *args,
    )
    minimal = int(mvi_row["minimal"]) if mvi_row["minimal"] else 0
    
    # 低风险死亡率（近似）
    # 正则必须自己占一个编号：与 month_key 共用 $1 时 sqlbind 不会报错（实参全被引用，
    # SHR-032 只对未用实参告警），表现是静默按 `month_key='<正则>'` 过滤出 0 行 → PF014 恒 0。
    low_risk_args = [*args, LOW_RISK_KEYWORDS]
    low_risk_ph = f"${len(low_risk_args)}"
    low_risk_row = await db.fetchrow(
        f"""
        SELECT
            COALESCE(SUM(CASE WHEN dx_name REGEXP {low_risk_ph} THEN 1 ELSE 0 END), 0) AS low_risk_total,
            COALESCE(SUM(CASE WHEN is_death AND dx_name REGEXP {low_risk_ph} THEN 1 ELSE 0 END), 0) AS low_risk_deaths
        FROM `drg`.`medical_record_fact` f
        WHERE 1=1 {where}
        """,
        *low_risk_args,
    )
    low_risk_total = int(low_risk_row["low_risk_total"]) if low_risk_row["low_risk_total"] else 0
    low_risk_deaths = int(low_risk_row["low_risk_deaths"]) if low_risk_row["low_risk_deaths"] else 0
    
    # 单病种质量控制（近似：命中单病种目录的病例中死亡数为0的比例）
    single_disease_row = await db.fetchrow(
        f"""
        SELECT
            COUNT(*) AS total_sd,
            COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS sd_deaths
        FROM `drg`.`medical_record_fact` f
        WHERE 1=1 {where}
          AND {_SD_HIT}
        """,
        *args,
    )
    sd_total = int(single_disease_row["total_sd"]) if single_disease_row["total_sd"] else 0
    sd_deaths = int(single_disease_row["sd_deaths"]) if single_disease_row["sd_deaths"] else 0
    
    # 3. 构建指标列表
    counts = {
        "total": total,
        "surgeries": surgeries,
        "level4": level4,
        "day_surgery": day_surgery,
        "minimal": minimal,
        "low_risk_total": low_risk_total,
        "low_risk_deaths": low_risk_deaths,
        "sd_total": sd_total,
        "sd_deaths": sd_deaths,
        "avg_los": avg_los,
    }
    items = []
    dimensions: dict[str, dict] = {}
    
    for r in rows:
        code = r["indicator_code"]
        is_computable = code in COMPUTABLE_INDICATORS
        
        # 计算值
        value = None
        status = "待采集"
        trend = "→"
        trend_pct = None
        
        if is_computable:
            method = COMPUTABLE_INDICATORS[code]
            value = _guokao_value(method, counts)
            status = _guokao_status(method, value)
        
        item = {
            "indicator_code": code,
            "indicator_name": r["indicator_name"],
            "dimension": GOUKAO_DIMENSION_MAP.get(code, "其他"),
            "indicator_type": r["indicator_type"],
            "is_national": int(r["is_national"]),
            "unit": r["unit"] or "",
            "formula": r["formula"] or "",
            "data_source": r["data_source"] or "",
            "computable": 1 if is_computable else 0,
            "value": value,
            "target_value": None,  # 目标值需从外部配置
            "status": status,
            "trend": trend,
            "trend_pct": trend_pct,
            "month": month_key or "全年",
        }
        items.append(item)
        
        # 维度统计
        dim = item["dimension"]
        if dim not in dimensions:
            dimensions[dim] = {"dimension_name": dim, "indicator_count": 0, "national_count": 0}
        dimensions[dim]["indicator_count"] += 1
        if item["is_national"]:
            dimensions[dim]["national_count"] += 1
    
    dim_list = sorted(dimensions.values(), key=lambda x: x["dimension_name"])
    
    national_count = sum(1 for i in items if i["is_national"])
    computable_count = sum(1 for i in items if i["computable"])
    
    return {
        "total": len(items),
        "national_count": national_count,
        "computable_count": computable_count,
        "dimensions": dim_list,
        "items": items,
    }


async def get_guokao_detail(indicator_code: str) -> dict:
    """国考指标详情：定义 + 月度趋势 + 科室分布。"""
    # 读取指标定义
    row = await db.fetchrow(
        """
        SELECT indicator_code, indicator_name, indicator_type,
               is_national, unit, formula, data_source, notes,
               orientation, sort_order
        FROM `drg`.`t_drg_perf_ind`
        WHERE indicator_code = $1 AND is_deleted = 0
        """,
        indicator_code,
    )
    if not row:
        raise ValueError(f"指标不存在: {indicator_code}")
    
    is_computable = indicator_code in COMPUTABLE_INDICATORS
    
    result = {
        "indicator_code": row["indicator_code"],
        "indicator_name": row["indicator_name"],
        "dimension": GOUKAO_DIMENSION_MAP.get(row["indicator_code"], "其他"),
        "indicator_type": row["indicator_type"],
        "is_national": int(row["is_national"]),
        "unit": row["unit"] or "",
        "formula": row["formula"] or "",
        "data_source": row["data_source"] or "",
        "notes": row["notes"] or "",
        "orientation": row["orientation"] or "",
        "computable": 1 if is_computable else 0,
        "monthly": [],
        "dept_distribution": [],
    }
    
    if is_computable:
        method = COMPUTABLE_INDICATORS[indicator_code]

        # 月度趋势与科室分布共用 _GUOKAO_AGG_COLUMNS + _guokao_value：
        # 原实现给 monthly 单独抄了一份方法链（只有 4 个方法），PF010/PF014 不在里面
        # → 详情里 value 恒 None；科室分布则 COUNT(*) 全量病例，不带指标口径。
        monthly_rows = await db.fetch(
            f"""
            SELECT month_key AS grp, {_GUOKAO_AGG_COLUMNS}
            FROM `drg`.`medical_record_fact` f
            GROUP BY month_key
            ORDER BY month_key
            """,
            LOW_RISK_KEYWORDS,
        )
        for r in monthly_rows:
            result["monthly"].append({
                "month": r["grp"],
                "value": _guokao_value(method, _guokao_counts(r)),
            })

        dept_rows = await db.fetch(
            f"""
            SELECT dept_code AS grp_code, dept_name AS grp_name, {_GUOKAO_AGG_COLUMNS}
            FROM `drg`.`medical_record_fact` f
            GROUP BY dept_code, dept_name
            """,
            LOW_RISK_KEYWORDS,
        )
        # top10 按"该指标口径的分母"降序（病例量），与改前的 ORDER BY cnt DESC 同族。
        # 排的是聚合后的少量分组，不参与分页，不会有 total 与页错位的风险。
        denom_key = _GUOKAO_DENOMINATOR[method]
        dist = []
        for r in dept_rows:
            c = _guokao_counts(r)
            dist.append({
                "dept_code": r["grp_code"],
                "dept_name": r["grp_name"],
                "count": c[denom_key],
                "value": _guokao_value(method, c),
            })
        dist.sort(key=lambda x: (-x["count"], x["dept_code"] or ""))
        result["dept_distribution"] = dist[:10]
    
    return result


# =====================================================
# task-014: 病案明细查询 + 导出
# =====================================================

# 病案明细排序字段白名单
RECORDS_SORTS = {
    "discharge_date", "los_days", "total_cost", "self_pay",
    "case_count", "dept_name", "dx_name", "patient_no",
}

# 离院方式编码 → 名称
DISCHARGE_WAY_MAP = {
    "1": "康复", "2": "未治", "3": "转院", "4": "非医嘱离院", "5": "死亡", "9": "其他",
}


async def get_records(
    month_key: Optional[str] = None,
    dept_code: Optional[str] = None,
    keyword: Optional[str] = None,
    has_surgery: Optional[int] = None,
    discharge_way: Optional[str] = None,
    min_los: Optional[float] = None,
    max_los: Optional[float] = None,
    min_cost: Optional[float] = None,
    max_cost: Optional[float] = None,
    page: int = 1,
    page_size: int = 15,
    sort: str = "discharge_date",
    order: str = "desc",
) -> dict:
    """病案明细分页查询。"""
    where = ""
    args: list[str] = []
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

    # 排序白名单
    sort_col = sort if sort in RECORDS_SORTS else "discharge_date"
    order_dir = "ASC" if order == "asc" else "DESC"

    total = await db.fetchval(
        f"SELECT COUNT(*) FROM `drg`.`medical_record_fact` WHERE 1=1 {where}",
        *args,
    )
    total = int(total or 0)

    offset = max(0, (page - 1) * page_size)
    rows = await db.fetch(
        f"""
        SELECT id, id AS patient_no, dept_name, dx_code, dx_name,
               surgery_name, surgery_level, los_days, total_cost, self_pay,
               discharge_way, discharge_date, gender, age, pay_way, admission_way,
               record_quality
        FROM `drg`.`medical_record_fact`
        WHERE 1=1 {where}
        ORDER BY {sort_col} {order_dir}
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args,
        page_size,
        offset,
    )
    items = []
    for r in rows:
        items.append({
            "id": int(r["id"]),
            "patient_no": str(r["id"]),
            "dept_name": r["dept_name"],
            "dx_code": r["dx_code"] or "",
            "dx_name": r["dx_name"] or "",
            "surgery_name": r["surgery_name"] or "",
            "surgery_level": r["surgery_level"] or "-",
            "los_days": int(r["los_days"]) if r["los_days"] is not None else None,
            "total_cost": round(float(r["total_cost"]), 2) if r["total_cost"] is not None else None,
            "self_pay": round(float(r["self_pay"]), 2) if r["self_pay"] is not None else None,
            "discharge_way": r["discharge_way"] or "",
            "discharge_date": str(r["discharge_date"])[:10] if r["discharge_date"] else None,
            "gender": r["gender"] or "",
            "age": r["age"] or "",
            "pay_way": r["pay_way"] or "",
            "admission_way": r["admission_way"] or "",
            "record_quality": r["record_quality"] or "",
        })

    return {"total": total, "items": items}


# =====================================================
# task-012: 医疗质量监测
# =====================================================

# alert_type 白名单
ALERT_TYPE_WHITELIST = {"death", "noncompliant", "long_stay", "high_cost", "replan", "all"}
ALERT_TYPE_NAMES = {
    "death": "死亡",
    "noncompliant": "非医嘱离院",
    "long_stay": "超长住院",
    "high_cost": "高额费用",
    "replan": "31日内再住院计划",
}


async def get_quality_summary(month_key: Optional[str] = None, dept_code: Optional[str] = None) -> dict:
    """医疗质量KPI汇总。"""
    where = ""
    args: list[str] = []
    if month_key:
        args.append(month_key)
        where += f" AND month_key = ${len(args)}"
    if dept_code:
        args.append(dept_code)
        where += f" AND dept_code = ${len(args)}"
    
    # 汇总统计（使用子查询获取 P90，避免参数占位符冲突）
    # QUOTA-026：阈值随聚合一起返回。改前 `high_cost_threshold` 恒为 None（占位死值），
    # 前端类型却是 number|null，等于"高额病例有计数、判据金额永不可见"；无费用数据时
    # 这里如实给出 null，与"阈值为 0"区分开。
    row = await db.fetchrow(
        f"""
        SELECT
            COUNT(*) AS total_cases,
            COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS death_count,
            COALESCE(SUM(CASE WHEN is_noncompliant THEN 1 ELSE 0 END), 0) AS noncompliant_count,
            COALESCE(SUM(CASE WHEN los_days >= 60 THEN 1 ELSE 0 END), 0) AS long_stay_count,
            COALESCE(SUM(CASE WHEN total_cost > {_p90_sql(where)} THEN 1 ELSE 0 END), 0) AS high_cost_count,
            {_p90_sql(where)} AS p90_threshold,
            COALESCE(SUM(CASE WHEN is_death OR is_noncompliant THEN 1 ELSE 0 END), 0) AS replan_count,
            COALESCE(SUM(CASE WHEN record_quality = '甲' THEN 1 ELSE 0 END), 0) AS quality_jia,
            COALESCE(SUM(CASE WHEN record_quality = '乙' THEN 1 ELSE 0 END), 0) AS quality_yi,
            COALESCE(SUM(CASE WHEN record_quality = '丙' THEN 1 ELSE 0 END), 0) AS quality_bing,
            COALESCE(SUM(CASE WHEN record_quality IS NULL OR record_quality = '' THEN 1 ELSE 0 END), 0) AS quality_unrated
        FROM `drg`.`medical_record_fact`
        WHERE 1=1 {where}
        """,
        *args,
    )
    
    total = int(row["total_cases"]) if row["total_cases"] else 0
    
    return {
        "total_cases": total,
        "death_count": int(row["death_count"]) if row["death_count"] else 0,
        "death_rate": _pct(row["death_count"], total),
        "noncompliant_count": int(row["noncompliant_count"]) if row["noncompliant_count"] else 0,
        "noncompliant_rate": _pct(row["noncompliant_count"], total),
        "long_stay_count": int(row["long_stay_count"]) if row["long_stay_count"] else 0,
        "long_stay_rate": _pct(row["long_stay_count"], total),
        "high_cost_count": int(row["high_cost_count"]) if row["high_cost_count"] else 0,
        "high_cost_rate": _pct(row["high_cost_count"], total),
        "high_cost_threshold": float(row["p90_threshold"]) if row["p90_threshold"] is not None else None,
        "replan_count": int(row["replan_count"]) if row["replan_count"] else 0,
        "replan_rate": _pct(row["replan_count"], total),
        "record_quality_stats": {
            "甲": int(row["quality_jia"]) if row["quality_jia"] else 0,
            "乙": int(row["quality_yi"]) if row["quality_yi"] else 0,
            "丙": int(row["quality_bing"]) if row["quality_bing"] else 0,
            "未评": int(row["quality_unrated"]) if row["quality_unrated"] else 0,
        },
    }


async def get_quality_alerts(
    alert_type: str = "all",
    month_key: Optional[str] = None,
    dept_code: Optional[str] = None,
    page: int = 1,
    page_size: int = 15,
    keyword: Optional[str] = None,
) -> dict:
    """异常病例明细。"""
    if alert_type not in ALERT_TYPE_WHITELIST:
        alert_type = "all"
    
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

    # P90 子查询的过滤片段：与 where_clauses 同源，但取 " AND …" 前缀形式（_p90_sql 直接接在
    # "WHERE total_cost IS NOT NULL" 之后），并复用同一批实参，两侧口径天然一致。
    p90_scope = "".join(f" AND {c}" for c in where_clauses[1:])

    where = " AND ".join(where_clauses)

    # QUOTA-009：P90 阈值按同一过滤范围（月份/科室/关键词）计算，与 get_quality_summary 的
    # high_cost_count 同口径；改前这里取全表 P90，科室/月份视图下"高额"判定与汇总对不上。
    p90_row = await db.fetchrow(f"SELECT {_p90_sql(p90_scope)} AS p90", *args)
    p90_threshold = float(p90_row["p90"]) if p90_row and p90_row["p90"] is not None else None

    # QUOTA-009：alert_type 判据必须进 SQL。改前 total 用不带判据的 COUNT，items 却在取回一页后
    # 才用 Python 过滤掉不匹配的行 → "total=40、本页只有 3 条"，且翻页漏掉真正匹配的病例。
    # 下推后 total 与 items 共用同一谓词集，LIMIT/OFFSET 才与页码自洽。
    if alert_type != "all":
        if alert_type == "high_cost":
            # QUOTA-026：空集（total_cost 全为 NULL）时 P90 为 NULL，高额口径无定义 →
            # 显式空集，不把 "total_cost > NULL" 的三值逻辑留给调用方猜。
            if p90_threshold is None:
                where_clauses.append("0 = 1")
            else:
                where_clauses.append(f"total_cost > ${idx}")
                args.append(p90_threshold)
                idx += 1
        elif alert_type == "death":
            where_clauses.append("is_death")
        elif alert_type == "noncompliant":
            where_clauses.append("is_noncompliant")
        elif alert_type == "long_stay":
            where_clauses.append("los_days >= 60")
        else:  # replan
            where_clauses.append("(is_death OR is_noncompliant)")
        where = " AND ".join(where_clauses)

    # 计算总数
    count_sql = f"SELECT COUNT(*) AS cnt FROM `drg`.`medical_record_fact` WHERE {where}"
    total_row = await db.fetchrow(count_sql, *args)
    total = int(total_row["cnt"]) if total_row["cnt"] else 0

    offset = (page - 1) * page_size

    rows = await db.fetch(
        f"""
        SELECT id, id AS patient_no, dept_name, dx_name, los_days, total_cost,
               discharge_way, discharge_date, gender, age,
               is_death, is_noncompliant
        FROM `drg`.`medical_record_fact`
        WHERE {where}
        ORDER BY discharge_date DESC
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args,
        page_size,
        offset,
    )

    items = []
    for r in rows:
        # 标签与上面下推的判据同源（is_death / is_noncompliant / los_days>=60 / total_cost>P90），
        # 不再另写一份匹配逻辑，避免"过滤用一套、展示用另一套"。
        alert_types = []
        if r["is_death"]:
            alert_types.append("death")
        if r["is_noncompliant"]:
            alert_types.append("noncompliant")
        if r["los_days"] and r["los_days"] >= 60:
            alert_types.append("long_stay")
        if p90_threshold is not None and r["total_cost"] is not None and float(r["total_cost"]) > p90_threshold:
            alert_types.append("high_cost")

        items.append({
            "id": r["id"],
            "patient_no": str(r["id"]),
            "dept_name": r["dept_name"] or "",
            "dx_name": r["dx_name"] or "",
            "los_days": int(r["los_days"]) if r["los_days"] else None,
            "total_cost": float(r["total_cost"]) if r["total_cost"] else None,
            "discharge_way": r["discharge_way"] or "",
            "alert_type": alert_types[0] if alert_types else "none",
            "alert_type_name": ALERT_TYPE_NAMES.get(alert_types[0], "其他") if alert_types else "",
            "discharge_date": str(r["discharge_date"]) if r["discharge_date"] else "",
            "gender": r["gender"] or "",
            "age": r["age"] or "",
            "high_cost_threshold": p90_threshold,
        })
    
    return {"total": total, "items": items}


async def get_quality_trends(months: int = 6) -> dict:
    """质量趋势：按月返回死亡/非医嘱离院/超长住院/高额费用序列。

    性能优化：先一次性计算全局 P90，避免每行 COUNT FILTER 都重跑子查询。
    """
    # 1. 一次计算 P90 阈值
    p90_row = await db.fetchrow(f"SELECT {_p90_sql()} AS p90")
    p90 = float(p90_row["p90"]) if p90_row and p90_row["p90"] is not None else None

    # 2. 按月聚合，用一次性算出的 P90
    # QUOTA-026：P90 为 NULL（无费用数据）时改前渲染成 `total_cost > NULL`，恒为 UNKNOWN →
    # 静默计 0，与"这批月份确实没有高额病例"在返回值上无法区分。显式加 `$1 IS NOT NULL` 守卫，
    # 并把阈值随响应返回，让前端能区分"无阈值"与"零高额"。
    rows = await db.fetch(
        f"""
        SELECT month_key,
               COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS deaths,
               COALESCE(SUM(CASE WHEN is_noncompliant THEN 1 ELSE 0 END), 0) AS noncompliant,
               COALESCE(SUM(CASE WHEN los_days >= 60 THEN 1 ELSE 0 END), 0) AS long_stay,
               COALESCE(SUM(CASE WHEN $1 IS NOT NULL AND total_cost IS NOT NULL AND total_cost > $1
                                 THEN 1 ELSE 0 END), 0) AS high_cost,
               COALESCE(SUM(CASE WHEN is_death OR is_noncompliant THEN 1 ELSE 0 END), 0) AS replan
        FROM `drg`.`medical_record_fact`
        GROUP BY month_key
        ORDER BY month_key DESC
        LIMIT ${2}
        """,
        p90,
        months,
    )
    
    trends = []
    for r in rows:
        trends.append({
            "month": r["month_key"],
            "death_count": int(r["deaths"]) if r["deaths"] else 0,
            "noncompliant_count": int(r["noncompliant"]) if r["noncompliant"] else 0,
            "long_stay_count": int(r["long_stay"]) if r["long_stay"] else 0,
            "high_cost_count": int(r["high_cost"]) if r["high_cost"] else 0,
            "replan_count": int(r["replan"]) if r.get("replan") else 0,
        })
    
    # 按时间正序排列
    trends.reverse()
    return {"trends": trends, "high_cost_threshold": p90}


# =====================================================
# task-013: 单病种质量监测
# =====================================================


# 单病种列表排序字段白名单：值为可直接进 ORDER BY 的表达式，与 SELECT 别名同名；
# death_rate 用 death_count/case_count 原值排序，与接口返回的百分比口径单调等价
SINGLE_DISEASE_SORTS = {
    "case_count": "`case_count`",
    "avg_los": "`avg_los`",
    "avg_cost": "`avg_cost`",
    "death_rate": "(`death_count` / NULLIF(`case_count`, 0))",
}


async def get_single_diseases(
    system_name: Optional[str] = None,
    keyword: Optional[str] = None,
    page: int = 1,
    page_size: int = 15,
    sort: str = "case_count",
    order: str = "desc",
    only_with_cases: bool = False,
) -> dict:
    """单病种列表：目录 LEFT JOIN 病案事实，按 keywords（逗号分隔）逐词匹配主要诊断。

    total 与分页读同一条聚合 SQL，keyword 与"仅显示有病例"都下推到 WHERE/HAVING；
    若在 Python 里对分页结果再过滤，total 与页内容会互相错位（第 1 页少几条、总数还是全量）。
    """
    sort_expr = SINGLE_DISEASE_SORTS.get(sort, SINGLE_DISEASE_SORTS["case_count"])
    order_dir = "ASC" if order == "asc" else "DESC"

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

    having = "HAVING case_count > 0" if only_with_cases else ""

    agg_sql = f"""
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
                FROM `drg`.`medical_record_fact`
                WHERE dx_name IS NOT NULL
                GROUP BY dx_name
            ) dx ON dx.dx_name LIKE CONCAT('%', TRIM(jt.kw), '%')
            WHERE {' AND '.join(where_clauses)}
        ) m
        GROUP BY disease_code, disease_name, system_name
        {having}
    """

    total_row = await db.fetchrow(f"SELECT COUNT(*) AS cnt FROM ({agg_sql}) q", *args)
    total = int(total_row["cnt"]) if total_row["cnt"] else 0

    offset = max(0, (page - 1) * page_size)
    rows = await db.fetch(
        f"{agg_sql} ORDER BY {sort_expr} {order_dir}, disease_code"
        f" LIMIT ${idx} OFFSET ${idx + 1}",
        *args,
        page_size,
        offset,
    )

    items = []
    for r in rows:
        case_count = int(r["case_count"]) if r["case_count"] else 0
        death_count = int(r["death_count"]) if r["death_count"] else 0
        death_rate = _pct(death_count, case_count)

        items.append({
            "disease_code": r["disease_code"],
            "disease_name": r["disease_name"],
            "system_name": r["system_name"] or "其他",
            "case_count": case_count,
            "avg_los": _to_float(r["avg_los"]),
            "avg_cost": _to_float(r["avg_cost"]),
            "death_count": death_count,
            "death_rate": death_rate,
            "pass_rate": _pct(case_count - death_count, case_count) if case_count > 0 else 100.0,
        })

    # 系统分类统计：目录口径，不随 keyword 变（页签计数用于导航而非结果集）
    sys_rows = await db.fetch(
        "SELECT system_name, COUNT(*) AS cnt FROM `drg`.`t_drg_single_disease` "
        "WHERE is_deleted = 0 GROUP BY system_name ORDER BY cnt DESC"
    )
    systems = [{"system_name": r["system_name"] or "其他", "disease_count": int(r["cnt"])} for r in sys_rows]

    return {"total": total, "systems": systems, "items": items}


async def get_single_disease_detail(disease_code: str) -> dict:
    """单病种详情。"""
    row = await db.fetchrow(
        "SELECT disease_code, disease_name, system_name, keywords FROM `drg`.`t_drg_single_disease` WHERE disease_code = $1 AND is_deleted = 0",
        disease_code,
    )
    if not row:
        raise ValueError(f"单病种不存在: {disease_code}")
    
    # 月度趋势
    monthly_rows = await db.fetch(
        """
        SELECT f.month_key, COUNT(*) AS case_count,
               ROUND(AVG(f.los_days), 1) AS avg_los,
               ROUND(AVG(f.total_cost), 0) AS avg_cost,
               COALESCE(SUM(CASE WHEN f.is_death THEN 1 ELSE 0 END), 0) AS death_count
        FROM `drg`.`medical_record_fact` f
        WHERE EXISTS (
            SELECT 1 FROM JSON_TABLE(
                CONCAT('["', REPLACE($1, ',', '","'), '"]'),
                '$[*]' COLUMNS(kw VARCHAR(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')
            ) AS jt
            WHERE f.dx_name LIKE '%' || TRIM(jt.kw) || '%'
        )
        GROUP BY f.month_key
        ORDER BY f.month_key
        """,
        row["keywords"],
    )
    monthly = [
        {
            "month": r["month_key"],
            "case_count": int(r["case_count"]) if r["case_count"] else 0,
            "avg_los": _to_float(r["avg_los"]),
            "avg_cost": _to_float(r["avg_cost"]),
            "death_count": int(r["death_count"]) if r["death_count"] else 0,
        }
        for r in monthly_rows
    ]
    
    # 科室分布
    dept_rows = await db.fetch(
        """
        SELECT dept_code, dept_name, COUNT(*) AS case_count
        FROM `drg`.`medical_record_fact` f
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
        """,
        row["keywords"],
    )
    dept_distribution = [
        {"dept_code": r["dept_code"], "dept_name": r["dept_name"], "case_count": int(r["case_count"])}
        for r in dept_rows
    ]
    
    # Top 病例
    top_rows = await db.fetch(
        """
        SELECT id, dept_name, los_days, total_cost, is_death
        FROM `drg`.`medical_record_fact` f
        WHERE EXISTS (
            SELECT 1 FROM JSON_TABLE(
                CONCAT('["', REPLACE($1, ',', '","'), '"]'),
                '$[*]' COLUMNS(kw VARCHAR(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')
            ) AS jt
            WHERE f.dx_name LIKE '%' || TRIM(jt.kw) || '%'
        )
        ORDER BY discharge_date DESC
        LIMIT 20
        """,
        row["keywords"],
    )
    top_cases = [
        {
            "id": int(r["id"]),
            "patient_no": str(r["id"]),
            "dept_name": r["dept_name"] or "",
            "los_days": int(r["los_days"]) if r["los_days"] else None,
            "total_cost": float(r["total_cost"]) if r["total_cost"] else None,
            "is_death": bool(r["is_death"]),
        }
        for r in top_rows
    ]
    
    return {
        "disease_code": row["disease_code"],
        "disease_name": row["disease_name"],
        "system_name": row["system_name"] or "其他",
        "keywords": row["keywords"],
        "monthly": monthly,
        "dept_distribution": dept_distribution,
        "top_cases": top_cases,
    }


# =====================================================
# task-014: 病案明细查询 + 导出
# =====================================================


async def get_medical_records(
    month_key: Optional[str] = None,
    dept_code: Optional[str] = None,
    keyword: Optional[str] = None,
    has_surgery: Optional[int] = None,
    discharge_way: Optional[str] = None,
    min_los: Optional[float] = None,
    max_los: Optional[float] = None,
    min_cost: Optional[float] = None,
    max_cost: Optional[float] = None,
    page: int = 1,
    page_size: int = 15,
    sort: str = "discharge_date",
    order: str = "desc",
) -> dict:
    """病案明细分页查询。"""
    sort_whitelist = {"discharge_date", "los_days", "total_cost", "id"}
    sort_col = sort if sort in sort_whitelist else "discharge_date"
    order_dir = "ASC" if order == "asc" else "DESC"
    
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
    
    # 总数
    count_sql = f"SELECT COUNT(*) AS cnt FROM `drg`.`medical_record_fact` WHERE {where}"
    total_row = await db.fetchrow(count_sql, *args)
    total = int(total_row["cnt"]) if total_row["cnt"] else 0
    
    offset = (page - 1) * page_size
    
    rows = await db.fetch(
        f"""
        SELECT id, id AS patient_no, dept_name, dx_code, dx_name,
               surgery_name, surgery_level, los_days, total_cost, self_pay,
               discharge_way, discharge_date, gender, age, pay_way, admission_way, record_quality
        FROM `drg`.`medical_record_fact`
        WHERE {where}
        ORDER BY {sort_col} {order_dir}
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args,
        page_size,
        offset,
    )

    items = []
    for r in rows:
        items.append({
            "id": r["id"],
            "patient_no": str(r["id"]),
            "dept_name": r["dept_name"] or "",
            "dx_code": r["dx_code"] or "",
            "dx_name": r["dx_name"] or "",
            "surgery_name": r["surgery_name"] or "",
            "surgery_level": r["surgery_level"] or "",
            "los_days": int(r["los_days"]) if r["los_days"] else None,
            "total_cost": float(r["total_cost"]) if r["total_cost"] else None,
            "self_pay": float(r["self_pay"]) if r["self_pay"] else None,
            "discharge_way": r["discharge_way"] or "",
            "discharge_date": str(r["discharge_date"]) if r["discharge_date"] else "",
            "gender": r["gender"] or "",
            "age": r["age"] or "",
            "pay_way": r["pay_way"] or "",
            "admission_way": r["admission_way"] or "",
            "record_quality": r["record_quality"] or "",
        })
    
    return {"total": total, "items": items}


async def export_medical_records(
    month_key: Optional[str] = None,
    dept_code: Optional[str] = None,
    keyword: Optional[str] = None,
    has_surgery: Optional[int] = None,
    discharge_way: Optional[str] = None,
    min_los: Optional[float] = None,
    max_los: Optional[float] = None,
    min_cost: Optional[float] = None,
    max_cost: Optional[float] = None,
) -> list[dict]:
    """病案明细全量导出（当前筛选条件）。"""
    records = await get_medical_records(
        month_key=month_key,
        dept_code=dept_code,
        keyword=keyword,
        has_surgery=has_surgery,
        discharge_way=discharge_way,
        min_los=min_los,
        max_los=max_los,
        min_cost=min_cost,
        max_cost=max_cost,
        page=1,
        page_size=5000,
    )
    return records["items"]


# =====================================================
# 医务监管指标报表（截图模式：指标类型 + 本期/上期/环比/标杆）
# =====================================================

# 费用控制指标定义
COST_CONTROL_INDICATORS = [
    {"name": "次均费用（元）", "type": "费用控制", "benchmark": 15008,
     "formula": "住院总费用 ÷ 出院人数"},
    {"name": "次均药费（元）", "type": "费用控制", "benchmark": 2239,
     "formula": "西药费 ÷ 出院人数"},
    {"name": "次均耗材费（元）", "type": "费用控制", "benchmark": 2588,
     "formula": "(治疗用一次性耗材 + 手术用一次性耗材) ÷ 出院人数"},
    {"name": "药占比（%）", "type": "费用控制", "benchmark": 0,
     "formula": "西药费 ÷ 住院总费用 × 100%", "is_ratio": True},
    {"name": "耗材占比（%）", "type": "费用控制", "benchmark": 0,
     "formula": "(治疗用+手术用一次性耗材) ÷ 住院总费用 × 100%", "is_ratio": True},
    {"name": "次均手术治疗费用（元）", "type": "费用控制", "benchmark": 0,
     "formula": "手术治疗费 ÷ 手术患者数", "surgery_denominator": True},
    {"name": "次均手术用一次性医用材料费用（元）", "type": "费用控制", "benchmark": 950,
     "formula": "手术用一次性医用材料费 ÷ 手术患者数", "surgery_denominator": True},
]

# 医疗服务/安全指标定义
MEDICAL_SERVICE_INDICATORS = [
    {"name": "病例数（例）", "type": "医疗服务", "benchmark": 1129,
     "formula": "出院患者总人数"},
    {"name": "出院患者微创手术占比（%）", "type": "医疗服务", "benchmark": 0,
     "formula": "微创手术例数 ÷ 手术例数 × 100%", "is_ratio": True},
    {"name": "出院患者四级手术占比（%）", "type": "医疗服务", "benchmark": 0,
     "formula": "四级手术例数 ÷ 手术例数 × 100%", "is_ratio": True},
    {"name": "I类切口手术部位感染率（%）", "type": "医疗安全", "benchmark": 0,
     "formula": "I类切口丙级愈合 ÷ I类切口手术台次 × 100%", "is_ratio": True},
]


async def _calc_period_stats(month_key: Optional[str]) -> dict:
    """计算指定月份的基础统计数据（查 v_drg_mr_wide 宽表兼容视图含费用字段）。"""
    where = ""
    args: list = []
    if month_key:
        where = " AND DATE_FORMAT(STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d'),'%Y-%m') = $1"
        args.append(month_key)

    # 基础统计 + 费用指标（从 v_drg_mr_wide 兼容视图查询）
    # QUOTA-018：avg_material_cost 是"治疗用 + 手术用"两项之和，改前写成 AVG(a + b)，
    # 23 列留空的病例整行退出均值（与 HQMS 同一处缺陷）；改用共用的 _mr_avg 逐项兜底。
    base = await db.fetchrow(f"""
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
    """, *args)

    # 微创手术数（使用 EXISTS 避免行膨胀）
    mvi_where = ""
    mvi_args: list = []
    if month_key:
        mvi_where = " AND DATE_FORMAT(STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d'),'%Y-%m') = $1"
        mvi_args.append(month_key)
    mvi_row = await db.fetchrow(f"""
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
    """, *mvi_args)
    minimal = int(mvi_row["cnt"]) if mvi_row else 0

    return {
        "total": int(base["total"]) if base["total"] else 0,
        "surgeries": int(base["surgeries"]) if base["surgeries"] else 0,
        "level4": int(base["level4"]) if base["level4"] else 0,
        "avg_cost": float(base["avg_cost"]) if base["avg_cost"] else None,
        "avg_drug_cost": float(base["avg_drug_cost"]) if base["avg_drug_cost"] else None,
        "avg_material_cost": float(base["avg_material_cost"]) if base["avg_material_cost"] else None,
        "avg_surgery_cost": float(base["avg_surgery_cost"]) if base["avg_surgery_cost"] else None,
        "avg_surgery_material_cost": float(base["avg_surgery_material_cost"]) if base["avg_surgery_material_cost"] else None,
        "minimal": minimal,
    }


def _cost_indicator_value(ind: dict, stats: dict) -> Optional[float]:
    """费用控制指标取值（本期与上期共用）。

    改前只有 surgery_denominator 分支用一串互相覆盖的 `prev_stats.get(...)` 赋 prev_value，
    比值分支与 else 分支直接写死 `prev_value = None` → 7 项里 5 项环比恒空，且本期与上期的
    取数表达式各写一遍，容易走偏。
    """
    if not stats:
        return None
    name = ind["name"]
    if ind.get("is_ratio"):
        avg_cost = stats.get("avg_cost")
        if not avg_cost:
            return None
        if "药占比" in name:
            return round((stats.get("avg_drug_cost") or 0) / avg_cost * 100, 2)
        if "耗材占比" in name:
            return round((stats.get("avg_material_cost") or 0) / avg_cost * 100, 2)
        return None
    # 次均类：更具体的名称先匹配（"次均手术治疗/次均手术用一次性" 与 "次均费用" 不能互吃）
    for key, col in (
        ("次均手术治疗", "avg_surgery_cost"),
        ("次均手术用一次性", "avg_surgery_material_cost"),
        ("次均耗材费", "avg_material_cost"),
        ("次均药费", "avg_drug_cost"),
        ("次均费用", "avg_cost"),
    ):
        if key in name:
            return stats.get(col)
    return None


async def get_cost_control_report(month_key: Optional[str] = None) -> dict:
    """费用控制指标报表：本期 vs 上期，含环比。"""
    current_stats = await _calc_period_stats(month_key)
    # QUOTA-008：上期 = 上一自然月。改前用 `strptime(month_key,"%Y-%m") - timedelta(days=30)`，
    # 3 月会算成 1 月（3/1 减 30 天 = 1/31）跳过 2 月，10 月算成 9 月正确纯属巧合；
    # 环比列因此拿的是"隔了一期"的数，与表头"上期"不符。
    prev_month = None
    if month_key:
        try:
            cur_dt = datetime.strptime(month_key, "%Y-%m")
            prev_month = (cur_dt.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
        except ValueError:
            pass
    prev_stats = await _calc_period_stats(prev_month) if prev_month else {}

    indicators = []
    for ind in COST_CONTROL_INDICATORS:
        value = _cost_indicator_value(ind, current_stats)
        prev_value = _cost_indicator_value(ind, prev_stats)

        # 环比计算
        mom_change = None
        if value is not None and prev_value is not None and prev_value != 0:
            mom_change = round((value - prev_value) / abs(prev_value) * 100, 2)

        indicators.append({
            "type": ind["type"],
            "name": ind["name"],
            "current_value": round(value, 2) if value is not None else None,
            "previous_value": round(prev_value, 2) if prev_value is not None else None,
            "same_period_value": None,
            "mom_change": mom_change,
            "benchmark": ind.get("benchmark"),
        })

    return {
        "period": {"current": month_key, "previous": prev_month},
        "total_cases": current_stats["total"],
        "indicators": indicators,
    }


async def get_medical_service_report(month_key: Optional[str] = None) -> dict:
    """医疗服务与安全指标报表。"""
    stats = await _calc_period_stats(month_key)

    indicators = []
    for ind in MEDICAL_SERVICE_INDICATORS:
        if "病例数" in ind["name"]:
            value = float(stats["total"])
        elif "微创手术占比" in ind["name"]:
            value = _pct(stats["minimal"], stats["surgeries"])
        elif "四级手术占比" in ind["name"]:
            value = _pct(stats["level4"], stats["surgeries"])
        elif "I类切口" in ind["name"]:
            # 简化：暂无I类切口数据源，暂返回0
            value = 0.0
        else:
            value = None

        indicators.append({
            "type": ind["type"],
            "name": ind["name"],
            "current_value": round(value, 2) if value is not None else None,
            "previous_value": None,
            "same_period_value": None,
            "mom_change": None,
            "benchmark": ind.get("benchmark"),
        })

    return {
        "period": {"current": month_key},
        "total_cases": stats["total"],
        "indicators": indicators,
    }


async def get_drg_structure_report(
    month_key: Optional[str] = None,
    status: str = "active",
    page: int = 1,
    page_size: int = 15,
) -> dict:
    """DRG疾病结构报表：已开展/未开展。"""
    offset = (page - 1) * page_size

    # QUOTA-034：`t_drg_group` 按 analysis_period 逐期存快照，改前两分支都不带期间条件，
    # 传 ?month_key=2025-06 只是把入参回显在 period 字段上，实际返回全部期间（同一 DRG 多行）。
    # 期间谓词与 LIMIT/OFFSET 共用一个 args，占位符编号按实参个数现算。
    args: list[Any] = []
    period_pred = ""
    if month_key:
        args.append(month_key)
        period_pred = " AND g.analysis_period = $1"
    ps_idx = len(args) + 1
    off_idx = len(args) + 2

    if status == "active":
        # 本院有病例的DRG。
        # QUOTA-029：改前 cc_mcc_type 从未 SELECT（t_drg_group 也没有该列）→ disease_type 恒 ""。
        # 取 t_drg_cn_drg（uk_drg_code 一对一，不会行膨胀）补 cc_mcc_type 与 mdc_name；
        # 原来的 t_drg_cn_catalog JOIN 只为拿 mdc_name，但该表唯一键含 manual_version，
        # 同一 drg_code 跨版本会成倍复制行（QUOTA-034），且 INNER JOIN 会让目录缺失的在组
        # DRG 整行消失——两处都由换表解决。
        rows = await db.fetch(f"""
            SELECT g.drg_code, g.drg_name, g.weight_total AS weight,
                   g.case_count, g.avg_length_of_stay, g.avg_cost,
                   g.risk_level,
                   g.mdc_code,
                   d.mdc_name,
                   d.cc_mcc_type
            FROM drg.t_drg_group g
            LEFT JOIN drg.t_drg_cn_drg d ON d.drg_code = g.drg_code AND d.is_deleted = 0
            WHERE g.is_deleted = 0{period_pred}
            ORDER BY g.weight_total DESC
            LIMIT ${ps_idx} OFFSET ${off_idx}
        """, *args, page_size, offset)

        total = await db.fetchval(
            f"SELECT COUNT(*) FROM drg.t_drg_group g WHERE g.is_deleted = 0{period_pred}",
            *args,
        )
        total = int(total or 0)
    else:
        # 本院无病例的DRG（按同一期间口径：该期无在组记录即视为未开展）
        d_period_pred = ""
        if month_key:
            d_period_pred = " AND g.analysis_period = $1"
        rows = await db.fetch(f"""
            SELECT d.drg_code, d.drg_name, w.weight_rw AS weight,
                   NULL AS case_count, NULL AS avg_length_of_stay,
                   NULL AS avg_cost, NULL AS risk_level,
                   d.mdc_code, m.mdc_name, d.cc_mcc_type
            FROM drg.t_drg_cn_drg d
            LEFT JOIN drg.t_drg_cn_drg_weight w ON w.drg_code = d.drg_code
            LEFT JOIN drg.t_drg_cn_mdc m ON m.mdc_code = d.mdc_code
            WHERE d.is_deleted = 0
              AND NOT EXISTS (
                SELECT 1 FROM drg.t_drg_group g
                WHERE g.drg_code = d.drg_code AND g.is_deleted = 0{d_period_pred}
              )
            ORDER BY d.drg_code
            LIMIT ${ps_idx} OFFSET ${off_idx}
        """, *args, page_size, offset)

        total = await db.fetchval(f"""
            SELECT COUNT(*) FROM drg.t_drg_cn_drg d
            WHERE d.is_deleted = 0
              AND NOT EXISTS (
                SELECT 1 FROM drg.t_drg_group g
                WHERE g.drg_code = d.drg_code AND g.is_deleted = 0{d_period_pred}
              )
        """, *args)
        if total is None:
            total = 0
        total = int(total)

    items = []
    for r in rows:
        risk_map = {1: "低风险", 2: "中风险", 3: "高风险"}
        items.append({
            "drg_code": r["drg_code"],
            "drg_name": r["drg_name"],
            "weight": float(r["weight"]) if r["weight"] else None,
            "disease_type": r.get("cc_mcc_type") or "",
            "total_weight": float(r["weight"]) if r["weight"] else None,
            "case_count": int(r["case_count"]) if r["case_count"] else 0,
            "avg_los": round(float(r["avg_length_of_stay"]), 2) if r["avg_length_of_stay"] else None,
            "avg_cost": round(float(r["avg_cost"]), 2) if r["avg_cost"] else None,
            "risk_level": risk_map.get(int(r["risk_level"]), "未知") if r["risk_level"] else "未知",
        })

    return {
        "period": month_key,
        "status": status,
        "total": total,
        "items": items,
    }


async def export_indicators_report(report_type: str, month_key: Optional[str] = None) -> list[dict]:
    """通用导出：返回扁平化数据列表。"""
    if report_type == "cost_control":
        result = await get_cost_control_report(month_key)
        return [
            {
                "指标类型": ind["type"],
                "指标名称": ind["name"],
                "本期值": ind["current_value"],
                "上期值": ind["previous_value"],
                "环比(%)": ind["mom_change"],
                "标杆值": ind["benchmark"],
            }
            for ind in result["indicators"]
        ]
    elif report_type == "medical_service":
        result = await get_medical_service_report(month_key)
        return [
            {
                "指标类型": ind["type"],
                "指标名称": ind["name"],
                "本期值": ind["current_value"],
                "标杆值": ind["benchmark"],
            }
            for ind in result["indicators"]
        ]
    elif report_type in ("drg_active", "drg_inactive"):
        # 导出需全量：page_size 传大值绕过默认分页（默认 15 仅适合页面展示）
        result = await get_drg_structure_report(
            month_key, status=report_type.replace("drg_", ""), page_size=1_000_000
        )
        return [
            {
                "DRG编码": it["drg_code"],
                "DRG名称": it["drg_name"],
                "权重": it["weight"],
                "病例数": it["case_count"],
                "例均住院日": it["avg_los"],
                "例均费用": it["avg_cost"],
                "风险等级": it["risk_level"],
            }
            for it in result["items"]
        ]
    elif report_type == "hqms_single_disease":
        result = await get_hqms_single_disease_report(month_key)
        return [
            {
                "病种编码": it["disease_code"],
                "病种": it["disease"],
                "例数": it["total"],
                "死亡数": it["deaths"],
                "死亡率(%)": it["mortality_ratio"],
                "平均住院日": it["avg_los"],
                "次均费用(元)": it["avg_cost"],
                "次均药费(元)": it["avg_drug"],
                "次均耗材费(元)": it["avg_material"],
                "药占比(%)": it["drug_ratio"],
                "耗材占比(%)": it["material_ratio"],
                "抗菌药物使用例数": it["antibiotic_used"],
                "抗菌药物使用率(%)": it["antibiotic_ratio"],
            }
            for it in result["items"]
        ]
    return []


# ============================================================
# HQMS 单病种质量报表（规则表 drg.t_drg_hqms_single_disease）
# ============================================================

# 数值列清洗与分项求和片段见文件头的 `_mr_num / _mr_any / _mr_comp_sum / _mr_avg`
# （v_drg_mr_wide 别名 mr，费用控制报表与本报表共用同一套口径）。



def _hqms_pct(num: Any, den: Any) -> Optional[float]:
    """百分比：分母为 0/NULL 时返回 None。"""
    if num is None or den is None or int(den) == 0:
        return None
    return round(int(num) / int(den) * 100, 2)


async def get_hqms_single_disease_report(month_key: Optional[str] = None) -> dict:
    """HQMS 单病种质量：按 HQMS 单病种目录表（drg.t_drg_hqms_single_disease）
    做 ICD 编码前缀精确匹配，字段口径与 bern-drg「单病种(术中)质量」一致。

    匹配规则（与 HQMS 目录 seed 数据配套）：
    - icd_dx 非空：出院主要诊断编码 LIKE '前缀%'
    - icd_oper 非空：主要手术操作编码 LIKE '前缀%'
    - exclude_dx 非空：出院主要诊断编码 NOT LIKE '排除前缀%'
    - age_from/age_to：年龄（岁）区间约束
    """
    where = ""
    args: list = []
    if month_key:
        where = " AND DATE_FORMAT(STR_TO_DATE(mr.`出院时间`,'%Y/%m/%d'),'%Y-%m') = $1"
        args.append(month_key)

    rules_cte = """
        SELECT disease_code, disease_name, 'HQMS' AS system_name,
               icd_dx, icd_oper, exclude_dx, age_from, age_to
        FROM drg.t_drg_hqms_single_disease WHERE is_deleted = 0
          AND (icd_dx IS NOT NULL OR icd_oper IS NOT NULL)
    """

    rows = await db.fetch(f"""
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
    """, *args)

    def _f(row: Any, key: str) -> Optional[float]:
        v = row[key]
        return round(float(v), 2) if v is not None else None

    items = [{
        "disease_code": r["disease_code"],
        "disease": r["disease_name"],
        "system": r["system_name"],
        "total": int(r["total"]),
        "deaths": int(r["deaths"]),
        "antibiotic_used": int(r["antibiotic_used"]),
        "mortality_ratio": _hqms_pct(r["deaths"], r["total"]),
        "avg_los": _f(r, "avg_los"),
        "avg_cost": _f(r, "avg_cost"),
        "avg_drug": _f(r, "avg_drug"),
        "avg_material": _f(r, "avg_material"),
        "drug_ratio": _f(r, "drug_ratio"),
        "material_ratio": _f(r, "material_ratio"),
        "antibiotic_ratio": _hqms_pct(r["antibiotic_used"], r["total"]),
    } for r in rows]

    return {"month_key": month_key,
            "total_cases": sum(i["total"] for i in items), "items": items}
