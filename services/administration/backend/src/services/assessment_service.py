"""医师考核管理服务。

考核记录 CRUD + 按医师汇总查询。
"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import NotFoundError
from ..database import db
from ..schemas.assessment import AssessmentCreate, AssessmentQuery
from ..sql import assessments as sql_assessments

logger = logging.getLogger(__name__)

TYPE_NAME_MAP = {"annual": "年度考核", "rotation": "轮转考核", "daily": "日常考核"}


async def list_assessments(req: AssessmentQuery) -> dict:
    """分页查询考核记录列表。"""
    where_parts = ["a.is_deleted = 0"]
    args: list[Any] = []
    if req.physician_id is not None:
        args.append(req.physician_id)
        where_parts.append(f"a.physician_id = ${len(args)}")
    if req.assessment_type:
        args.append(req.assessment_type)
        where_parts.append(f"a.assessment_type = ${len(args)}")

    where_sql = "WHERE " + " AND ".join(where_parts)
    offset = (req.page - 1) * req.page_size

    total = await db.fetchval(sql_assessments.ASSESSMENT_COUNT % {"where": where_sql}, *args)
    rows = await db.fetch(sql_assessments.ASSESSMENT_LIST % {"where": where_sql, "page_size": req.page_size, "offset": offset}, *args)

    items = [_format(r) for r in rows]
    return {
        "items": items,
        "total": total,
        "page": req.page,
        "page_size": req.page_size,
        "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0,
    }


async def create_assessment(req: AssessmentCreate, user_id: int) -> dict:
    """创建考核记录。"""
    # 校验医师是否存在
    phys = await db.fetchval(
        "SELECT id FROM t_admin_physician WHERE id = $1 AND is_deleted = 0",
        req.physician_id,
    )
    if not phys:
        raise NotFoundError(f"医师ID {req.physician_id} 不存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_phys_assess")
        new_id = await conn.insert(
            """
            INSERT INTO t_admin_phys_assess (
                physician_id, assessment_type, assessment_period,
                clinical_skills, medical_quality, teaching_score,
                research_score, ethics_score, overall_score,
                assessment_result, comment, assessor_id, created_by
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
            """,
            req.physician_id, req.assessment_type, req.assessment_period,
            req.clinical_skills, req.medical_quality, req.teaching_score,
            req.research_score, req.ethics_score, req.overall_score,
            req.assessment_result, req.comment, user_id, user_id,
        )
    logger.info("创建医师考核: id=%s physician_id=%s type=%s operator=%s",
                new_id, req.physician_id, req.assessment_type, user_id)
    return await get_assessment(new_id)


async def get_assessment(assessment_id: int) -> dict:
    """获取单条考核详情。"""
    row = await db.fetchrow(
        """
        SELECT
            a.id, a.physician_id, a.assessment_period, a.assessment_type,
            a.clinical_skills, a.medical_quality, a.teaching_score,
            a.research_score, a.ethics_score, a.overall_score,
            a.assessment_result, a.comment, a.assessor_id, a.created_by,
            a.created_at,
            p.name AS physician_name,
            u_assess.real_name AS assessor_name,
            u_create.real_name AS created_by_name
        FROM t_admin_phys_assess a
        LEFT JOIN t_admin_physician p ON a.physician_id = p.id AND p.is_deleted = 0
        LEFT JOIN `public`.`sys_user` u_assess ON a.assessor_id = u_assess.id AND u_assess.is_deleted = 0
        LEFT JOIN `public`.`sys_user` u_create ON a.created_by = u_create.id AND u_create.is_deleted = 0
        WHERE a.id = $1 AND a.is_deleted = 0
        """,
        assessment_id,
    )
    if not row:
        raise NotFoundError("考核记录不存在")
    return _format(row)


async def get_by_physician(physician_id: int) -> list[dict]:
    """获取某医师所有考核记录。"""
    rows = await db.fetch(sql_assessments.ASSESSMENT_BY_PHYSICIAN, physician_id)
    return [_format(r) for r in rows]


async def get_summary(physician_id: int, assessment_type: str) -> dict | None:
    """获取某医师某类考核汇总。"""
    row = await db.fetchrow(sql_assessments.ASSESSMENT_SUMMARY, physician_id, assessment_type)
    if not row:
        return None
    return {
        "physician_id": row["physician_id"],
        "assessment_type": row["assessment_type"],
        "avg_overall_score": float(row["avg_overall_score"]) if row["avg_overall_score"] else None,
        "total_records": int(row["total_records"]),
    }


def _format(r) -> dict:
    return {
        "id": r["id"],
        "physician_id": r["physician_id"],
        "physician_name": r["physician_name"] or "",
        "assessment_period": r["assessment_period"],
        "assessment_type": r["assessment_type"],
        "assessment_type_name": TYPE_NAME_MAP.get(r["assessment_type"], r["assessment_type"]),
        "clinical_skills": r["clinical_skills"],
        "medical_quality": r["medical_quality"],
        "teaching_score": r["teaching_score"],
        "research_score": r["research_score"],
        "ethics_score": r["ethics_score"],
        "overall_score": r["overall_score"],
        "assessment_result": r["assessment_result"],
        "comment": r["comment"] or "",
        "assessor_id": r["assessor_id"],
        "assessor_name": r["assessor_name"] or "",
        "created_by": r["created_by"],
        "created_by_name": r["created_by_name"] or "",
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    }
