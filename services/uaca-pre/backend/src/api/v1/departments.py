"""科室管理 API 路由。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import department_service

router = APIRouter(prefix="/departments")


@router.get("")
async def list_tree(
    user: CurrentUser = Depends(require_permission("system:department:read")),
):
    """科室树。"""
    return success(await department_service.list_departments_tree(org_id=user.org_id))


@router.get("/flat")
async def list_flat(
    user: CurrentUser = Depends(require_permission("system:department:read")),
):
    """扁平列表（用于下拉选择）。"""
    return success(await department_service.list_departments_flat(org_id=user.org_id))
