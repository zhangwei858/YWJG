"""培训考试中心服务层。"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from ..core.exceptions import NotFoundError, ValidationError
from ..database import db
from ..schemas.training import (
    CourseCreate,
    CourseUpdate,
    CourseQuery,
    QuestionCreate,
    QuestionUpdate,
    ExamSubmit,
    ScoreQuery,
)
from ..sql import training as sql

logger = logging.getLogger(__name__)

QUESTION_TYPE_MAP = {1: "single", 2: "multiple", 3: "judge", 4: "fill"}
STATUS_MAP = {0: "未开始", 1: "进行中", 2: "已结束"}


# =====================================================
# 课程管理
# =====================================================
async def create_course(req: CourseCreate, user_id: int) -> dict:
    """创建课程。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_train_course")
        new_id = await conn.insert(
            sql.COURSE_INSERT,
            req.course_code, req.course_name, req.course_type, req.description,
            req.cover_image_url, req.duration_minutes, req.difficulty_level,
            req.max_enrollment, req.start_date, req.end_date, req.pass_score,
            req.status, user_id,
        )
        row = await conn.fetchrow(sql.COURSE_GET, new_id)
    logger.info("创建课程: id=%s code=%s name=%s operator=%s", row["id"], req.course_code, req.course_name, user_id)
    return _format_course(row)


async def list_courses(req: CourseQuery, org_id: int | None = None) -> dict:
    """分页查询课程列表。"""
    offset = (req.page - 1) * req.page_size
    # 空字符串归一为 None：前端"全部"选项传空串，SQL 仅对 NULL 跳过过滤
    args = [req.course_type or None, req.status, req.keyword or None, req.page_size, offset]

    total = await db.fetchval(sql.COURSE_COUNT, *args[:3])
    rows = await db.fetch(sql.COURSE_LIST, *args)

    items = [_format_course_brief(r) for r in rows]
    return {
        "items": items,
        "total": total,
        "page": req.page,
        "page_size": req.page_size,
        "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0,
    }


async def get_course(course_id: int) -> dict:
    """课程详情。"""
    row = await db.fetchrow(sql.COURSE_GET, course_id)
    if not row:
        raise NotFoundError("课程不存在")
    return _format_course(row)


async def update_course(course_id: int, req: CourseUpdate, user_id: int) -> dict:
    """更新课程。"""
    # 检查课程是否存在
    existing = await db.fetchrow(sql.COURSE_GET, course_id)
    if not existing:
        raise NotFoundError("课程不存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_train_course")
        await conn.execute(
            sql.COURSE_UPDATE,
            course_id,
            req.course_name or existing["course_name"],
            req.course_type or existing["course_type"],
            req.description if req.description is not None else existing["description"],
            req.cover_image_url or existing["cover_image_url"],
            req.duration_minutes or existing["duration_minutes"],
            req.difficulty_level or existing["difficulty_level"],
            req.max_enrollment or existing["max_enrollment"],
            req.start_date or existing["start_date"],
            req.end_date or existing["end_date"],
            req.pass_score if req.pass_score is not None else existing["pass_score"],
            req.status if req.status is not None else existing["status"],
            user_id,
        )
        row = await conn.fetchrow(sql.COURSE_GET, course_id)
    logger.info("更新课程: id=%s operator=%s", course_id, user_id)
    return _format_course(row)


async def delete_course(course_id: int, user_id: int) -> dict:
    """删除课程（软删除）。"""
    existing = await db.fetchrow(sql.COURSE_GET, course_id)
    if not existing:
        raise NotFoundError("课程不存在")

    # 检查是否有报名
    enrollment_count = await db.fetchval(
        "SELECT COUNT(*) FROM t_admin_train_enroll WHERE course_id=$1 AND is_deleted=0",
        course_id,
    )
    if enrollment_count > 0:
        raise ValidationError("该课程有学员报名，无法删除")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_train_course")
        await conn.execute(sql.COURSE_DELETE, course_id)
    logger.info("删除课程: id=%s operator=%s", course_id, user_id)
    return {"id": course_id, "message": "课程已删除"}


# =====================================================
# 题库管理
# =====================================================
async def create_question(req: QuestionCreate, course_id: int, user_id: int | None = None) -> dict:
    """添加题目到课程。"""
    # 检查课程是否存在
    course = await db.fetchrow(sql.COURSE_GET, course_id)
    if not course:
        raise NotFoundError("课程不存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_train_q")
        new_id = await conn.insert(
            sql.QUESTION_INSERT,
            course_id, req.question_text, req.question_type,
            req.option_a, req.option_b, req.option_c, req.option_d,
            req.correct_answer, req.explanation, req.difficulty, req.sort_order,
        )
        row = await conn.fetchrow(sql.QUESTION_GET, new_id)
    logger.info("添加题目: question_id=%s course_id=%s", row["id"], course_id)
    return _format_question(row)


async def list_questions(course_id: int, page: int = 1, page_size: int = 50,
                         include_answer: bool = True) -> dict:
    """查询课程题目列表（include_answer=False 时剥离答案与解析，防题库泄露 ADMIN-008）。"""
    offset = (page - 1) * page_size
    total = await db.fetchval(sql.QUESTION_COUNT_BY_COURSE, course_id)
    rows = await db.fetch(sql.QUESTION_LIST_BY_COURSE, course_id, page_size, offset)

    items = [_format_question(r, include_answer=include_answer) for r in rows]
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


async def get_question(question_id: int, include_answer: bool = True) -> dict:
    """题目详情（include_answer=False 时剥离答案与解析，防题库泄露 ADMIN-008）。"""
    row = await db.fetchrow(sql.QUESTION_GET, question_id)
    if not row:
        raise NotFoundError("题目不存在")
    return _format_question(row, include_answer=include_answer)


async def update_question(question_id: int, req: QuestionUpdate, user_id: int | None = None) -> dict:
    """更新题目。"""
    existing = await db.fetchrow(sql.QUESTION_GET, question_id)
    if not existing:
        raise NotFoundError("题目不存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_train_q")
        await conn.execute(
            sql.QUESTION_UPDATE,
            question_id,
            req.question_text or existing["question_text"],
            req.question_type or existing["question_type"],
            req.option_a or existing["option_a"],
            req.option_b or existing["option_b"],
            req.option_c or existing["option_c"],
            req.option_d or existing["option_d"],
            req.correct_answer or existing["correct_answer"],
            req.explanation or existing["explanation"],
            req.difficulty or existing["difficulty"],
            req.sort_order if req.sort_order is not None else existing["sort_order"],
        )
        row = await conn.fetchrow(sql.QUESTION_GET, question_id)
    logger.info("更新题目: id=%s", question_id)
    return _format_question(row)


async def delete_question(question_id: int, user_id: int | None = None) -> dict:
    """删除题目。"""
    existing = await db.fetchrow(sql.QUESTION_GET, question_id)
    if not existing:
        raise NotFoundError("题目不存在")

    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id or 0, None, "t_admin_train_q")
        await conn.execute(sql.QUESTION_DELETE, question_id)
    logger.info("删除题目: id=%s", question_id)
    return {"id": question_id, "message": "题目已删除"}


async def get_user_physician(user_id: int) -> int:
    """按登录用户解析医师档案 id（sys_user.physician_id）。"""
    physician_id = await db.fetchval(
        "SELECT physician_id FROM `public`.`sys_user` WHERE id = $1 AND is_deleted = 0",
        user_id,
    )
    return _resolve_physician_id(user_id, physician_id)


# =====================================================
# 考试报名
# =====================================================
async def enroll_course(course_id: int, physician_id: int, user_id: int | None = None) -> dict:
    """报名课程。"""
    # 检查课程是否存在
    course = await db.fetchrow(sql.COURSE_GET, course_id)
    if not course:
        raise NotFoundError("课程不存在")

    # 检查医师是否存在（吞错报名会造成幽灵报名，后续 start/submit 必 404）
    physician = await db.fetchrow(
        "SELECT id, name FROM t_admin_physician WHERE id = $1 AND is_deleted = 0",
        physician_id,
    )
    if not physician:
        raise ValidationError("医师不存在，无法报名")

    # 检查是否已报名
    existing = await db.fetchrow(sql.ENROLLMENT_GET, course_id, physician_id)
    if existing:
        return {"enrollment_id": existing["id"], "message": "已报名"}

    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id or 0, None, "t_admin_train_enroll")
        new_id = await conn.insert(sql.ENROLLMENT_INSERT, course_id, physician_id)
    if new_id:
        logger.info("报名课程: enrollment_id=%s course_id=%s physician_id=%s", new_id, course_id, physician_id)
        return {"enrollment_id": new_id, "message": "报名成功"}
    return {"enrollment_id": None, "message": "已存在报名记录"}


# =====================================================
# 考试管理
# =====================================================
def _resolve_physician_id(user_id: int, user_physician_id: int | None) -> int:
    """考试链路的医师身份来源：登录用户 sys_user.physician_id（与报名的 t_admin_physician.id 同一主键空间）。

    ADMIN-009：此前 start/submit 直接拿 sys_user.id 充当 physician_id，报名后考试必 404。
    """
    if not user_physician_id:
        raise ValidationError(
            "当前账号未关联医师档案，无法参加考试；请先在医师档案中关联账号（sys_user.physician_id）"
        )
    return user_physician_id


async def start_exam(enrollment_id: int, physician_id: int) -> dict:
    """开始考试，返回题目。"""
    # 检查报名记录
    enrollment = await db.fetchrow(
        "SELECT id, course_id FROM t_admin_train_enroll WHERE id=$1 AND physician_id=$2 AND is_deleted=0",
        enrollment_id, physician_id,
    )
    if not enrollment:
        raise NotFoundError("报名记录不存在")

    # 获取课程题目
    questions = await db.fetch(
        sql.QUESTION_LIST_BY_COURSE, enrollment["course_id"], 100, 0
    )
    if not questions:
        raise ValidationError("该课程暂无题目")

    # 格式化题目（去掉正确答案）
    exam_questions = []
    for q in questions:
        exam_questions.append({
            "id": q["id"],
            "question_text": q["question_text"],
            "question_type": q["question_type"],
            "question_type_name": QUESTION_TYPE_MAP.get(q["question_type"], "unknown"),
            "option_a": q["option_a"],
            "option_b": q["option_b"],
            "option_c": q["option_c"],
            "option_d": q["option_d"],
            "difficulty": q["difficulty"],
        })

    logger.info("开始考试: enrollment_id=%s physician_id=%s questions=%d", enrollment_id, physician_id, len(exam_questions))
    return {
        "enrollment_id": enrollment_id,
        "course_id": enrollment["course_id"],
        "questions": exam_questions,
        "total_questions": len(exam_questions),
    }


async def submit_exam(enrollment_id: int, physician_id: int, req: ExamSubmit,
                      operator_id: int | None = None) -> dict:
    """提交答卷，自动判分。"""
    # 获取报名记录和课程
    enrollment = await db.fetchrow(
        "SELECT id, course_id FROM t_admin_train_enroll WHERE id=$1 AND physician_id=$2 AND is_deleted=0",
        enrollment_id, physician_id,
    )
    if not enrollment:
        raise NotFoundError("报名记录不存在")

    # 防重复刷分（ADMIN-010）：已通过即锁定；未及格允许重考
    passed_row = await db.fetchrow(
        "SELECT id FROM t_admin_train_exam WHERE enrollment_id = $1 AND passed = 1 AND is_deleted = 0 LIMIT 1",
        enrollment_id,
    )
    if passed_row:
        raise ValidationError("该课程考试已通过，不能重复交卷")

    # 获取所有题目和答案
    questions = await db.fetch(sql.QUESTION_LIST_BY_COURSE, enrollment["course_id"], 100, 0)
    if not questions:
        raise ValidationError("该课程暂无题目")

    # 判分
    correct_count = 0
    total = len(questions)
    for q in questions:
        user_answer = req.answers.get(str(q["id"]), "")
        if user_answer.strip().upper() == q["correct_answer"].strip().upper():
            correct_count += 1

    score = int(correct_count / total * 100) if total > 0 else 0

    # 及格线在课程表上（t_admin_train_course.pass_score），报名记录没有该列
    course = await db.fetchrow(sql.COURSE_GET, enrollment["course_id"])
    passed = 1 if score >= course["pass_score"] else 0

    # 保存成绩
    now = datetime.now()
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id or physician_id, None, "t_admin_train_exam")
        exam_id = await conn.insert(
            sql.EXAM_INSERT,
            enrollment_id, score, passed, now, 0,
        )

    logger.info("提交考试: exam_id=%s enrollment_id=%s score=%d passed=%d", exam_id, enrollment_id, score, passed)
    return {
        "exam_id": exam_id,
        "score": score,
        "passed": passed == 1,
        "total_questions": total,
        "correct_count": correct_count,
        "submit_time": now.isoformat(),
    }


# =====================================================
# 成绩统计
# =====================================================
async def list_scores(req: ScoreQuery) -> dict:
    """分页查询成绩列表。"""
    offset = (req.page - 1) * req.page_size
    args = [req.course_id, req.physician_id, req.passed, req.page_size, offset]

    total = await db.fetchval(sql.EXAM_COUNT, *args[:3])
    rows = await db.fetch(sql.EXAM_LIST_BY_COURSE, *args)

    items = []
    for r in rows:
        items.append({
            "id": r["id"],
            "enrollment_id": r["enrollment_id"],
            "course_name": r["course_name"],
            "physician_name": r["physician_name"],
            "physician_code": r["physician_code"],
            "exam_score": r["exam_score"],
            "passed": r["passed"] == 1,
            "submit_time": r["submit_time"].isoformat() if r["submit_time"] else None,
            "duration_seconds": r["duration_seconds"],
        })

    return {
        "items": items,
        "total": total,
        "page": req.page,
        "page_size": req.page_size,
        "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0,
    }


async def get_score_statistics(course_id: int | None = None) -> dict:
    """成绩统计。"""
    row = await db.fetchrow(sql.EXAM_STATISTICS, course_id)
    return {
        "total": row["total"] if row else 0,
        "passed_count": row["passed_count"] if row else 0,
        "failed_count": row["failed_count"] if row else 0,
        "avg_score": float(row["avg_score"]) if row and row["avg_score"] else 0,
        "pass_rate": round(
            (row["passed_count"] / row["total"] * 100) if row and row["total"] > 0 else 0, 2
        ),
    }


# =====================================================
# 格式化函数
# =====================================================
def _format_course(row) -> dict:
    return {
        "id": row["id"],
        "course_code": row["course_code"],
        "course_name": row["course_name"],
        "course_type": row["course_type"],
        "description": row["description"] or "",
        "cover_image_url": row["cover_image_url"] or "",
        "duration_minutes": row["duration_minutes"],
        "difficulty_level": row["difficulty_level"],
        "max_enrollment": row["max_enrollment"],
        "start_date": row["start_date"].isoformat() if row["start_date"] else None,
        "end_date": row["end_date"].isoformat() if row["end_date"] else None,
        "pass_score": row["pass_score"],
        "status": row["status"],
        "status_name": STATUS_MAP.get(row["status"], ""),
        "created_by": row["created_by"],
        "created_at": row["created_at"].isoformat() if row["created_at"] else None,
        "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
    }


def _format_course_brief(row) -> dict:
    return {
        "id": row["id"],
        "course_code": row["course_code"],
        "course_name": row["course_name"],
        "course_type": row["course_type"],
        "duration_minutes": row["duration_minutes"],
        "status": row["status"],
        "status_name": STATUS_MAP.get(row["status"], ""),
        "question_count": row["question_count"] or 0,
        "enrollment_count": row["enrollment_count"] or 0,
        "created_at": row["created_at"].isoformat() if row["created_at"] else None,
    }


def _format_question(row, include_answer: bool = True) -> dict:
    """格式化题目；include_answer=False 时剥离 correct_answer/explanation（ADMIN-008）。"""
    data = {
        "id": row["id"],
        "course_id": row["course_id"],
        "question_text": row["question_text"],
        "question_type": row["question_type"],
        "question_type_name": QUESTION_TYPE_MAP.get(row["question_type"], "unknown"),
        "option_a": row["option_a"] or "",
        "option_b": row["option_b"] or "",
        "option_c": row["option_c"] or "",
        "option_d": row["option_d"] or "",
        "difficulty": row["difficulty"],
        "sort_order": row["sort_order"],
        "created_at": row["created_at"].isoformat() if row["created_at"] else None,
    }
    if include_answer:
        data["correct_answer"] = row["correct_answer"]
        data["explanation"] = row["explanation"] or ""
    return data
