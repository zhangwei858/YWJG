"""督导检查 API 路由。

设计稿第3轮 §三 督导检查 API。
"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.quality import (
    SupervisionPlanCreate,
    SupervisionRecordExecute,
    SupervisionRecordQuery,
    SupervisionRectification,
    SupervisionVerify,
)
from ...services import supervision_service

router = APIRouter(prefix="/supervisions")


@router.get("/plans")
async def list_plans(
    user: CurrentUser = Depends(require_permission("supervision:read")),
):
    """督导计划列表。"""
    result = await supervision_service.list_plans(user.org_id)
    return success(result)


@router.post("/plans")
async def create_plan(
    req: SupervisionPlanCreate,
    user: CurrentUser = Depends(require_permission("supervision:plan:create")),
):
    """创建督导计划。"""
    result = await supervision_service.create_plan(req, user.user_id)
    return success(result, "督导计划已创建")


@router.patch("/plans/{plan_id}/toggle")
async def toggle_plan(
    plan_id: int,
    status: int = Query(..., ge=0, le=1),
    user: CurrentUser = Depends(require_permission("supervision:plan:create")),
):
    """启用/停用督导计划。"""
    await supervision_service.toggle_plan(plan_id, status, user.user_id, user.org_id)
    return success(None, "操作成功")


@router.get("/records")
async def list_records(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    plan_id: int | None = None,
    dept_id: int | None = None,
    check_type: str | None = None,
    status: int | None = None,
    start_date: date | None = Query(default=None, description="检查日期起"),
    end_date: date | None = Query(default=None, description="检查日期止"),
    user: CurrentUser = Depends(require_permission("supervision:read")),
):
    """督导记录列表。"""
    req = SupervisionRecordQuery(
        page=page, page_size=page_size, plan_id=plan_id, dept_id=dept_id,
        check_type=check_type, status=status, start_date=start_date, end_date=end_date,
    )
    result = await supervision_service.list_records(req, user.org_id)
    return success(result)


@router.post("/records/{record_id}/execute")
async def execute_record(
    record_id: int,
    req: SupervisionRecordExecute,
    user: CurrentUser = Depends(require_permission("supervision:execute")),
):
    """执行检查。"""
    result = await supervision_service.execute_record(record_id, req, user.user_id)
    return success(result, "检查已执行")


@router.post("/records/{record_id}/rectification")
async def submit_rectification(
    record_id: int,
    req: SupervisionRectification,
    user: CurrentUser = Depends(require_permission("supervision:rectify")),
):
    """提交整改报告。"""
    result = await supervision_service.submit_rectification(record_id, req, user.user_id, user.org_id)
    return success(result, "整改报告已提交")


@router.post("/records/{record_id}/verify")
async def verify_rectification(
    record_id: int,
    req: SupervisionVerify,
    user: CurrentUser = Depends(require_permission("supervision:verify")),
):
    """整改复核。"""
    result = await supervision_service.verify_rectification(record_id, req, user.user_id)
    return success(result, "复核完成" if req.passed else "已退回整改")


@router.get("/my-tasks")
async def my_tasks(
    user: CurrentUser = Depends(require_permission("supervision:execute")),
):
    """我的督导任务。"""
    result = await supervision_service.my_tasks(user.user_id)
    return success(result)


@router.get("/pending")
async def pending_rectifications(
    user: CurrentUser = Depends(require_permission("supervision:read")),
):
    """待整改列表。"""
    result = await supervision_service.pending_rectifications()
    return success(result)


@router.get("/statistics")
async def get_statistics(
    user: CurrentUser = Depends(require_permission("supervision:read")),
):
    """督导统计。"""
    result = await supervision_service.get_statistics()
    return success(result)
