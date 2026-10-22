"""满意度调查服务。

覆盖：列表分页、新建、详情、删除、提交答卷、统计分析。
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any

from ..core.exceptions import NotFoundError, ValidationError
from ..database import db

logger = logging.getLogger(__name__)

STATUS_MAP = {0: "草稿", 1: "进行中", 2: "已结束"}
TYPE_MAP = {"outpatient": "门诊", "inpatient": "住院", "staff": "职工"}


async def list_surveys(page: int = 1, page_size: int = 20,
                       survey_type: str | None = None,
                       status: int | None = None) -> dict:
    """分页查询问卷列表。"""
    where_clauses: list[str] = ["s.is_deleted = 0"]
    params: list[Any] = []

    if survey_type:
        params.append(survey_type)
        where_clauses.append(f"s.survey_type = ${len(params)}")
    if status is not None:
        params.append(status)
        where_clauses.append(f"s.status = ${len(params)}")

    where = " AND ".join(where_clauses)

    total = await db.fetchval(
        f"SELECT COUNT(*) FROM t_admin_survey s WHERE {where}",
        *params,
    )

    offset = (page - 1) * page_size
    rows = await db.fetch(
        f"""
        SELECT s.id, s.survey_code, s.survey_name, s.survey_type,
               s.target_dept_id, s.target_physician_id,
               s.start_date, s.end_date, s.anonymity, s.status, s.response_count,
               s.created_at,
               u.real_name AS creator_name,
               d.dept_name AS target_dept_name,
               p.name AS target_physician_name
        FROM t_admin_survey s
        LEFT JOIN `public`.`sys_user` u ON s.created_by = u.id
        LEFT JOIN `public`.`department` d ON s.target_dept_id = d.id AND d.is_deleted = 0
        LEFT JOIN t_admin_physician p ON s.target_physician_id = p.id AND p.is_deleted = 0
        WHERE {where}
        ORDER BY s.created_at DESC
        LIMIT ${len(params) + 1} OFFSET ${len(params) + 2}
        """,
        *params, page_size, offset,
    )
    items = [_format_brief(r) for r in rows]
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size if page_size else 0,
    }


async def create_survey(req: Any, user_id: int) -> dict:
    """创建问卷。"""
    code = await db.fetchval("SELECT `public`.`fn_generate_survey_code`()")
    questions_json = json.dumps(
        [q.model_dump() if hasattr(q, "model_dump") else q for q in req.questions],
        ensure_ascii=False,
    )
    # start/end_date 表层 NOT NULL：缺省当天起 30 天；datetime 统一截断为 date
    start = req.start_date or datetime.now()
    end = req.end_date or (datetime.now() + timedelta(days=30))
    start_date = start.date() if isinstance(start, datetime) else start
    end_date = end.date() if isinstance(end, datetime) else end
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "survey")
        survey_id = await conn.insert(
            """
            INSERT INTO t_admin_survey (
                survey_code, survey_name, survey_type, description,
                question_json, start_date, end_date,
                anonymity, status, created_by, updated_by
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 0, $9, $9)
            """,
            code, req.title, req.survey_type, req.description,
            questions_json, start_date, end_date,
            req.anonymity, user_id,
        )
    logger.info("创建问卷: id=%s code=%s creator=%s", survey_id, code, user_id)
    return {"survey_id": survey_id, "survey_code": code, "status": 0, "status_name": "草稿"}


async def publish_survey(survey_id: int, user_id: int) -> dict:
    """发布问卷（草稿 0 → 进行中 1）。发布前校验题目完整性与有效期（ADMIN-005）。"""
    row = await db.fetchrow(
        """
        SELECT id, status, survey_name, question_json, start_date, end_date
        FROM t_admin_survey WHERE id = $1 AND is_deleted = 0
        """,
        survey_id,
    )
    if not row:
        raise NotFoundError("问卷不存在")
    if row["status"] != 0:
        raise ValidationError("仅草稿状态的问卷可以发布")
    questions = row["question_json"] or []
    if not questions:
        raise ValidationError("问卷没有题目，不能发布")
    invalid = [
        i + 1
        for i, q in enumerate(questions)
        if not (q.get("question_text") or "").strip()
    ]
    if invalid:
        raise ValidationError(f"第 {', '.join(map(str, invalid))} 题题目内容为空，请完善后再发布")
    if row["end_date"] and row["start_date"] and row["end_date"] < row["start_date"]:
        raise ValidationError("问卷截止日期不能早于开始日期")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "survey")
        await conn.execute(
            """
            UPDATE t_admin_survey
            SET status = 1, updated_by = $2, updated_at = NOW()
            WHERE id = $1 AND status = 0 AND is_deleted = 0
            """,
            survey_id, user_id,
        )
    logger.info("发布问卷: id=%s operator=%s", survey_id, user_id)
    return {"survey_id": survey_id, "status": 1, "status_name": "进行中"}


async def get_survey(survey_id: int) -> dict:
    """问卷详情。"""
    row = await db.fetchrow(
        """
        SELECT s.id, s.survey_code, s.survey_name, s.survey_type,
               s.description, s.target_dept_id, s.target_physician_id,
               s.question_json, s.start_date, s.end_date,
               s.anonymity, s.status, s.response_count,
               s.created_at, s.updated_at,
               u.real_name AS creator_name,
               d.dept_name AS target_dept_name,
               p.name AS target_physician_name
        FROM t_admin_survey s
        LEFT JOIN `public`.`sys_user` u ON s.created_by = u.id
        LEFT JOIN `public`.`department` d ON s.target_dept_id = d.id AND d.is_deleted = 0
        LEFT JOIN t_admin_physician p ON s.target_physician_id = p.id AND p.is_deleted = 0
        WHERE s.id = $1 AND s.is_deleted = 0
        """,
        survey_id,
    )
    if not row:
        raise NotFoundError("问卷不存在")
    return _format(row)


async def delete_survey(survey_id: int, user_id: int) -> dict:
    """软删除问卷。"""
    row = await db.fetchrow(
        "SELECT id, status FROM t_admin_survey WHERE id = $1 AND is_deleted = 0",
        survey_id,
    )
    if not row:
        raise NotFoundError("问卷不存在")
    if row["status"] == 1:
        raise ValidationError("进行中的问卷不能删除")
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "survey")
        await conn.execute(
            """
            UPDATE t_admin_survey
            SET is_deleted = 1, updated_by = $2, updated_at = NOW()
            WHERE id = $1
            """,
            survey_id, user_id,
        )
    logger.info("删除问卷: id=%s operator=%s", survey_id, user_id)
    return {"survey_id": survey_id, "deleted": True}


async def submit_response(survey_id: int, req: Any, user_id: int) -> dict:
    """提交答卷。"""
    survey = await db.fetchrow(
        """
        SELECT id, status, start_date, end_date
        FROM t_admin_survey
        WHERE id = $1 AND is_deleted = 0
        """,
        survey_id,
    )
    if not survey:
        raise NotFoundError("问卷不存在")
    if survey["status"] != 1:
        raise ValidationError("该问卷当前不可作答")
    # start/end 为 DATE 列（naive 北京时间基准），与同基准的 today 比较
    today = (datetime.now(timezone.utc) + timedelta(hours=8)).date()
    if survey["start_date"] and survey["start_date"] > today:
        raise ValidationError("问卷尚未开始")
    if survey["end_date"] and survey["end_date"] < today:
        raise ValidationError("问卷已截止")

    respondent_name = req.respondent_name or ""
    answers_json = req.answers

    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "survey")
        response_id = await conn.insert(
            """
            INSERT INTO t_admin_survey_resp (
                survey_id, respondent_name, respondent_dept_id,
                respondent_physician_id, answers, overall_rating, comment, submitted_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, NOW())
            """,
            survey_id, respondent_name, req.respondent_dept_id,
            req.respondent_physician_id, answers_json,
            req.overall_rating, req.comment,
        )
        await conn.execute(
            "UPDATE t_admin_survey SET response_count = response_count + 1 WHERE id = $1",
            survey_id,
        )
    logger.info("提交答卷: survey_id=%s respondent=%s response_id=%s",
                survey_id, respondent_name, response_id)
    return {"response_id": response_id, "submitted": True}


async def get_statistics(survey_id: int) -> dict:
    """问卷统计：各题平均分、满意度分布。"""
    survey = await db.fetchrow(
        """
        SELECT s.id, s.survey_name, s.question_json, s.survey_type
        FROM t_admin_survey s
        WHERE s.id = $1 AND s.is_deleted = 0
        """,
        survey_id,
    )
    if not survey:
        raise NotFoundError("问卷不存在")

    question_items = survey["question_json"]
    stats = []
    num_questions = len(question_items)

    for idx, qi in enumerate(question_items):
        q_type = qi.get("question_type", "slider")
        q_text = qi.get("question_text", "")
        q_options = qi.get("options") or []

        key = str(idx)
        if q_type == "slider":
            rows = await db.fetch(
                "SELECT JSON_UNQUOTE(JSON_EXTRACT(answers, CONCAT('$.\"', $2, '\"'))) AS ans FROM t_admin_survey_resp "
                "WHERE survey_id = $1 AND is_deleted = 0 AND JSON_EXTRACT(answers, CONCAT('$.\"', $2, '\"')) IS NOT NULL",
                survey_id, key,
            )
            vals = [float(r["ans"]) for r in rows if r["ans"]]
            avg_score = round(sum(vals) / len(vals), 2) if vals else None
            distribution = {}
        else:
            rows = await db.fetch(
                "SELECT JSON_UNQUOTE(JSON_EXTRACT(answers, CONCAT('$.\"', $2, '\"'))) AS ans FROM t_admin_survey_resp "
                "WHERE survey_id = $1 AND is_deleted = 0 AND JSON_EXTRACT(answers, CONCAT('$.\"', $2, '\"')) IS NOT NULL",
                survey_id, key,
            )
            ans_list = [r["ans"] for r in rows if r["ans"]]
            distribution = {}
            for v in ans_list:
                label = v
                try:
                    oi = int(v)
                    if 0 <= oi < len(q_options):
                        label = q_options[oi]
                except (ValueError, TypeError):
                    pass
                distribution[label] = distribution.get(label, 0) + 1
            avg_score = None

        stats.append({
            "question_text": q_text,
            "question_type": q_type,
            "answer_count": len(rows) if rows else 0,
            "avg_score": avg_score,
            "distribution": distribution,
        })

    total_responses = await db.fetchval(
        "SELECT COUNT(*) FROM t_admin_survey_resp WHERE survey_id = $1 AND is_deleted = 0",
        survey_id,
    )

    return {
        "survey_id": survey_id,
        "survey_name": survey["survey_name"],
        "survey_type": survey["survey_type"],
        "total_responses": total_responses,
        "statistics": stats,
    }


# =====================================================
# 辅助格式化函数
# =====================================================

def _format_brief(row) -> dict:
    return {
        "id": row["id"],
        "survey_code": row["survey_code"],
        "survey_name": row["survey_name"],
        "survey_type": row["survey_type"],
        "survey_type_name": TYPE_MAP.get(row["survey_type"], row["survey_type"]),
        "target_dept_id": row["target_dept_id"],
        "target_physician_id": row["target_physician_id"],
        "target_dept_name": row["target_dept_name"] or "",
        "target_physician_name": row["target_physician_name"] or "",
        "start_date": row["start_date"].isoformat()[:10] if row["start_date"] else None,
        "end_date": row["end_date"].isoformat()[:10] if row["end_date"] else None,
        "anonymity": row["anonymity"],
        "status": row["status"],
        "status_name": STATUS_MAP.get(row["status"], ""),
        "response_count": row["response_count"],
        "creator_name": row["creator_name"] or "",
        "created_at": row["created_at"].isoformat() if row["created_at"] else None,
    }


def _format(row) -> dict:
    data = _format_brief(row)
    data["description"] = row.get("description") or ""
    data["question_json"] = row["question_json"]
    return data
