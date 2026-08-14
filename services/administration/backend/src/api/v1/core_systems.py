"""核心制度执行管理 API 路由。

路径前缀：/api/v1/core-systems
"""
from __future__ import annotations

from datetime import date as date_type
from typing import Optional

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.core_system import (
    CoreSystemConfigUpdate,
    CoreSystemExecCreate,
    CoreSystemExecQuery,
)
from ...services import core_system_service

router = APIRouter(prefix="/core-systems")


# =====================================================
# 制度配置
# =====================================================
@router.get("")
async def list_core_systems(
    user: CurrentUser = Depends(require_permission("core_system:read")),
):
    """核心制度列表（含执行统计）。"""
    result = await core_system_service.list_core_systems(user.org_id)
    return success(result)


@router.put("/{config_id}")
async def update_core_system(
    config_id: int,
    req: CoreSystemConfigUpdate,
    user: CurrentUser = Depends(require_permission("core_system:write")),
):
    """更新核心制度配置。"""
    result = await core_system_service.update_config(
        config_id, req.model_dump(exclude_none=True), user.user_id
    )
    return success(result, "制度配置已更新")


# =====================================================
# 统计
# =====================================================
@router.get("/stats")
async def get_core_system_stats(
    user: CurrentUser = Depends(require_permission("core_system:read")),
):
    """按类别汇总执行统计。"""
    result = await core_system_service.get_core_system_stats(user.org_id)
    return success(result)


# =====================================================
# 执行记录
# =====================================================
@router.get("/executions")
async def list_executions(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    config_id: int | None = Query(None),
    dept_id: int | None = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    user: CurrentUser = Depends(require_permission("core_system:read")),
):
    """执行记录列表（分页）。"""
    sd: Optional[date_type] = date_type.fromisoformat(start_date) if start_date else None
    ed: Optional[date_type] = date_type.fromisoformat(end_date) if end_date else None

    req = CoreSystemExecQuery(
        page=page, page_size=page_size,
        config_id=config_id, dept_id=dept_id,
        start_date=sd, end_date=ed,
    )
    result = await core_system_service.list_executions(req, user.org_id)
    return success(result)


@router.post("/executions")
async def create_execution(
    req: CoreSystemExecCreate,
    user: CurrentUser = Depends(require_permission("core_system:write")),
):
    """创建核心制度执行记录。"""
    result = await core_system_service.create_execution(req, user.user_id)
    return success(result, "执行记录已创建")
