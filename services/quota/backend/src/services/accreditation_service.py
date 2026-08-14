"""等级评审服务。

融合 hospital-quality-platform 的 accreditation 模块。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..database import db

logger = logging.getLogger(__name__)


async def get_overview() -> dict[str, Any]:
    """等级评审总览（等级判定 + 章节统计）。"""
    # 总体统计
    overall = await db.fetch(
        """
        SELECT
            COUNT(DISTINCT ai.id) as total_indicators,
            SUM(CASE WHEN ai.is_key = 1 THEN 1 ELSE 0 END) as key_indicators,
            COUNT(DISTINCT acs.id) as total_scores,
            ROUND(AVG(acs.compliance_rate)::numeric, 1) as avg_rate,
            SUM(CASE WHEN acs.status = '符合' THEN 1 ELSE 0 END) as compliant,
            SUM(CASE WHEN acs.status = '基本符合' THEN 1 ELSE 0 END) as partial,
            SUM(CASE WHEN acs.status = '不符合' THEN 1 ELSE 0 END) as noncompliant,
            SUM(CASE WHEN acs.status = '不适用' THEN 1 ELSE 0 END) as not_applicable,
            SUM(CASE WHEN ai.is_key = 1 AND acs.status = '符合' THEN 1 ELSE 0 END) as key_compliant,
            SUM(CASE WHEN acs.compliance_rate >= 90 THEN 1 ELSE 0 END) as excellent_count
        FROM accreditation_indicators ai
        JOIN accreditation_sections ase ON ase.id = ai.section_id
        JOIN accreditation_chapters ac ON ac.id = ase.chapter_id
        LEFT JOIN accreditation_scores acs ON acs.indicator_id = ai.id AND acs.is_deleted = 0
        """
    )
    ov = overall[0] if overall else {}

    # 等级判定
    rate = float(ov.get("avg_rate") or 0)
    key_rate = (
        round(float(ov.get("key_compliant") or 0) / max(int(ov.get("key_indicators") or 1), 1) * 100, 1)
    )
    excellent_rate = (
        round(float(ov.get("excellent_count") or 0) / max(int(ov.get("total_scores") or 1), 1) * 100, 1)
    )
    if rate >= 90 and key_rate >= 95 and excellent_rate >= 20:
        grade, grade_desc = "甲等", "各项指标均达甲等标准"
    elif rate >= 80 and key_rate >= 85:
        grade, grade_desc = "乙等", "各项指标基本达到乙等标准"
    else:
        grade, grade_desc = "丙等", "需改进后重新评审"

    # 章节统计
    chapter_rows = await db.fetch(
        """
        SELECT
            ac.id, ac.chapter_number, ac.chapter_name, ac.part,
            COUNT(DISTINCT ai.id) as total_indicators,
            SUM(CASE WHEN ai.is_key = 1 THEN 1 ELSE 0 END) as key_indicators,
            ROUND(AVG(acs.compliance_rate)::numeric, 1) as avg_rate,
            SUM(CASE WHEN acs.status = '符合' THEN 1 ELSE 0 END) as compliant,
            SUM(CASE WHEN acs.status = '基本符合' THEN 1 ELSE 0 END) as partial,
            SUM(CASE WHEN acs.status = '不符合' THEN 1 ELSE 0 END) as noncompliant
        FROM accreditation_chapters ac
        LEFT JOIN accreditation_sections ase ON ase.chapter_id = ac.id
        LEFT JOIN accreditation_indicators ai ON ai.section_id = ase.id
        LEFT JOIN accreditation_scores acs ON acs.indicator_id = ai.id AND acs.is_deleted = 0
        GROUP BY ac.id, ac.chapter_number, ac.chapter_name, ac.part
        ORDER BY ac.sort_order
        """
    )
    chapter_stats = [dict(r) for r in chapter_rows]

    # 专业类别统计（Top 8）
    cat_rows = await db.fetch(
        """
        SELECT
            ai.category,
            COUNT(DISTINCT ai.id) as total,
            ROUND(AVG(acs.compliance_rate)::numeric, 1) as avg_rate,
            SUM(CASE WHEN acs.status = '符合' THEN 1 ELSE 0 END) as compliant
        FROM accreditation_indicators ai
        LEFT JOIN accreditation_scores acs ON acs.indicator_id = ai.id AND acs.is_deleted = 0
        WHERE ai.category IS NOT NULL
        GROUP BY ai.category
        ORDER BY avg_rate DESC
        LIMIT 8
        """
    )
    category_stats = [dict(r) for r in cat_rows]

    # 评审结果分布
    status_rows = await db.fetch(
        """
        SELECT acs.status, COUNT(*) as count
        FROM accreditation_scores acs
        WHERE acs.is_deleted = 0
        GROUP BY acs.status
        ORDER BY count DESC
        """
    )
    score_stats = [dict(r) for r in status_rows]

    return {
        "grade": grade,
        "grade_desc": grade_desc,
        "overallRate": rate,
        "keyCompliantRate": key_rate,
        "excellentRate": excellent_rate,
        "totalIndicators": int(ov.get("total_indicators") or 0),
        "keyIndicators": int(ov.get("key_indicators") or 0),
        "chapterStats": chapter_stats,
        "categoryStats": category_stats,
        "scoreStats": score_stats,
    }


async def get_chapters() -> list[dict[str, Any]]:
    """获取完整的章节-小节-指标树。"""
    chapters = await db.fetch(
        """
        SELECT ac.id, ac.part, ac.chapter_number, ac.chapter_name, ac.description,
               ase.id as section_id, ase.section_number, ase.section_name,
               ase.description as section_desc,
               ai.id as indicator_id, ai.indicator_code, ai.indicator_name,
               ai.category, ai.requirement, ai.target_value, ai.unit, ai.is_key
        FROM accreditation_chapters ac
        LEFT JOIN accreditation_sections ase ON ase.chapter_id = ac.id
        LEFT JOIN accreditation_indicators ai ON ai.section_id = ase.id
        ORDER BY ac.sort_order, ase.sort_order, ai.sort_order
        """
    )

    # 构建树形结构
    result: dict[int, dict] = {}
    for r in chapters:
        ch_id = r["id"]
        if ch_id not in result:
            result[ch_id] = {
                "id": ch_id,
                "part": r["part"],
                "chapter_number": r["chapter_number"],
                "chapter_name": r["chapter_name"],
                "description": r["description"],
                "sections": {},
            }
        sec_id = r["section_id"]
        if sec_id is not None and sec_id not in result[ch_id]["sections"]:
            result[ch_id]["sections"][sec_id] = {
                "id": sec_id,
                "section_number": r["section_number"],
                "section_name": r["section_name"],
                "description": r["section_desc"],
                "indicators": [],
            }
        if r["indicator_id"] is not None:
            result[ch_id]["sections"][sec_id]["indicators"].append({
                "id": r["indicator_id"],
                "indicator_code": r["indicator_code"],
                "indicator_name": r["indicator_name"],
                "category": r["category"],
                "requirement": r["requirement"],
                "target_value": r["target_value"],
                "unit": r["unit"],
                "is_key": bool(r["is_key"]),
            })

    return [
        {**v, "sections": list(v["sections"].values())}
        for v in result.values()
    ]


async def get_section_indicators(section_id: int) -> dict[str, Any]:
    """获取单个小节的指标详情（含评分）。"""
    rows = await db.fetch(
        """
        SELECT
            ai.id, ai.indicator_code, ai.indicator_name, ai.category,
            ai.requirement, ai.target_value, ai.unit, ai.is_key,
            COALESCE(acs.compliance_rate, 0) as compliance_rate,
            COALESCE(acs.status, '未评审') as status,
            COALESCE(acs.evaluator, '') as evaluator,
            COALESCE(acs.eval_date::text, '') as eval_date,
            COALESCE(acs.evidence, '') as evidence,
            COALESCE(acs.issues, '') as issues
        FROM accreditation_indicators ai
        LEFT JOIN accreditation_scores acs ON acs.indicator_id = ai.id AND acs.is_deleted = 0
        WHERE ai.section_id = $1
        ORDER BY ai.sort_order
        """,
        section_id,
    )
    return {
        "section_id": section_id,
        "indicators": [dict(r) for r in rows],
    }


async def update_score(
    indicator_id: int,
    compliance_rate: float,
    status: str,
    evaluator: Optional[str],
    evidence: Optional[str],
    issues: Optional[str],
    updated_by: int,
) -> bool:
    """更新评审评分。"""
    result = await db.fetch(
        """
        INSERT INTO accreditation_scores (
            indicator_id, compliance_rate, status, evaluator, evidence, issues, updated_by
        ) VALUES ($1, $2, $3, $4, $5, $6, $7)
        ON CONFLICT (indicator_id)
        DO UPDATE SET
            compliance_rate = EXCLUDED.compliance_rate,
            status = EXCLUDED.status,
            evaluator = EXCLUDED.evaluator,
            evidence = EXCLUDED.evidence,
            issues = EXCLUDED.issues,
            updated_by = EXCLUDED.updated_by,
            updated_at = NOW()
        RETURNING id
        """,
        indicator_id, compliance_rate, status, evaluator, evidence, issues, updated_by,
    )
    return bool(result)
