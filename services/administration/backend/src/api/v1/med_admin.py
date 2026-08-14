"""医务管理 API 路由。

融合 hospital-quality-platform 的 medical-admin 模块。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import med_admin_service

router = APIRouter(prefix="/medical-admin")


@router.get("")
async def get_modules(
    user: CurrentUser = Depends(require_permission("med_admin:read")),
):
    """获取医务管理功能模块清单。"""
    result = await med_admin_service.get_modules()
    return success(result)


@router.get("/module/{module_index}/activities")
async def get_module_activities(
    module_index: int,
    version: str = Query("flagship", regex="^(flagship|safety)$"),
    dept_id: int | None = Query(None, ge=1),
    user: CurrentUser = Depends(require_permission("med_admin:read")),
):
    """获取模块活动数据。"""
    result = await med_admin_service.get_module_activities(
        module_index=module_index,
        version=version,
        dept_id=dept_id,
    )
    return success(result)
