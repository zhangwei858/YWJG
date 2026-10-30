"""排班管理 API 路由。

设计稿第4轮 §三 排班管理 API。
路径前缀：/api/v1/schedules
"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.medadmin import ScheduleCreate, ScheduleQuery
from ...services import schedule_service

router = APIRouter(prefix="/schedules")


# =====================================================
# 列表 + 我的排班（必须在 /{id} 之前注册）
# =====================================================
@router.get("")
async def list_schedules(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(50, ge=1, le=200),
    dept_id: int | None = None,
    physician_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    shift_type: str | None = None,
    user: CurrentUser = Depends(require_permission("t_admin_schedule:read")),
):
    """排班列表。"""
    req = ScheduleQuery(
        page=page, page_size=page_size, dept_id=dept_id,
        physician_id=physician_id, start_date=start_date, end_date=end_date,
        shift_type=shift_type,
    )
    result = await schedule_service.list_schedules(req, user.org_id)
    return success(result)


@router.get("/my-t_admin_schedule")
async def my_schedule(
    user: CurrentUser = Depends(require_permission("t_admin_schedule:read")),
):
    """我的排班。"""
    result = await schedule_service.my_schedule(user.user_id)
    return success(result)


@router.post("")
async def create_schedule(
    req: ScheduleCreate,
    user: CurrentUser = Depends(require_permission("t_admin_schedule:write")),
):
    """创建排班。"""
    result = await schedule_service.create_schedule(req, user.user_id, user.org_id)
    return success(result, "排班已创建")


@router.put("/{schedule_id}")
async def update_schedule(
    schedule_id: int,
    req: ScheduleCreate,
    user: CurrentUser = Depends(require_permission("t_admin_schedule:write")),
):
    """更新排班。"""
    result = await schedule_service.update_schedule(schedule_id, req, user.user_id, user.org_id)
    return success(result, "排班已更新")


@router.delete("/{schedule_id}")
async def delete_schedule(
    schedule_id: int,
    user: CurrentUser = Depends(require_permission("t_admin_schedule:write")),
):
    """删除排班。"""
    await schedule_service.delete_schedule(schedule_id, user.user_id, user.org_id)
    return success(None, "排班已删除")
