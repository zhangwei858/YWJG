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
    user: CurrentUser = Depends(require_permission("system_users")),
    keyword: str | None = None,
    role_id: int | None = None,
    status: int | None = Query(None, ge=0, le=2),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    result = await user_service.list_users(page, page_size, keyword, role_id, status)
    return success(result)


@router.get("/{user_id}")
async def get_user(
    user_id: int,
    operator: CurrentUser = Depends(require_permission("system_users")),
):
    result = await user_service.get_user(user_id)
    return success(result)
