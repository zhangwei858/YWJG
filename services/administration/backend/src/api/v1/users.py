"""用户查询 API（只读）。

用户写操作（创建/更新/禁用/删除/重置密码）统一由 uaca-pre 用户管理服务承担，
本服务不再暴露用户写接口（跨服务写隔离，维度15）。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import user_service

router = APIRouter(prefix="/users")


@router.get("")
async def list_users(
    # P2-4：system_users 为种子外的死权限码（fail-closed 全员 403），
    # 换用 uaca-pre V4 种子内语义最接近的 system:user:manage（已绑定 admin 角色）
    user: CurrentUser = Depends(require_permission("system:user:manage")),
    keyword: str | None = None,
    role_id: int | None = None,
    status: int | None = Query(None, ge=0, le=2),
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(20, ge=1, le=100),
):
    result = await user_service.list_users(page, page_size, keyword, role_id, status)
    return success(result)


@router.get("/{user_id}")
async def get_user(
    user_id: int,
    operator: CurrentUser = Depends(require_permission("system:user:manage")),
):
    result = await user_service.get_user(user_id)
    return success(result)
