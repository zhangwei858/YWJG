"""运营决策中心服务：全院监测总览、筛选字典。

设计稿 task-009 §C 后端 API。
全部 SQL 原生参数化；金额/比例统一 round 到 2 位小数；数值脏数据在视图中已置 NULL。
S7 SQL 收敛：全部语句/动态条件 builder 见 sql/medical_analytics.py（服务层不再内联 SQL）。
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Optional

from ..core.exceptions import ParamError
from ..database import db
from ..sql import medical_analytics as ma_sql
from ..sql.medical_analytics import (
    ALERT_TYPE_WHITELIST,
    DEPT_STATS_SORTS,
    DISEASE_GROUP_SORTS,
    LOW_RISK_KEYWORDS,
    RECORDS_SORTS,
    SINGLE_DISEASE_SORTS,
)

logger = logging.getLogger(__name__)

# ============================================================
# 视图迁移：原 MEDICAL_RECORD_FACT / DEPT_MONTHLY_STATS / DISEASE_GROUP_STATS
# 常量与口径片段已随 S7 SQL 收敛移入 sql/medical_analytics.py
# ============================================================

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


def _pct(numerator: Any, denominator: Any) -> float:
    """比例计算：分母为 0 时返回 0，结果 round 2 位小数。"""
    try:
        n, d = float(numerator), float(denominator)
    except (TypeError, ValueError):
        return 0.0
    return round(n / d * 100, 2) if d else 0.0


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
    where, args = ma_sql.overview_where(month_start, month_end, dept_code)

    rows = await db.fetch(
        ma_sql.overview_sql(where),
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
    gender_age_where, gender_age_args = ma_sql.overview_where(month_start, month_end, dept_code)

    gender_age_rows = await db.fetch(
        ma_sql.gender_age_sql(gender_age_where),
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
    where, args = ma_sql.filters_where(month_start, month_end)

    dept_rows = await db.fetch(
        ma_sql.filters_dept_sql(where),
        *args,
    )
    month_rows = await db.fetch(
        ma_sql.filters_month_sql(where),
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
    where, args = ma_sql.disease_groups_where(month_key, dept_code, keyword)

    # 排序字段白名单校验；order == 'asc' -> ASC，否则 DESC
    sort_col = sort if sort in DISEASE_GROUP_SORTS else "case_count"
    order_dir = "ASC" if order == "asc" else "DESC"

    # 总数（子查询去重统计）
    total = await db.fetchval(
        ma_sql.disease_groups_total_sql(where),
        *args,
    )
    total = int(total or 0)

    offset = max(0, (page - 1) * page_size)
    rows = await db.fetch(
        ma_sql.disease_groups_list_sql(where, len(args), sort_col, order_dir),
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
    where, args = ma_sql.dept_stats_where(month_key)

    rows = await db.fetch(
        ma_sql.dept_stats_sql(where),
        *args,
    )

    # 微创手术数（按科室）——用 EXISTS 标量子查询：目录表可能一名多码，直接 JOIN 会让 COUNT(*) 翻倍
    mvi_where, mvi_args = ma_sql.dept_stats_mvi_query(month_key)
    mvi_rows = await db.fetch(
        ma_sql.dept_stats_mvi_sql(mvi_where),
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


async def get_guokao(month_key: Optional[str] = None) -> dict:
    """国考指标总览：从 t_drg_perf_ind 读取定义，对可计算指标实时计算。"""
    # 1. 读取所有指标定义
    rows = await db.fetch(
        ma_sql.guokao_defs_sql()
    )

    # 2. 获取 KPI 数据（用于可计算指标）
    where, args = ma_sql.guokao_where(month_key)

    # 基础 KPI
    kpi_row = await db.fetchrow(
        ma_sql.guokao_kpi_sql(where),
        *args,
    )

    total = int(kpi_row["total"]) if kpi_row["total"] else 0
    surgeries = int(kpi_row["surgeries"]) if kpi_row["surgeries"] else 0
    level4 = int(kpi_row["level4"]) if kpi_row["level4"] else 0
    day_surgery = int(kpi_row["day_surgery"]) if kpi_row["day_surgery"] else 0
    avg_los = float(kpi_row["avg_los"]) if kpi_row["avg_los"] else None

    # 微创手术数（使用 EXISTS 避免行膨胀）
    mvi_row = await db.fetchrow(
        ma_sql.guokao_mvi_sql(where),
        *args,
    )
    minimal = int(mvi_row["minimal"]) if mvi_row["minimal"] else 0

    # 低风险死亡率（近似）
    low_risk_sql, low_risk_args = ma_sql.guokao_low_risk_query(where, args)
    low_risk_row = await db.fetchrow(
        low_risk_sql,
        *low_risk_args,
    )
    low_risk_total = int(low_risk_row["low_risk_total"]) if low_risk_row["low_risk_total"] else 0
    low_risk_deaths = int(low_risk_row["low_risk_deaths"]) if low_risk_row["low_risk_deaths"] else 0

    # 单病种质量控制（近似：命中单病种目录的病例中死亡数为0的比例）
    single_disease_row = await db.fetchrow(
        ma_sql.guokao_single_disease_sql(where),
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
        ma_sql.guokao_def_by_code_sql(),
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
            ma_sql.guokao_monthly_agg_sql(),
            LOW_RISK_KEYWORDS,
        )
        for r in monthly_rows:
            result["monthly"].append({
                "month": r["grp"],
                "value": _guokao_value(method, _guokao_counts(r)),
            })

        dept_rows = await db.fetch(
            ma_sql.guokao_dept_agg_sql(),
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

# 离院方式编码 → 名称
DISCHARGE_WAY_MAP = {
    "1": "康复", "2": "未治", "3": "转院", "4": "非医嘱离院", "5": "死亡", "9": "其他",
}


async def get_records(
    month_key: Optional[str] = None,
    dept_code: Optional[str] = None,
    keyword: Optional[str] = None,
    has_surgery: Optional[int] = None,
    surgery_level: Optional[str] = None,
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
    where, args, idx = ma_sql.records_where(
        month_key, dept_code, keyword, has_surgery, surgery_level,
        discharge_way, min_los, max_los, min_cost, max_cost,
    )

    # 排序白名单
    sort_col = sort if sort in RECORDS_SORTS else "discharge_date"
    order_dir = "ASC" if order == "asc" else "DESC"

    total = await db.fetchval(
        ma_sql.records_count_sql(where),
        *args,
    )
    total = int(total or 0)

    offset = max(0, (page - 1) * page_size)
    rows = await db.fetch(
        ma_sql.records_list_sql(where, idx, sort_col, order_dir),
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

# alert_type 白名单在 sql/medical_analytics.py（与判据下推片段同处收口）
ALERT_TYPE_NAMES = {
    "death": "死亡",
    "noncompliant": "非医嘱离院",
    "long_stay": "超长住院",
    "high_cost": "高额费用",
    "replan": "31日内再住院计划",
}


async def get_quality_summary(month_key: Optional[str] = None, dept_code: Optional[str] = None) -> dict:
    """医疗质量KPI汇总。"""
    where, args = ma_sql.quality_summary_where(month_key, dept_code)

    # 汇总统计（使用子查询获取 P90，避免参数占位符冲突）
    # QUOTA-026：阈值随聚合一起返回。改前 `high_cost_threshold` 恒为 None（占位死值），
    # 前端类型却是 number|null，等于"高额病例有计数、判据金额永不可见"；无费用数据时
    # 这里如实给出 null，与"阈值为 0"区分开。
    row = await db.fetchrow(
        ma_sql.quality_summary_sql(where),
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
    where_clauses, args, idx = ma_sql.alerts_base_where(month_key, dept_code, keyword)

    # P90 子查询的过滤片段：与 where_clauses 同源，但取 " AND …" 前缀形式（p90_sql 直接接在
    # "WHERE total_cost IS NOT NULL" 之后），并复用同一批实参，两侧口径天然一致。
    p90_scope = ma_sql.alerts_p90_scope(where_clauses)

    where = ma_sql.alerts_where(where_clauses)

    # QUOTA-009：P90 阈值按同一过滤范围（月份/科室/关键词）计算，与 get_quality_summary 的
    # high_cost_count 同口径；改前这里取全表 P90，科室/月份视图下"高额"判定与汇总对不上。
    p90_row = await db.fetchrow(ma_sql.alerts_p90_sql(p90_scope), *args)
    p90_threshold = float(p90_row["p90"]) if p90_row and p90_row["p90"] is not None else None

    # QUOTA-009：alert_type 判据必须进 SQL。改前 total 用不带判据的 COUNT，items 却在取回一页后
    # 才用 Python 过滤掉不匹配的行 → "total=40、本页只有 3 条"，且翻页漏掉真正匹配的病例。
    # 下推后 total 与 items 共用同一谓词集，LIMIT/OFFSET 才与页码自洽。
    if alert_type != "all":
        clause, extra_args, idx = ma_sql.alert_predicate_clause(alert_type, idx, p90_threshold)
        if clause is not None:
            where_clauses.append(clause)
            args.extend(extra_args)
        where = ma_sql.alerts_where(where_clauses)

    # 计算总数
    count_sql = ma_sql.alerts_count_sql(where)
    total_row = await db.fetchrow(count_sql, *args)
    total = int(total_row["cnt"]) if total_row["cnt"] else 0

    offset = (page - 1) * page_size

    rows = await db.fetch(
        ma_sql.alerts_list_sql(where, idx),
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
    p90_row = await db.fetchrow(ma_sql.p90_scalar_sql())
    p90 = float(p90_row["p90"]) if p90_row and p90_row["p90"] is not None else None

    # 2. 按月聚合，用一次性算出的 P90
    # QUOTA-026：P90 为 NULL（无费用数据）时改前渲染成 `total_cost > NULL`，恒为 UNKNOWN →
    # 静默计 0，与"这批月份确实没有高额病例"在返回值上无法区分。显式加 `$1 IS NOT NULL` 守卫，
    # 并把阈值随响应返回，让前端能区分"无阈值"与"零高额"。
    rows = await db.fetch(
        ma_sql.quality_trends_sql(),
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

    where_clauses, args, idx = ma_sql.single_diseases_base_where(system_name, keyword)

    having = ma_sql.single_diseases_having(only_with_cases)

    agg_sql = ma_sql.single_diseases_agg_sql(where_clauses, having)

    total_row = await db.fetchrow(ma_sql.single_diseases_count_sql(agg_sql), *args)
    total = int(total_row["cnt"]) if total_row["cnt"] else 0

    offset = max(0, (page - 1) * page_size)
    rows = await db.fetch(
        ma_sql.single_diseases_page_sql(agg_sql, sort_expr, order_dir, idx),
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
        ma_sql.single_disease_systems_sql()
    )
    systems = [{"system_name": r["system_name"] or "其他", "disease_count": int(r["cnt"])} for r in sys_rows]

    return {"total": total, "systems": systems, "items": items}


async def get_single_disease_detail(disease_code: str) -> dict:
    """单病种详情。"""
    row = await db.fetchrow(
        ma_sql.single_disease_by_code_sql(),
        disease_code,
    )
    if not row:
        raise ValueError(f"单病种不存在: {disease_code}")

    # 月度趋势
    monthly_rows = await db.fetch(
        ma_sql.single_disease_monthly_sql(),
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
        ma_sql.single_disease_dept_sql(),
        row["keywords"],
    )
    dept_distribution = [
        {"dept_code": r["dept_code"], "dept_name": r["dept_name"], "case_count": int(r["case_count"])}
        for r in dept_rows
    ]

    # Top 病例
    top_rows = await db.fetch(
        ma_sql.single_disease_top_sql(),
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
    sort_col = ma_sql.medical_records_sort_col(sort)
    order_dir = "ASC" if order == "asc" else "DESC"

    where_clauses, args, idx = ma_sql.medical_records_where_clauses(
        month_key, dept_code, keyword, has_surgery, discharge_way,
        min_los, max_los, min_cost, max_cost,
    )

    where = ma_sql.medical_records_join_where(where_clauses)

    # 总数
    total_row = await db.fetchrow(ma_sql.medical_records_count_sql(where), *args)
    total = int(total_row["cnt"]) if total_row["cnt"] else 0

    offset = (page - 1) * page_size

    rows = await db.fetch(
        ma_sql.medical_records_list_sql(where, idx, sort_col, order_dir),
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


# 全量导出分批大小（P1-5：导出改游标式循环分批拉取拼接，不再一次拉 5000 行封顶）
_EXPORT_BATCH_SIZE = 1000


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
    """病案明细全量导出（当前筛选条件）。

    P1-5：导出不再一次拉 5000 行封顶，改为循环分批（每批 _EXPORT_BATCH_SIZE 行，
    依赖列表 ORDER BY 附加的 id 决定序稳定翻页）拉取拼接直至取完。
    """
    all_items: list[dict] = []
    page = 1
    while True:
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
            page=page,
            page_size=_EXPORT_BATCH_SIZE,
        )
        batch = records["items"]
        all_items.extend(batch)
        if len(batch) < _EXPORT_BATCH_SIZE:
            break
        page += 1
    return all_items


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
    where, args = ma_sql.period_stats_where(month_key)

    # 基础统计 + 费用指标（从 v_drg_mr_wide 兼容视图查询）
    # QUOTA-018：avg_material_cost 是"治疗用 + 手术用"两项之和，改前写成 AVG(a + b)，
    # 23 列留空的病例整行退出均值（与 HQMS 同一处缺陷）；改用共用的 _mr_avg 逐项兜底。
    base = await db.fetchrow(ma_sql.period_stats_base_sql(where), *args)

    # 微创手术数（使用 EXISTS 避免行膨胀）
    mvi_where, mvi_args = ma_sql.period_stats_mvi_query(month_key)
    mvi_row = await db.fetchrow(ma_sql.period_stats_mvi_sql(mvi_where), *mvi_args)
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
    # 与 bern-drg 同服务端同行为：未知 report_type 显式 422，不静默返回空列表
    # （改前静默 return []，调用方无法区分"这期真没数据"和"类型写错了"）。
    raise ParamError(f"未知报表类型: {report_type}")


# ============================================================
# HQMS 单病种质量报表（规则表 drg.t_drg_hqms_single_disease）
# ============================================================

# 数值列清洗与分项求和片段见 sql/medical_analytics.py 的 `_mr_num / _mr_any /
# _mr_comp_sum / _mr_avg`（v_drg_mr_wide 别名 mr，费用控制报表与本报表共用同一套口径）。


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
    where, args = ma_sql.hqms_where(month_key)

    rows = await db.fetch(ma_sql.hqms_report_sql(where), *args)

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
