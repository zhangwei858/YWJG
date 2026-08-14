"""用户管理 API。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.user import UserCreate, UserUpdate, UserStatusChange
from ...services import user_service

router = APIRouter(prefix="/users")


@router.get("")
async def list_users(
    user: CurrentUser = Depends(require_permission("system_users")),
    keyword: str | None = None,
    role_id: int | None = None,
    status: int | None = Query(None, ge=0, le=2),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    result = await user_service.list_users(page, page_size, keyword, role_id, status)
    return success(result)


@router.post("")
async def create_user(
    req: UserCreate,
    operator: CurrentUser = Depends(require_permission("system_users")),
):
    result = await user_service.create_user(req, operator.user_id)
    return success(result.model_dump(), "创建成功")


@router.get("/{user_id}")
async def get_user(
    user_id: int,
    operator: CurrentUser = Depends(require_permission("system_users")),
):
    result = await user_service.get_user(user_id)
    return success(result)


@router.put("/{user_id}")
async def update_user(
    user_id: int,
    req: UserUpdate,
    operator: CurrentUser = Depends(require_permission("system_users")),
):
    result = await user_service.update_user(user_id, req, operator.user_id)
    return success(result.model_dump(), "更新成功")


@router.patch("/{user_id}/status")
async def change_user_status(
    user_id: int,
    req: UserStatusChange,
    operator: CurrentUser = Depends(require_permission("system_users")),
):
    await user_service.change_user_status(user_id, req.status, operator.user_id)
    return success(None, "状态已更新")


@router.delete("/{user_id}")
async def delete_user(
    user_id: int,
    operator: CurrentUser = Depends(require_permission("system_users")),
):
    await user_service.delete_user(user_id, operator.user_id)
    return success(None, "删除成功")
