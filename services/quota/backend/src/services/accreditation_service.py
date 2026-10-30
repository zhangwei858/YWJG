"""等级评审服务。

融合 hospital-quality-platform 的 accreditation 模块。
SQL 集中在 sql/accreditation（S7 起），本模块只做编排与等级判定。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..core.exceptions import NotFoundError
from ..database import db
from ..sql import accreditation as sql

logger = logging.getLogger(__name__)


async def get_overview() -> dict[str, Any]:
    """等级评审总览（等级判定 + 章节统计）。"""
    # 总体统计
    overall = await db.fetch(sql.ACCREDITATION_OVERVIEW)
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
    chapter_rows = await db.fetch(sql.ACCREDITATION_CHAPTER_STATS)
    chapter_stats = [dict(r) for r in chapter_rows]

    # 专业类别统计（Top 8）
    cat_rows = await db.fetch(sql.ACCREDITATION_CATEGORY_TOP)
    category_stats = [dict(r) for r in cat_rows]

    # 评审结果分布
    status_rows = await db.fetch(sql.ACCREDITATION_SCORE_STATUS_DIST)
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
    chapters = await db.fetch(sql.ACCREDITATION_CHAPTER_TREE)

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
        sql.ACCREDITATION_SECTION_INDICATORS,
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
    """更新评审评分（upsert：每指标仅保留一行最新评分）。

    P0-E 修复：
    - 写入前校验指标存在，杜绝孤儿评分行（此前任意 indicator_id 都能插入成功）；
    - V5 迁移已为 t_quota_acc_score 补 UNIQUE KEY (indicator_id)（唯一键取
      indicator_id 单列：全部读写在代码中均不按 department_id 区分评分行，
      department_id 恒 NULL），ON DUPLICATE KEY UPDATE 自此真正生效；
    - ON DUP 分支附带 is_deleted = 0：命中软删行时复活，避免评分"消失"。
    """
    indicator = await db.fetchval(sql.ACCREDITATION_INDICATOR_EXISTS, indicator_id)
    if not indicator:
        raise NotFoundError(f"评审指标 {indicator_id} 不存在")

    new_id = await db.insert(
        sql.ACCREDITATION_SCORE_UPSERT,
        indicator_id, compliance_rate, status, evaluator, evidence, issues, updated_by,
    )
    logger.info("评审评分更新: indicator_id=%s status=%s score_id=%s", indicator_id, status, new_id)
    return bool(new_id)
