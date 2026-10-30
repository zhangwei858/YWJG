"""用户管理 API 路由（含密码管理增强）。

修复记录（2026-10-22 审计批次 B3）：
- UACA-030 [P2] PUT /users/{user_id}/password 仅允许用户本人调用
- UACA-008 [P1] 密码入参统一 min_length=8（校验函数做完整策略）
- 服务层均召回 CurrentUser 以执行机构隔离/自我保护（UACA-002/011/029）

修复记录（2026-10-28 代码审核批次）：
- UACA-P1A [P1] PUT /users/{user_id}/password 去掉 system:user:password 权限门槛
  （该权限仅 admin 持有 → 非管理员密码过期后自助改密被 403，形成死锁）：
  改为仅需登录（CurrentUserDep），service 层强制 user_id == operator.user_id；
  管理员重置他人密码仍走 POST /users/reset-password（权限不变）。
  密码过期豁免路径表（core/dependencies.py）包含本路径，现状保留。
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from ...core.dependencies import CurrentUserDep, CurrentUser, require_permission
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
    return success(await user_service.list_users(
        page, page_size, keyword, role_id, status, view_org_id=user.org_id
    ))


@router.post("")
async def create_user(
    req: UserCreate,
    user: CurrentUser = Depends(require_permission("system:user:manage")),
):
    result = await user_service.create_user(req, user)
    return success(result.model_dump(), "创建成功")


@router.get("/{user_id}")
async def get_user(
    user_id: int,
    user: CurrentUser = Depends(require_permission("system:user:manage")),
):
    result = await user_service.get_user(user_id, view_org_id=user.org_id)
    return success(result.model_dump())


@router.put("/{user_id}")
async def update_user(
    user_id: int,
    req: UserUpdate,
    user: CurrentUser = Depends(require_permission("system:user:manage")),
):
    result = await user_service.update_user(user_id, req, user)
    return success(result.model_dump(), "更新成功")


@router.patch("/{user_id}/status")
async def change_status(
    user_id: int,
    req: UserStatusChange,
    user: CurrentUser = Depends(require_permission("system:user:manage")),
):
    await user_service.change_user_status(user_id, req.status, user)
    return success(None, "状态已更新")


@router.delete("/{user_id}")
async def delete_user(
    user_id: int,
    user: CurrentUser = Depends(require_permission("system:user:manage")),
):
    await user_service.delete_user(user_id, user)
    return success(None, "已删除")


# =====================================================
# 密码管理增强（第6轮）
# =====================================================

class PasswordChangeReq(BaseModel):
    """修改密码请求。"""
    old_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8)


class PasswordResetReq(BaseModel):
    """重置密码请求（管理员）。"""
    new_password: str = Field(..., min_length=8)


@router.put("/{user_id}/password")
async def change_password(
    user_id: int,
    req: PasswordChangeReq,
    user: CurrentUserDep,
):
    """用户修改自己的密码（UACA-P1A：仅登录态即可，service 层强制仅本人）。

    权限门槛已移除：原 system:user:password 仅 admin 持有，导致非管理员
    密码过期后所有接口 403、自助改密亦 403 的死锁。管理员重置他人密码
    走 POST /users/reset-password（system:user:manage，权限不变）。
    """
    await user_service.change_password(user_id, req.old_password, req.new_password, user)
    return success(None, "密码修改成功")


@router.post("/reset-password")
async def reset_password(
    user_id: int,
    req: PasswordResetReq,
    user: CurrentUser = Depends(require_permission("system:user:manage")),
):
    """管理员重置用户密码（解锁并重置过期时间）。"""
    result = await user_service.reset_password(user_id, req.new_password, user)
    return success(result.model_dump(), "密码已重置")
