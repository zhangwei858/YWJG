"""三级公立医院绩效考核服务。"""
from __future__ import annotations

import logging
from typing import Any

from ..database import db
from ..sql import assessment as sql

logger = logging.getLogger(__name__)


async def get_overview() -> dict[str, Any]:
    """考核总览：等级判定 + 维度统计 + 排名信息。"""
    # 总体
    row = await db.fetchrow(sql.ASSESSMENT_OVERVIEW)
    ov = dict(row) if row else {}

    # 等级判定
    avg_score = float(ov.get("avg_score") or 0)
    grade, grade_desc = _judge_grade(avg_score)

    # 各维度统计
    dim_rows = await db.fetch(sql.ASSESSMENT_DIMENSIONS)
    dimensions = [dict(r) for r in dim_rows] if dim_rows else []

    # 排名
    rank_row = await db.fetchrow("""
        SELECT
            ROUND(AVG(rank_national), 0) AS avg_national_rank,
            ROUND(AVG(rank_province), 0) AS avg_province_rank,
            COUNT(CASE WHEN rank_national > 0 AND rank_national <= 500 THEN 1 END) AS top500,
            COUNT(CASE WHEN rank_province > 0 AND rank_province <= 20 THEN 1 END) AS top20_province
        FROM ph_assessment_scores
    """)
    rank_info = dict(rank_row) if rank_row else {}

    return {
        "totalIndicators": int(ov.get("total_indicators") or 0),
        "monitorCount": int(ov.get("monitor_count") or 0),
        "avgScore": avg_score,
        "excellent": int(ov.get("excellent") or 0),
        "compliant": int(ov.get("compliant") or 0),
        "needImprove": int(ov.get("need_improve") or 0),
        "noncompliant": int(ov.get("noncompliant") or 0),
        "rising": int(ov.get("rising") or 0),
        "declining": int(ov.get("declining") or 0),
        "avgRankNational": int(rank_info.get("avg_national_rank") or 0),
        "avgRankProvince": int(rank_info.get("avg_province_rank") or 0),
        "top500": int(rank_info.get("top500") or 0),
        "top20Province": int(rank_info.get("top20_province") or 0),
        "grade": grade,
        "gradeDesc": grade_desc,
        "dimensions": dimensions,
    }


async def get_indicators(dimension: str | None = None) -> dict[str, Any]:
    """获取指标列表，可按维度过滤。"""
    if dimension and dimension != "全部":
        rows = await db.fetch(sql.ASSESSMENT_INDICATOR_BY_DIMENSION, dimension)
    else:
        rows = await db.fetch(sql.ASSESSMENT_INDICATOR_LIST)

    # 按维度分组
    grouped: dict[str, list[dict]] = {}
    for r in rows:
        d = r["dimension"]
        if d not in grouped:
            grouped[d] = []
        grouped[d].append(dict(r))

    dimensions = []
    for dim, indicators in grouped.items():
        avg_score = round(sum(i["score"] for i in indicators if i.get("score")) / len(indicators), 1) if indicators else 0
        dimensions.append({
            "dimension": dim,
            "count": len(indicators),
            "monitorCount": sum(1 for i in indicators if i.get("is_national_monitor")),
            "avgScore": avg_score,
            "indicators": indicators,
        })

    return {
        "dimensions": dimensions,
        "total": len(rows),
    }


async def get_indicator(indicator_id: int) -> dict[str, Any] | None:
    """获取单个指标及评分详情。"""
    ind_row = await db.fetchrow(sql.ASSESSMENT_INDICATOR_BY_ID, indicator_id)
    if not ind_row:
        return None
    indicator = dict(ind_row)

    score_row = await db.fetchrow(sql.ASSESSMENT_SCORE_BY_INDICATOR, indicator_id)
    if score_row:
        indicator.update(dict(score_row))
    else:
        indicator.update({
            "current_value": None, "score": None, "max_score": 100,
            "national_avg": None, "province_avg": None,
            "rank_national": None, "rank_province": None,
            "trend": None, "status": None, "eval_period": None,
            "data_source": None, "remark": None,
        })

    # 模拟历史趋势
    base_score = indicator.get("score") or 80
    indicator["history"] = [
        {"period": "2024年下半年", "value": round((base_score - 5) * 10) / 10, "rank": (indicator.get("rank_national") or 1000) + 200},
        {"period": "2025年上半年", "value": round((base_score - 3) * 10) / 10, "rank": (indicator.get("rank_national") or 1000) + 120},
        {"period": "2025年下半年", "value": round((base_score - 1) * 10) / 10, "rank": (indicator.get("rank_national") or 1000) + 50},
        {"period": "2026年上半年", "value": base_score, "rank": indicator.get("rank_national") or 1000},
    ]
    indicator["is_national_monitor"] = bool(indicator.get("is_national_monitor"))
    return indicator


def _judge_grade(avg_score: float) -> tuple[str, str]:
    """根据平均分判定考核等级。"""
    if avg_score >= 90:
        return "A++", "考核得分≥90分，全国排名前10%"
    if avg_score >= 85:
        return "A+", "考核得分85-89分，全国排名前20%"
    if avg_score >= 80:
        return "A", "考核得分80-84分，全国排名前30%"
    if avg_score >= 75:
        return "B+", "考核得分75-79分，全国排名前50%"
    if avg_score >= 70:
        return "B", "考核得分70-74分，全国排名前70%"
    if avg_score >= 60:
        return "C", "考核得分60-69分，全国排名前90%"
    return "D", "考核得分<60分"
