"""用户管理 API 路由（含密码管理增强）。

修复记录（2026-10-22 审计批次 B3）：
- UACA-030 [P2] PUT /users/{user_id}/password 仅允许用户本人调用
- UACA-008 [P1] 密码入参统一 min_length=8（校验函数做完整策略）
- 服务层均召回 CurrentUser 以执行机构隔离/自我保护（UACA-002/011/029）
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from ...core.dependencies import CurrentUser, get_current_user, require_permission
from ...core.exceptions import success
from ...schemas.user import UserCreate, UserStatusChange, UserUpdate
from ...services import user_service

router = APIRouter(prefix="/users")

# UACA-035：深分页上限（与审计日志查询同口径）——OFFSET 线性扫描 + 每页 COUNT(*)
# 在无上限时可被单个 ?page=999999 请求放大成全表扫描
_MAX_PAGE = 1000


@router.get("")
async def list_users(
    user: CurrentUser = Depends(require_permission("system:user:manage")),
    page: int = Query(1, ge=1, le=_MAX_PAGE),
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
    user: CurrentUser = Depends(get_current_user),
):
    """用户修改自己的密码（仅限本人）。

    UACA-012：自助改密是账号持有者自身的能力，不再要求 `system:user:password`
    权限码——密码过期时该权限缺失会让普通账号既被 403 拦截又无法自救，只能等管理员重置。
    越权改他人密码仍由服务层 `user_id != operator.user_id` 拦死。
    """
    await user_service.change_password(user_id, req.old_password, req.new_password, user)
    return success(None, "密码修改成功")


@router.post("/{user_id}/reset-password")
async def reset_password(
    user_id: int,
    req: PasswordResetReq,
    user: CurrentUser = Depends(require_permission("system:user:manage")),
):
    """管理员重置用户密码（解锁并重置过期时间）。

    UACA-039：user_id 改走路径参数，与其余 REST 端点同构（原 query 传参易踩 422）。
    """
    result = await user_service.reset_password(user_id, req.new_password, user)
    return success(result.model_dump(), "密码已重置")
