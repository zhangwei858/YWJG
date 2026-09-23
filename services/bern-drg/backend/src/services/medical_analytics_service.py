"""运营决策中心服务：全院监测总览、筛选字典。

设计稿 task-009 §C 后端 API。
全部 SQL 原生参数化；金额/比例统一 round 到 2 位小数；数值脏数据在视图中已置 NULL。
"""
from __future__ import annotations

import logging
import re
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
    FROM v_drg_mr_wide mr
    LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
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
    FROM v_drg_mr_wide mr
    LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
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
    FROM v_drg_mr_wide mr
    LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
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


def _p90_sql(where: str = "") -> str:
    """P90 标量子查询：MySQL 无 PERCENTILE_CONT，按 PG 连续分位数定义取
    rn = 0.9*(n-1)+1 处相邻两名的均值。"""
    return ("(SELECT AVG(t.total_cost) FROM ("
            "SELECT total_cost, ROW_NUMBER() OVER (ORDER BY total_cost) AS rn, "
            f"COUNT(*) OVER () AS n FROM medical_record_fact WHERE total_cost IS NOT NULL{where}) t "
            "WHERE t.rn IN (FLOOR(0.9 * (t.n - 1) + 1), CEIL(0.9 * (t.n - 1) + 1)))")


def _pct(numerator: Any, denominator: Any) -> float:
    """比例计算：分母为 0 时返回 0，结果 round 2 位小数。"""
    try:
        n, d = float(numerator), float(denominator)
    except (TypeError, ValueError):
        return 0.0
    return round(n / d * 100, 2) if d else 0.0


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
    # 过滤条件：参数化，从 $1 开始
    where = ""
    args: list[str] = []
    if month_start:
        where += " AND month_key >= $1"
        args.append(month_start)
    if month_end:
        where += " AND month_key <= $2"
        args.append(month_end)
    if dept_code:
        where += " AND dept_code = $3"
        args.append(dept_code)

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
            FROM medical_record_fact f
            WHERE 1 = 1 {where}
        ),
        mvi AS (
            SELECT f.id,
                   COUNT(DISTINCT s.id) AS is_minimal
            FROM filtered f
            LEFT JOIN t_drg_surgery_catalog s
                ON s.is_minimally_invasive = 1 AND s.is_deleted = 0
                AND (s.procedure_name = f.surgery_name OR s.procedure_code = f.surgery_code)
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
        gender_age_where += " AND month_key >= $1"
        gender_age_args.append(month_start)
    if month_end:
        gender_age_where += " AND month_key <= $2"
        gender_age_args.append(month_end)
    if dept_code:
        gender_age_where += " AND dept_code = $3"
        gender_age_args.append(dept_code)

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
            FROM medical_record_fact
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
        FROM medical_record_fact f
        JOIN t_drg_dept_dict d ON d.dept_code = f.dept_code AND d.is_deleted = 0
        WHERE 1 = 1 {where}
        GROUP BY d.dept_code, d.dept_name
        ORDER BY discharges DESC
        """,
        *args,
    )
    month_rows = await db.fetch(
        f"""
        SELECT DISTINCT month_key FROM medical_record_fact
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
# 费用构成列映射：显示名 -> medical_record 中文列名
COST_BREAKDOWN_COLS = [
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

# DRG 入组推理语义映射：诊断关键词 → MDC（启发式，非精确分组）
DIAGNOSIS_MDC_MAP: list[tuple[list[str], str]] = [
    (["脑梗死", "脑出血", "脑卒中", "卒中", "癫痫", "脑血管", "帕金森", "脑炎", "神经"], "MDCB"),
    (["心肌梗死", "心绞痛", "冠心病", "心衰", "心力衰竭", "心律失常", "高血压", "房颤"], "MDCF"),
    (["肺炎", "哮喘", "支气管", "肺", "呼吸"], "MDCE"),
    (["骨折", "关节", "腰椎", "脊柱", "椎", "骨"], "MDCI"),
    (["白内障", "青光眼", "视网膜", "眼"], "MDCC"),
    (["阑尾炎", "胆囊", "胰腺", "胃", "肠", "肝", "胆", "消化"], "MDCG"),
    (["糖尿病", "甲状腺", "内分泌"], "MDCK"),
    (["肾", "输尿管", "膀胱", "前列腺", "尿路"], "MDCL"),
    (["妊娠", "分娩", "剖宫产", "产科"], "MDCO"),
    (["新生儿", "早产儿"], "MDCP"),
]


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
            SELECT 1 FROM medical_record_fact f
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
        FROM medical_record_fact f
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


async def get_disease_group_detail(dx_code: str) -> dict:
    """病组详情：基本信息 + 月度趋势 + 科室分布 + 费用构成。"""
    base = await db.fetchrow(
        """
        SELECT dx_code, dx_name, case_count, avg_los, avg_cost,
               death_count, surgery_count, dept_count
        FROM (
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
    FROM v_drg_mr_wide mr
    LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
    WHERE mr.`出院时间` REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$') fact
    WHERE dx_code IS NOT NULL
    GROUP BY dx_code, dx_name
) disease_stats
        WHERE dx_code = $1
        """,
        dx_code,
    )
    if base is None:
        raise ValueError(f"病组不存在: {dx_code}")

    # 月度趋势（该病组按月聚合，与列表页口径一致：排除 dx_name IS NOT NULL AND dx_name <> '-' 行）
    monthly_rows = await db.fetch(
        """
        SELECT month_key,
               COUNT(*) AS case_count,
               ROUND(AVG(los_days), 1) AS avg_los,
               ROUND(AVG(total_cost), 0) AS avg_cost,
               COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS death_count
        FROM medical_record_fact
        WHERE dx_code = $1 AND dx_name IS NOT NULL AND dx_name <> '-'
        GROUP BY month_key
        ORDER BY month_key
        """,
        dx_code,
    )
    monthly = [
        {
            "month": r["month_key"],
            "case_count": int(r["case_count"]),
            "avg_los": _to_float(r["avg_los"]),
            "avg_cost": _to_float(r["avg_cost"]),
            "death_count": int(r["death_count"]),
        }
        for r in monthly_rows
    ]

    # 科室分布（排除 dx_name='-' 行，与列表口径一致）
    dept_rows = await db.fetch(
        """
        SELECT dept_code, dept_name, COUNT(*) AS case_count
        FROM medical_record_fact
        WHERE dx_code = $1 AND dx_name IS NOT NULL AND dx_name <> '-'
        GROUP BY dept_code, dept_name
        ORDER BY case_count DESC
        """,
        dx_code,
    )
    dept_distribution = [
        {"dept_code": r["dept_code"], "dept_name": r["dept_name"], "case_count": int(r["case_count"])}
        for r in dept_rows
    ]

    # 费用构成（medical_record 宽表，均值，CASE 正则保护脏数据）
    select_parts = [
        f"ROUND(AVG(CASE WHEN `{col}` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN `{col}` END), 2) AS `c{i}`"
        for i, (_, col) in enumerate(COST_BREAKDOWN_COLS)
    ]
    cost_row = await db.fetchrow(
        f"""
        SELECT {", ".join(select_parts)}
        FROM v_drg_mr_wide
        WHERE `出院主要诊断编码` = $1
        """,
        dx_code,
    )
    cost_breakdown = [
        {
            "name": name,
            "value": _to_float(cost_row[f"c{i}"]),
        }
        for i, (name, _) in enumerate(COST_BREAKDOWN_COLS)
    ]

    return {
        "dx_code": base["dx_code"],
        "dx_name": base["dx_name"],
        "case_count": int(base["case_count"]),
        "avg_los": _to_float(base["avg_los"]),
        "avg_cost": _to_float(base["avg_cost"]),
        "death_count": int(base["death_count"]),
        "death_rate": _pct(base["death_count"], base["case_count"]),
        "surgery_count": int(base["surgery_count"]),
        "dept_count": int(base["dept_count"]),
        "monthly": monthly,
        "dept_distribution": dept_distribution,
        "cost_breakdown": cost_breakdown,
    }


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
    FROM v_drg_mr_wide mr
    LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
    WHERE mr.`出院时间` REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$') fact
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
        FROM medical_record_fact f
        WHERE EXISTS (
            SELECT 1 FROM t_drg_surgery_catalog s
            WHERE s.is_minimally_invasive = 1 AND s.is_deleted = 0
              AND (s.procedure_name = f.surgery_name OR s.procedure_code = f.surgery_code)
        ){mvi_where}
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


async def get_drg_inference(
    diagnosis_code: Optional[str] = None,
    diagnosis_name: Optional[str] = None,
    limit: int = 10,
) -> dict:
    """DRG 入组推理：按诊断名称关键词在 t_drg_cn_catalog 中模糊匹配候选组。

    匹配策略：① 诊断名子串命中 drg/adrg/mdc 名称；② 语义映射（诊断关键词 → MDC）兜底。
    属于"入组推理/建议"而非精确分组器，前端需加提示。
    """
    if not diagnosis_code and not diagnosis_name:
        return {
            "matched": [],
            "message": "请输入诊断编码或名称进行推理",
        }

    # 取诊断名称（优先入参名称，否则按编码查病案主要诊断）
    name = (diagnosis_name or "").strip()
    if not name and diagnosis_code:
        row = await db.fetchrow(
            """
            SELECT dx_name FROM (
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
    FROM v_drg_mr_wide mr
    LEFT JOIN t_drg_dept_dict d ON d.dept_code = mr.`出院科别` AND d.is_deleted = 0
    WHERE mr.`出院时间` REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$') fact
    WHERE dx_code IS NOT NULL
    GROUP BY dx_code, dx_name
) disease_stats
            WHERE dx_code = $1 LIMIT 1
            """,
            diagnosis_code,
        )
        name = row["dx_name"] if row else ""

    if not name:
        return {"matched": [], "message": f"未找到诊断编码 {diagnosis_code} 对应的诊断名称"}

    matches: list[dict] = []
    seen: set[tuple[str, str]] = set()

    def _collect(rows: list[Any], reason: str) -> None:
        for r in rows:
            key = (r["drg_code"], r["adrg_code"])
            if key in seen:
                continue
            seen.add(key)
            matches.append({
                "drg_code": r["drg_code"],
                "drg_name": r["drg_name"],
                "adrg_code": r["adrg_code"],
                "adrg_name": r["adrg_name"],
                "mdc_code": r["mdc_code"],
                "mdc_name": r["mdc_name"],
                "specialty": r["specialty"],
                "match_reason": reason,
            })
            if len(matches) >= limit:
                return

    # ① 诊断名子串命中目录名称（拆词提升命中率）
    terms = [t.strip() for t in re.split(r"[,，、\s]+", name) if t.strip()][:3] or [name[:8]]
    for term in terms:
        if len(matches) >= limit:
            break
        rows = await db.fetch(
            """
            SELECT drg_code, drg_name, adrg_code, adrg_name, mdc_code, mdc_name, specialty
            FROM t_drg_cn_catalog
            WHERE is_active = 1 AND is_deleted = 0
              AND (drg_name LIKE $1 OR adrg_name LIKE $1 OR mdc_name LIKE $1)
            ORDER BY drg_code
            LIMIT $2
            """,
            f"%{term}%",
            limit - len(matches),
        )
        _collect(rows, f"目录名称含诊断关键词「{term}」")

    # ② 语义映射兜底：诊断关键词 → MDC
    if len(matches) < limit:
        mdc_hits = [mdc for keywords, mdc in DIAGNOSIS_MDC_MAP if any(kw in name for kw in keywords)]
        if mdc_hits:
            rows = await db.fetch(
                """
                SELECT drg_code, drg_name, adrg_code, adrg_name, mdc_code, mdc_name, specialty
                FROM t_drg_cn_catalog
                WHERE is_active = 1 AND is_deleted = 0 AND mdc_code = $1
                ORDER BY drg_code
                LIMIT $2
                """,
                mdc_hits[0],
                limit - len(matches),
            )
            _collect(rows, f"语义映射：诊断归入 {rows[0]['mdc_name'] if rows else mdc_hits[0]}")

    return {"matched": matches[:limit], "message": "" if matches else "未匹配到候选 DRG 组，请调整诊断名称"}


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


async def get_guokao(month_key: Optional[str] = None) -> dict:
    """国考指标总览：从 t_drg_perf_ind 读取定义，对可计算指标实时计算。"""
    # 1. 读取所有指标定义
    rows = await db.fetch(
        """
        SELECT indicator_code, indicator_name, indicator_type,
               is_national, unit, formula, data_source, notes,
               orientation, sort_order
        FROM t_drg_perf_ind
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
        FROM medical_record_fact f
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
        FROM medical_record_fact f
        WHERE 1=1 {where}
          AND EXISTS (
            SELECT 1 FROM t_drg_surgery_catalog s
            WHERE s.is_minimally_invasive = 1 AND s.is_deleted = 0
              AND (s.procedure_name = f.surgery_name OR s.procedure_code = f.surgery_code)
          )
        """,
        *args,
    )
    minimal = int(mvi_row["minimal"]) if mvi_row["minimal"] else 0
    
    # 低风险死亡率（近似）
    low_risk_row = await db.fetchrow(
        f"""
        SELECT
            COALESCE(SUM(CASE WHEN dx_name REGEXP $1 THEN 1 ELSE 0 END), 0) AS low_risk_total,
            COALESCE(SUM(CASE WHEN is_death AND dx_name REGEXP $1 THEN 1 ELSE 0 END), 0) AS low_risk_deaths
        FROM medical_record_fact f
        WHERE 1=1 {where}
        """,
        LOW_RISK_KEYWORDS,
        *args,
    )
    low_risk_total = int(low_risk_row["low_risk_total"]) if low_risk_row["low_risk_total"] else 0
    low_risk_deaths = int(low_risk_row["low_risk_deaths"]) if low_risk_row["low_risk_deaths"] else 0
    low_risk_death_rate = _pct(low_risk_deaths, low_risk_total)
    
    # 单病种质量控制（近似：命中单病种目录的病例中死亡数为0的比例）
    single_disease_row = await db.fetchrow(
        f"""
        SELECT
            COUNT(*) AS total_sd,
            COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS sd_deaths
        FROM medical_record_fact f
        WHERE 1=1 {where}
          AND EXISTS (
            SELECT 1 FROM t_drg_single_disease sd
            WHERE sd.is_deleted = 0
              AND (f.dx_name LIKE '%' || sd.keywords || '%')
          )
        """,
        *args,
    )
    sd_total = int(single_disease_row["total_sd"]) if single_disease_row["total_sd"] else 0
    sd_deaths = int(single_disease_row["sd_deaths"]) if single_disease_row["sd_deaths"] else 0
    single_disease_rate = _pct(sd_total - sd_deaths, sd_total)
    
    # 3. 构建指标列表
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
            if method == "surgery_rate":
                value = _pct(surgeries, total)
                status = "达标" if value >= 50 else "未达标"
            elif method == "minimally_invasive_rate":
                value = _pct(minimal, surgeries)
                status = "达标" if value >= 10 else "未达标"
            elif method == "level4_rate":
                value = _pct(level4, surgeries)
                status = "达标" if value >= 4 else "未达标"
            elif method == "day_surgery_rate":
                value = _pct(day_surgery, total)
                status = "达标" if value >= 10 else "未达标"
            elif method == "avg_los":
                value = avg_los
                status = "达标" if value and value <= 9.5 else "未达标"
            elif method == "low_risk_death_rate":
                value = low_risk_death_rate
                status = "达标" if value <= 5 else "未达标"
            elif method == "single_disease_rate":
                value = single_disease_rate
                status = "达标" if value >= 95 else "未达标"
        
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
        FROM t_drg_perf_ind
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
        # 月度趋势
        monthly_rows = await db.fetch(
            """
            SELECT month_key,
                   COUNT(*) AS total,
                   COALESCE(SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END), 0) AS surgeries,
                   COALESCE(SUM(CASE WHEN surgery_level = '4' THEN 1 ELSE 0 END), 0) AS level4,
                   COALESCE(SUM(CASE WHEN day_surgery = '1' THEN 1 ELSE 0 END), 0) AS day_surgery,
                   ROUND(AVG(los_days), 1) AS avg_los
            FROM medical_record_fact
            GROUP BY month_key
            ORDER BY month_key
            """
        )
        
        method = COMPUTABLE_INDICATORS[indicator_code]
        for r in monthly_rows:
            total = int(r["total"]) if r["total"] else 0
            surgeries = int(r["surgeries"]) if r["surgeries"] else 0
            level4 = int(r["level4"]) if r["level4"] else 0
            day_surgery = int(r["day_surgery"]) if r["day_surgery"] else 0
            avg_los = float(r["avg_los"]) if r["avg_los"] else None
            
            value = None
            if method == "surgery_rate":
                value = _pct(surgeries, total)
            elif method == "level4_rate":
                value = _pct(level4, surgeries)
            elif method == "day_surgery_rate":
                value = _pct(day_surgery, total)
            elif method == "avg_los":
                value = avg_los
            
            result["monthly"].append({
                "month": r["month_key"],
                "value": value,
            })
        
        # 科室分布
        dept_rows = await db.fetch(
            """
            SELECT dept_code, dept_name, COUNT(*) AS cnt
            FROM medical_record_fact
            GROUP BY dept_code, dept_name
            ORDER BY cnt DESC
            LIMIT 10
            """
        )
        result["dept_distribution"] = [
            {"dept_code": r["dept_code"], "dept_name": r["dept_name"], "count": int(r["cnt"])}
            for r in dept_rows
        ]
    
    return result


# =====================================================
# task-013: 单病种质量
# =====================================================

# 单病种列表排序字段白名单
SINGLE_DISEASE_SORTS = {"case_count", "avg_los", "avg_cost", "death_rate"}

# 系统分类列表（含前端显示名）
SYSTEM_CATEGORIES = [
    ("心血管", "心血管系统"),
    ("神经", "神经系统"),
    ("呼吸", "呼吸系统"),
    ("消化", "消化系统"),
    ("肾脏", "肾脏/泌尿系统"),
    ("骨科", "骨科"),
    ("妇产科", "妇产科"),
    ("内分泌", "内分泌系统"),
    ("肿瘤", "肿瘤"),
    ("眼科", "眼科"),
    ("儿科", "儿科"),
    ("重症", "重症"),
    ("其他", "其他"),
]


async def get_single_diseases(
    system_name: Optional[str] = None,
    keyword: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    sort: str = "case_count",
    order: str = "desc",
    only_with_cases: bool = False,
) -> dict:
    """单病种列表：基于 t_drg_single_disease join MEDICAL_RECORD_FACT 聚合。"""
    # 排序白名单
    sort_col = sort if sort in SINGLE_DISEASE_SORTS else "case_count"
    order_dir = "ASC" if order == "asc" else "DESC"

    # 系统筛选
    where_conditions = ["1=1"]
    args: list[str] = []
    if system_name:
        where_conditions.append(f"sd.system_name = ${len(args) + 1}")
        args.append(system_name)
    if keyword:
        # 关键词拆分为逗号分隔词组，每个词用 LIKE 模糊匹配诊断名称（MySQL LIKE 本身不区分大小写）
        terms = [t.strip() for t in keyword.split(",") if t.strip()]
        if terms:
            ilike_clauses = []
            for i, term in enumerate(terms):
                arg_idx = len(args) + 1
                ilike_clauses.append(f"f.dx_name LIKE ${arg_idx}")
                args.append(f"%{term}%")
            where_conditions.append(f"({' OR '.join(ilike_clauses)})")

    where_clause = " AND ".join(where_conditions)

    # 系统分类统计（系统名称 + 病种数）
    system_rows = await db.fetch(
        """
        SELECT system_name, COUNT(*) AS disease_count
        FROM t_drg_single_disease
        WHERE is_deleted = 0
        GROUP BY system_name
        ORDER BY system_name
        """
    )
    systems = [{"system_name": r["system_name"], "disease_count": int(r["disease_count"])} for r in system_rows]

    # 主查询：LEFT JOIN 确保无病例的病种也返回（case_count=0）
    # 用 LEFT JOIN 病案宽视图 + GROUP BY 聚合每个病种的病例数
    total = await db.fetchval(
        f"""
        SELECT COUNT(*) FROM t_drg_single_disease sd
        WHERE sd.is_deleted = 0
          AND {" AND ".join(where_conditions)}
        """,
        *args,
    )
    total = int(total or 0)

    # 过滤无病例病种（可选）
    if only_with_cases:
        # 用子查询统计：只计算有病例匹配的病种
        # 构建关键词 LIKE 条件
        if terms:
            keyword_clauses = []
            for term in terms:
                arg_idx = len(args) + 1
                keyword_clauses.append(f"f.dx_name LIKE ${arg_idx}")
                args.append(f"%{term}%")
            keyword_where = "(" + " OR ".join(keyword_clauses) + ")"
        else:
            keyword_where = "1=1"

        # 构造主查询的 WHERE（过滤条件 + 关键词）
        filtered_conditions = [wc for wc in where_conditions if wc != '1=1']
        if keyword_where != "1=1":
            filtered_conditions.append(keyword_where)
        combined_filter = " AND ".join(filtered_conditions) if filtered_conditions else "1=1"

        # 重新计算总数（仅含有病例的病种）
        total = await db.fetchval(
            f"""
            SELECT COUNT(*) FROM t_drg_single_disease sd
            WHERE sd.is_deleted = 0
              AND EXISTS (
                SELECT 1 FROM medical_record_fact f
                WHERE f.dx_name LIKE '%' || sd.keywords || '%'
                  AND {combined_filter}
              )
            """,
            *args,
        )
        total = int(total or 0)

    offset = max(0, (page - 1) * page_size)
    rows = await db.fetch(
        f"""
        SELECT
            sd.disease_code,
            sd.disease_name,
            sd.system_name,
            sd.keywords,
            COUNT(f.id) AS case_count,
            ROUND(AVG(f.los_days), 1) AS avg_los,
            ROUND(AVG(f.total_cost), 0) AS avg_cost,
            COALESCE(SUM(CASE WHEN f.is_death THEN 1 ELSE 0 END), 0) AS death_count
        FROM t_drg_single_disease sd
        LEFT JOIN medical_record_fact f ON f.dx_name LIKE '%' || sd.keywords || '%'
            AND {" AND ".join(where_conditions)}
        WHERE sd.is_deleted = 0
        GROUP BY sd.disease_code, sd.disease_name, sd.system_name, sd.keywords
        ORDER BY {sort_col} {order_dir}, sd.disease_name
        LIMIT ${len(args) + 1} OFFSET ${len(args) + 2}
        """,
        *args,
        page_size,
        offset,
    )

    items = []
    for r in rows:
        case_count = int(r["case_count"])
        death_count = int(r["death_count"])
        pass_rate = _pct(case_count - death_count, case_count)
        items.append({
            "disease_code": r["disease_code"],
            "disease_name": r["disease_name"],
            "system_name": r["system_name"],
            "case_count": case_count,
            "avg_los": _to_float(r["avg_los"]),
            "avg_cost": _to_float(r["avg_cost"]),
            "death_count": death_count,
            "death_rate": _pct(death_count, case_count),
            "pass_rate": pass_rate,
        })

    return {"total": total, "systems": systems, "items": items}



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
        # has_surgery 列是 TINYINT(1)，绑定 bool 由 sqlbind 转 1/0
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
        f"SELECT COUNT(*) FROM medical_record_fact WHERE 1=1 {where}",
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
        FROM medical_record_fact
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


async def get_records_export(
    month_key: Optional[str] = None,
    dept_code: Optional[str] = None,
    keyword: Optional[str] = None,
    has_surgery: Optional[int] = None,
    discharge_way: Optional[str] = None,
    min_los: Optional[float] = None,
    max_los: Optional[float] = None,
    min_cost: Optional[float] = None,
    max_cost: Optional[float] = None,
    page_size: int = 5000,
) -> list[dict]:
    """全量导出：与 get_records 同参数但返回完整数组（无分页）。"""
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
        # has_surgery 列是 TINYINT(1)，绑定 bool 由 sqlbind 转 1/0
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

    rows = await db.fetch(
        f"""
        SELECT id, id AS patient_no, dept_name, dx_code, dx_name,
               surgery_name, surgery_level, los_days, total_cost, self_pay,
               discharge_way, discharge_date, gender, age, pay_way, admission_way,
               record_quality
        FROM medical_record_fact
        WHERE 1=1 {where}
        ORDER BY discharge_date DESC
        LIMIT ${idx}
        """,
        *args,
        page_size,
    )
    return [
        {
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
        }
        for r in rows
    ]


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
        where += " AND month_key = $1"
        args.append(month_key)
    if dept_code:
        where += " AND dept_code = $1"
        args.append(dept_code)
    
    p90_threshold = None  # 高额判定直接在 SQL 里用 P90 子查询，无需单独取阈值
    
    # 汇总统计（使用子查询获取 P90，避免参数占位符冲突）
    row = await db.fetchrow(
        f"""
        SELECT
            COUNT(*) AS total_cases,
            COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS death_count,
            COALESCE(SUM(CASE WHEN is_noncompliant THEN 1 ELSE 0 END), 0) AS noncompliant_count,
            COALESCE(SUM(CASE WHEN los_days >= 60 THEN 1 ELSE 0 END), 0) AS long_stay_count,
            COALESCE(SUM(CASE WHEN total_cost > {_p90_sql(where)} THEN 1 ELSE 0 END), 0) AS high_cost_count,
            COALESCE(SUM(CASE WHEN is_death OR is_noncompliant THEN 1 ELSE 0 END), 0) AS replan_count,
            COALESCE(SUM(CASE WHEN record_quality = '甲' THEN 1 ELSE 0 END), 0) AS quality_jia,
            COALESCE(SUM(CASE WHEN record_quality = '乙' THEN 1 ELSE 0 END), 0) AS quality_yi,
            COALESCE(SUM(CASE WHEN record_quality = '丙' THEN 1 ELSE 0 END), 0) AS quality_bing,
            COALESCE(SUM(CASE WHEN record_quality IS NULL OR record_quality = '' THEN 1 ELSE 0 END), 0) AS quality_unrated
        FROM medical_record_fact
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
        "high_cost_threshold": p90_threshold,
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
    
    where = " AND ".join(where_clauses)
    
    # 计算总数
    count_sql = f"SELECT COUNT(*) AS cnt FROM medical_record_fact WHERE {where}"
    total_row = await db.fetchrow(count_sql, *args)
    total = int(total_row["cnt"]) if total_row["cnt"] else 0

    # 计算 P90 阈值（用于 high_cost 过滤）
    p90_row = await db.fetchrow(f"SELECT {_p90_sql()} AS p90")
    p90_threshold = float(p90_row["p90"]) if p90_row and p90_row["p90"] is not None else None

    # 查询数据（始终返回全部病例，alert_type 过滤在 Python 端按 p90_threshold 判断 high_cost）
    offset = (page - 1) * page_size

    rows = await db.fetch(
        f"""
        SELECT id, id AS patient_no, dept_name, dx_name, los_days, total_cost,
               discharge_way, discharge_date, gender, age,
               is_death, is_noncompliant
        FROM medical_record_fact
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
        # 跳过不匹配的 alert_type
        if alert_type != "all":
            match = False
            if alert_type == "death" and r["is_death"]:
                match = True
            elif alert_type == "noncompliant" and r["is_noncompliant"]:
                match = True
            elif alert_type == "long_stay" and r["los_days"] and r["los_days"] >= 60:
                match = True
            elif alert_type == "high_cost" and r["total_cost"] and p90_threshold and float(r["total_cost"]) > p90_threshold:
                match = True
            elif alert_type == "replan" and (r["is_death"] or r["is_noncompliant"]):
                match = True
            if not match:
                continue

        alert_types = []
        if r["is_death"]:
            alert_types.append("death")
        if r["is_noncompliant"]:
            alert_types.append("noncompliant")
        if r["los_days"] and r["los_days"] >= 60:
            alert_types.append("long_stay")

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
    rows = await db.fetch(
        f"""
        SELECT month_key,
               COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS deaths,
               COALESCE(SUM(CASE WHEN is_noncompliant THEN 1 ELSE 0 END), 0) AS noncompliant,
               COALESCE(SUM(CASE WHEN los_days >= 60 THEN 1 ELSE 0 END), 0) AS long_stay,
               COALESCE(SUM(CASE WHEN total_cost > $1 THEN 1 ELSE 0 END), 0) AS high_cost,
            COALESCE(SUM(CASE WHEN is_death OR is_noncompliant THEN 1 ELSE 0 END), 0) AS replan
        FROM medical_record_fact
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
    return {"trends": trends}


# =====================================================
# task-013: 单病种质量监测
# =====================================================


async def get_single_diseases(
    system_name: Optional[str] = None,
    keyword: Optional[str] = None,
    page: int = 1,
    page_size: int = 15,
    sort: str = "case_count",
    order: str = "desc",
    show_only_with_cases: bool = False,
) -> dict:
    """单病种列表。"""
    sort_whitelist = {"case_count", "avg_los", "avg_cost", "death_rate"}
    sort_col = sort if sort in sort_whitelist else "case_count"
    order_dir = "ASC" if order == "asc" else "DESC"
    
    where_clauses = ["sd.is_deleted = 0"]
    args: list[Any] = []
    idx = 1
    
    if system_name:
        where_clauses.append(f"sd.system_name = ${idx}")
        args.append(system_name)
        idx += 1
    
    base_sql = f"""
        SELECT sd.disease_code, sd.disease_name, sd.system_name,
               COALESCE(SUM(CASE WHEN f.dx_name IS NOT NULL THEN 1 ELSE 0 END), 0) AS case_count,
               ROUND(AVG(f.los_days), 1) AS avg_los,
               ROUND(AVG(f.total_cost), 0) AS avg_cost,
               COALESCE(SUM(CASE WHEN f.is_death THEN 1 ELSE 0 END), 0) AS death_count
        FROM t_drg_single_disease sd
        LEFT JOIN medical_record_fact f ON f.dx_name IS NOT NULL
            AND EXISTS (
                SELECT 1 FROM JSON_TABLE(
                    CONCAT('["', REPLACE(sd.keywords, ',', '","'), '"]'),
                    '$[*]' COLUMNS(kw VARCHAR(512) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci PATH '$')
                ) AS jt
                WHERE f.dx_name LIKE '%' || TRIM(jt.kw) || '%'
            )
        WHERE {' AND '.join(where_clauses)}
        GROUP BY sd.disease_code, sd.disease_name, sd.system_name
        ORDER BY `case_count` {order_dir}, sd.disease_code
    """
    
    # 总数（含无病例的）
    total_sql = f"SELECT COUNT(*) AS cnt FROM t_drg_single_disease WHERE is_deleted = 0"
    if system_name:
        total_sql += f" AND system_name = ${idx}"
        args.append(system_name)
    total_row = await db.fetchrow(total_sql, *args)
    total = int(total_row["cnt"]) if total_row["cnt"] else 0
    
    offset = (page - 1) * page_size
    rows = await db.fetch(f"{base_sql} LIMIT ${idx} OFFSET ${idx + 1}", *args, page_size, offset)
    
    items = []
    for r in rows:
        case_count = int(r["case_count"]) if r["case_count"] else 0
        death_count = int(r["death_count"]) if r["death_count"] else 0
        death_rate = _pct(death_count, case_count)
        pass_rate = _pct(case_count - death_count, case_count) if case_count > 0 else 100.0
        
        items.append({
            "disease_code": r["disease_code"],
            "disease_name": r["disease_name"],
            "system_name": r["system_name"] or "其他",
            "case_count": case_count,
            "avg_los": _to_float(r["avg_los"]),
            "avg_cost": _to_float(r["avg_cost"]),
            "death_count": death_count,
            "death_rate": death_rate,
            "pass_rate": pass_rate,
        })
    
    # 系统分类统计
    sys_rows = await db.fetch(
        "SELECT system_name, COUNT(*) AS cnt FROM t_drg_single_disease WHERE is_deleted = 0 GROUP BY system_name ORDER BY cnt DESC"
    )
    systems = [{"system_name": r["system_name"] or "其他", "disease_count": int(r["cnt"])} for r in sys_rows]
    
    if show_only_with_cases:
        items = [i for i in items if i["case_count"] > 0]
        total = len(items)
    
    return {"total": total, "systems": systems, "items": items}


async def get_single_disease_detail(disease_code: str) -> dict:
    """单病种详情。"""
    row = await db.fetchrow(
        "SELECT disease_code, disease_name, system_name, keywords FROM t_drg_single_disease WHERE disease_code = $1 AND is_deleted = 0",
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
        FROM medical_record_fact f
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
        FROM medical_record_fact f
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
        FROM medical_record_fact f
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
    count_sql = f"SELECT COUNT(*) AS cnt FROM medical_record_fact WHERE {where}"
    total_row = await db.fetchrow(count_sql, *args)
    total = int(total_row["cnt"]) if total_row["cnt"] else 0
    
    offset = (page - 1) * page_size
    
    rows = await db.fetch(
        f"""
        SELECT id, id AS patient_no, dept_name, dx_code, dx_name,
               surgery_name, surgery_level, los_days, total_cost, self_pay,
               discharge_way, discharge_date, gender, age, pay_way, admission_way, record_quality
        FROM medical_record_fact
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
    base = await db.fetchrow(f"""
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN COALESCE(mr.`主要手术操作级别`, '-') <> '-' THEN 1 ELSE 0 END), 0) AS surgeries,
            COALESCE(SUM(CASE WHEN NULLIF(mr.`主要手术操作级别`, '-') = '4' THEN 1 ELSE 0 END), 0) AS level4,
            ROUND(AVG(CASE WHEN mr.`住院总费用` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`住院总费用` ELSE NULL END), 2) AS avg_cost,
            ROUND(AVG(CASE WHEN mr.`13.西药费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`13.西药费` ELSE NULL END), 2) AS avg_drug_cost,
            ROUND(AVG(CASE WHEN mr.`22.治疗用一次性医用材料费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`22.治疗用一次性医用材料费` ELSE NULL END
               + CASE WHEN mr.`23.手术用一次性医用材料费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`23.手术用一次性医用材料费` ELSE NULL END), 2) AS avg_material_cost,
            ROUND(AVG(CASE WHEN mr.`10.手术治疗费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`10.手术治疗费` ELSE NULL END), 2) AS avg_surgery_cost,
            ROUND(AVG(CASE WHEN mr.`23.手术用一次性医用材料费` REGEXP '^[0-9]+(\\\\.[0-9]+)?$' THEN mr.`23.手术用一次性医用材料费` ELSE NULL END), 2) AS avg_surgery_material_cost
        FROM v_drg_mr_wide mr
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
        FROM v_drg_mr_wide mr
        WHERE mr.`出院时间` REGEXP '^[0-9]{{4}}/[0-9]{{1,2}}/[0-9]{{1,2}}$'{mvi_where}
          AND EXISTS (
            SELECT 1 FROM t_drg_surgery_catalog s
            WHERE s.is_minimally_invasive = 1 AND s.is_deleted = 0
              AND (s.procedure_name = mr.`主要手术操作名称` OR s.procedure_code = mr.`主要手术操作编码`)
          )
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


async def get_cost_control_report(month_key: Optional[str] = None) -> dict:
    """费用控制指标报表：本期 vs 上期，含环比。"""
    # 计算本期和上期
    current_stats = await _calc_period_stats(month_key)
    # 上期 = 当前月的前一月
    prev_month = None
    if month_key:
        try:
            from datetime import datetime, timedelta
            dt = datetime.strptime(month_key, "%Y-%m")
            prev_dt = dt - timedelta(days=30)
            prev_month = prev_dt.strftime("%Y-%m")
        except ValueError:
            pass
    prev_stats = await _calc_period_stats(prev_month) if prev_month else {}

    indicators = []
    for ind in COST_CONTROL_INDICATORS:
        if ind.get("surgery_denominator"):
            denom = current_stats["surgeries"] or 1
            value = round(current_stats.get(ind["name"].split("（")[0].strip().replace("次均", "").replace("费用", "").replace("（元）", "").replace("材料", "").replace("用一次性", "").replace("手术", ""), 2)) if False else None
            # 手动映射
            if "次均费用" in ind["name"]:
                value = current_stats["avg_cost"]
            elif "次均药费" in ind["name"]:
                value = current_stats["avg_drug_cost"]
            elif "次均耗材费" in ind["name"]:
                value = current_stats["avg_material_cost"]
            elif "次均手术治疗" in ind["name"]:
                value = current_stats["avg_surgery_cost"]
            elif "次均手术用一次性" in ind["name"]:
                value = current_stats["avg_surgery_material_cost"]
            prev_value = prev_stats.get("avg_cost") if "次均费用" in ind["name"] else None
            prev_value = prev_stats.get("avg_drug_cost") if "次均药费" in ind["name"] else prev_value
            prev_value = prev_stats.get("avg_material_cost") if "次均耗材费" in ind["name"] else prev_value
            prev_value = prev_stats.get("avg_surgery_cost") if "次均手术治疗" in ind["name"] else prev_value
            prev_value = prev_stats.get("avg_surgery_material_cost") if "次均手术用一次性" in ind["name"] else prev_value
        elif ind.get("is_ratio"):
            if "药占比" in ind["name"]:
                total = current_stats["total"] or 1
                value = round((current_stats["avg_drug_cost"] or 0) / (current_stats["avg_cost"] or 1) * 100, 2) if current_stats["avg_cost"] else None
            elif "耗材占比" in ind["name"]:
                total = current_stats["total"] or 1
                value = round((current_stats["avg_material_cost"] or 0) / (current_stats["avg_cost"] or 1) * 100, 2) if current_stats["avg_cost"] else None
            else:
                value = None
            prev_value = None
        else:
            if "次均费用" in ind["name"]:
                value = current_stats["avg_cost"]
            elif "次均药费" in ind["name"]:
                value = current_stats["avg_drug_cost"]
            elif "次均耗材费" in ind["name"]:
                value = current_stats["avg_material_cost"]
            elif "药占比" in ind["name"]:
                value = round((current_stats["avg_drug_cost"] or 0) / (current_stats["avg_cost"] or 1) * 100, 2) if current_stats["avg_cost"] else None
            elif "耗材占比" in ind["name"]:
                value = round((current_stats["avg_material_cost"] or 0) / (current_stats["avg_cost"] or 1) * 100, 2) if current_stats["avg_cost"] else None
            else:
                value = None
            prev_value = None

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

    if status == "active":
        # 本院有病例的DRG
        rows = await db.fetch(f"""
            SELECT g.drg_code, g.drg_name, g.weight_total AS weight,
                   g.case_count, g.avg_length_of_stay, g.avg_cost,
                   g.risk_level,
                   g.mdc_code,
                   c.mdc_name
            FROM drg.t_drg_group g
            JOIN drg.t_drg_cn_catalog c ON c.drg_code = g.drg_code AND c.is_deleted = 0
            WHERE g.is_deleted = 0
            ORDER BY g.weight_total DESC
            LIMIT ${1} OFFSET ${2}
        """, page_size, offset)

        total = await db.fetchval("SELECT COUNT(*) FROM drg.t_drg_group WHERE is_deleted = 0")
        total = int(total or 0)
    else:
        # 本院无病例的DRG
        rows = await db.fetch(f"""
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
        """, page_size, offset)

        total = await db.fetchval("""
            SELECT COUNT(*) FROM drg.t_drg_cn_drg d
            WHERE d.is_deleted = 0
              AND NOT EXISTS (
                SELECT 1 FROM t_drg_group g WHERE g.drg_code = d.drg_code AND g.is_deleted = 0
              )
        """)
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
    return []


# ---------- DRG 运行统计 / 病案查询（DRG-03 / DRG-04）----------
# 恢复自 HEAD 版本：新增指标报表功能时被误删，但 api/v1/drg.py 的
# /statistics 与 /query 端点仍在调用，缺失导致 500。
# 两函数仅依赖 medical_record_fact 视图与 t_drg_mr 主表列，
# 宽表拆分（V4）后依然有效：medical_record_fact 已重建为读 v_drg_mr_wide。


async def get_drg_statistics(
    year: Optional[int] = None,
    dept_code: Optional[str] = None,
) -> dict:
    """DRG 运行统计（DRG-03）：基于 MEDICAL_RECORD_FACT 全量聚合。

    year 为出院年份；dept_code 为科室编码；均可选，缺省统计全院全量。
    """
    row = await db.fetchrow(
        """
        SELECT COUNT(*) AS case_count,
               ROUND(AVG(los_days), 2) AS avg_los,
               ROUND(SUM(total_cost), 2) AS total_cost,
               ROUND(AVG(total_cost), 2) AS avg_cost,
               COALESCE(SUM(CASE WHEN is_death THEN 1 ELSE 0 END), 0) AS death_count,
               COALESCE(SUM(CASE WHEN has_surgery THEN 1 ELSE 0 END), 0) AS surgery_count,
               COALESCE(SUM(CASE WHEN day_surgery = '1' THEN 1 ELSE 0 END), 0) AS day_surgery_count
        FROM medical_record_fact
        WHERE ($1 IS NULL OR YEAR(discharge_date) = $1)
          AND ($2 IS NULL OR dept_code = $2)
        """,
        year,
        dept_code,
    )
    case_count = row["case_count"] or 0
    return {
        "case_count": case_count,
        "avg_los": float(row["avg_los"] or 0),
        "total_cost": float(row["total_cost"] or 0),
        "avg_cost": float(row["avg_cost"] or 0),
        "death_count": row["death_count"] or 0,
        "mortality_rate": _pct(row["death_count"], case_count),
        "surgery_count": row["surgery_count"] or 0,
        "surgery_rate": _pct(row["surgery_count"], case_count),
        "day_surgery_count": row["day_surgery_count"] or 0,
    }


async def query_drg_records(
    patient_id: Optional[str] = None,
    drg_code: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """DRG 病案查询（DRG-04）：按病案号模糊 / 病组（诊断）编码前缀检索，分页返回。"""
    where = """
        WHERE ($1 IS NULL OR m.`病案号` LIKE '%' || $1 || '%')
          AND ($2 IS NULL OR f.dx_code LIKE $2 || '%')
    """
    total_row = await db.fetchrow(
        f"""
        SELECT COUNT(*) AS total
        FROM medical_record_fact f
        JOIN t_drg_mr m ON m.id = f.id AND m.is_deleted = 0
        {where}
        """,
        patient_id,
        drg_code,
    )
    rows = await db.fetch(
        f"""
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
        FROM medical_record_fact f
        JOIN t_drg_mr m ON m.id = f.id AND m.is_deleted = 0
        {where}
        ORDER BY (f.discharge_date IS NULL), f.discharge_date DESC, f.id DESC
        LIMIT $3 OFFSET $4
        """,
        patient_id,
        drg_code,
        page_size,
        (page - 1) * page_size,
    )
    records = [
        {
            "record_id": r["record_id"],
            "patient_no": r["patient_no"],
            "patient_name": r["patient_name"],
            "dept_code": r["dept_code"],
            "dept_name": r["dept_name"],
            "discharge_date": r["discharge_date"].isoformat() if r["discharge_date"] else None,
            "los_days": r["los_days"],
            "total_cost": float(r["total_cost"]) if r["total_cost"] is not None else None,
            "dx_code": r["dx_code"],
            "dx_name": r["dx_name"],
            "surgery_name": r["surgery_name"],
            "is_death": bool(r["is_death"]) if r["is_death"] is not None else False,
        }
        for r in rows
    ]
    return {"records": records, "total": total_row["total"]}
