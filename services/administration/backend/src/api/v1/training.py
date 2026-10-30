"""培训考试中心 API 路由。

路径前缀：/api/v1/training
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.training import (
    CourseCreate,
    CourseUpdate,
    CourseQuery,
    QuestionCreate,
    QuestionUpdate,
    ExamSubmit,
    ScoreQuery,
)
from ...services import training_service

router = APIRouter(prefix="/training")


# =====================================================
# 课程管理
# =====================================================
@router.get("/courses")
async def list_courses(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    course_type: str | None = None,
    status: int | None = Query(None, ge=0, le=2),
    keyword: str | None = None,
    user: CurrentUser = Depends(require_permission("training:read")),
):
    """课程列表。"""
    req = CourseQuery(page=page, page_size=page_size, course_type=course_type, status=status, keyword=keyword)
    result = await training_service.list_courses(req)
    return success(result)


@router.post("/courses")
async def create_course(
    req: CourseCreate,
    user: CurrentUser = Depends(require_permission("training:create")),
):
    """创建课程。"""
    result = await training_service.create_course(req, user.user_id)
    return success(result, "课程创建成功")


@router.get("/courses/{course_id}")
async def get_course(
    course_id: int,
    user: CurrentUser = Depends(require_permission("training:read")),
):
    """课程详情。"""
    result = await training_service.get_course(course_id)
    return success(result)


@router.put("/courses/{course_id}")
async def update_course(
    course_id: int,
    req: CourseUpdate,
    user: CurrentUser = Depends(require_permission("training:update")),
):
    """更新课程。"""
    result = await training_service.update_course(course_id, req, user.user_id)
    return success(result, "课程更新成功")


@router.delete("/courses/{course_id}")
async def delete_course(
    course_id: int,
    user: CurrentUser = Depends(require_permission("training:delete")),
):
    """删除课程。"""
    result = await training_service.delete_course(course_id, user.user_id)
    return success(result, "课程已删除")


# =====================================================
# 题库管理
# =====================================================
@router.get("/courses/{course_id}/questions")
async def list_questions(
    course_id: int,
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(50, ge=1, le=200),
    user: CurrentUser = Depends(require_permission("training:read")),
):
    """课程题目列表（仅题库管理者可见答案与解析，防题库泄露 ADMIN-008）。"""
    include_answer = user.is_admin or "training:question:manage" in user.permissions
    result = await training_service.list_questions(course_id, page, page_size, include_answer=include_answer)
    return success(result)


@router.post("/courses/{course_id}/questions")
async def create_question(
    course_id: int,
    req: QuestionCreate,
    user: CurrentUser = Depends(require_permission("training:create")),
):
    """添加题目。"""
    result = await training_service.create_question(req, course_id, user.user_id)
    return success(result, "题目添加成功")


@router.get("/questions/{question_id}")
async def get_question(
    question_id: int,
    user: CurrentUser = Depends(require_permission("training:read")),
):
    """题目详情（仅题库管理者可见答案与解析）。"""
    include_answer = user.is_admin or "training:question:manage" in user.permissions
    result = await training_service.get_question(question_id, include_answer=include_answer)
    return success(result)


@router.put("/questions/{question_id}")
async def update_question(
    question_id: int,
    req: QuestionUpdate,
    user: CurrentUser = Depends(require_permission("training:update")),
):
    """更新题目。"""
    result = await training_service.update_question(question_id, req, user.user_id)
    return success(result, "题目更新成功")


@router.delete("/questions/{question_id}")
async def delete_question(
    question_id: int,
    user: CurrentUser = Depends(require_permission("training:delete")),
):
    """删除题目。"""
    result = await training_service.delete_question(question_id, user.user_id)
    return success(result, "题目已删除")


# =====================================================
# 考试报名
# =====================================================
@router.post("/enroll")
async def enroll_course(
    course_id: int = Query(..., description="课程ID"),
    physician_id: int = Query(..., description="医师ID"),
    user: CurrentUser = Depends(require_permission("training:enroll")),
):
    """报名课程。"""
    result = await training_service.enroll_course(course_id, physician_id, user.user_id)
    return success(result, result.get("message", "操作成功"))


# =====================================================
# 考试管理
# =====================================================
@router.post("/exams/{enrollment_id}/start")
async def start_exam(
    enrollment_id: int,
    user: CurrentUser = Depends(require_permission("training:start")),
):
    """开始考试，返回题目。医师身份取 sys_user.physician_id（ADMIN-009）。"""
    result = await training_service.start_exam(enrollment_id, await training_service.get_user_physician(user.user_id))
    return success(result)


@router.post("/exams/{enrollment_id}/submit")
async def submit_exam(
    enrollment_id: int,
    req: ExamSubmit,
    user: CurrentUser = Depends(require_permission("training:submit")),
):
    """提交答卷，自动判分（已通过即锁定，防重复刷分 ADMIN-010）。"""
    result = await training_service.submit_exam(
        enrollment_id,
        await training_service.get_user_physician(user.user_id),
        req,
        operator_id=user.user_id,
    )
    return success(result, "考试提交成功")


# =====================================================
# 成绩统计
# =====================================================
@router.get("/results")
async def list_scores(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    course_id: int | None = None,
    physician_id: int | None = None,
    passed: int | None = Query(None, ge=0, le=1),
    user: CurrentUser = Depends(require_permission("training:read")),
):
    """成绩列表。"""
    req = ScoreQuery(page=page, page_size=page_size, course_id=course_id, physician_id=physician_id, passed=passed)
    result = await training_service.list_scores(req)
    return success(result)


@router.get("/results/statistics")
async def get_score_statistics(
    course_id: int | None = None,
    user: CurrentUser = Depends(require_permission("training:read")),
):
    """成绩统计。"""
    result = await training_service.get_score_statistics(course_id)
    return success(result)
