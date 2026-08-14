"""用户管理 API 路由（含密码管理增强）。"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.user import UserCreate, UserStatusChange, UserUpdate
from ...services import user_service

router = APIRouter(prefix="/users")


@router.get("")
async def list_users(
    user: CurrentUser = Depends(require_permission("system:user:manage")),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: Optional[str] = None,
    role_id: Optional[int] = None,
    status: Optional[int] = None,
):
    return success(await user_service.list_users(page, page_size, keyword, role_id, status))


@router.post("")
async def create_user(
    req: UserCreate,
    user: CurrentUser = Depends(require_permission("system:user:manage")),
):
    result = await user_service.create_user(req, user.user_id)
    return success(result.model_dump(), "创建成功")


@router.get("/{user_id}")
async def get_user(
    user_id: int,
    user: CurrentUser = Depends(require_permission("system:user:manage")),
):
    result = await user_service.get_user(user_id)
    return success(result.model_dump())


@router.put("/{user_id}")
async def update_user(
    user_id: int,
    req: UserUpdate,
    user: CurrentUser = Depends(require_permission("system:user:manage")),
):
    result = await user_service.update_user(user_id, req, user.user_id)
    return success(result.model_dump(), "更新成功")


@router.patch("/{user_id}/status")
async def change_status(
    user_id: int,
    req: UserStatusChange,
    user: CurrentUser = Depends(require_permission("system:user:manage")),
):
    await user_service.change_user_status(user_id, req.status, user.user_id)
    return success(None, "状态已更新")


@router.delete("/{user_id}")
async def delete_user(
    user_id: int,
    user: CurrentUser = Depends(require_permission("system:user:manage")),
):
    await user_service.delete_user(user_id, user.user_id)
    return success(None, "已删除")


# =====================================================
# 密码管理增强（第6轮）
# =====================================================

class PasswordChangeReq(BaseModel):
    """修改密码请求。"""
    old_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=6)


class PasswordResetReq(BaseModel):
    """重置密码请求（管理员）。"""
    new_password: str = Field(..., min_length=6)


@router.put("/{user_id}/password")
async def change_password(
    user_id: int,
    req: PasswordChangeReq,
    user: CurrentUser = Depends(require_permission("system:user:password")),
):
    """用户修改自己的密码。"""
    await user_service.change_password(user_id, req.old_password, req.new_password, user.user_id)
    return success(None, "密码修改成功")


@router.post("/reset-password")
async def reset_password(
    user_id: int,
    req: PasswordResetReq,
    user: CurrentUser = Depends(require_permission("system:user:manage")),
):
    """管理员重置用户密码。"""
    result = await user_service.reset_password(user_id, req.new_password, user.user_id)
    return success(result.model_dump(), "密码已重置")
