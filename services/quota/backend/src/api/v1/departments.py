"""科室管理 API（只读：写操作归 administration 的 `/api/v1/admin/departments`）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import department_service

router = APIRouter(prefix="/departments")


@router.get("")
async def list_tree(
    user: CurrentUser = Depends(require_permission("department:read")),
):
    """科室树。"""
    return success(await department_service.list_departments_tree(user.org_id))


@router.get("/flat")
async def list_flat(
    user: CurrentUser = Depends(require_permission("department:read")),
):
    """扁平列表（用于下拉选择）。"""
    return success(await department_service.list_departments_flat(user.org_id))


@router.get("/summary")
async def summary(
    user: CurrentUser = Depends(require_permission("department:read")),
):
    """各科室医师统计。"""
    return success(await department_service.get_department_summary(user.org_id))


@router.get("/{dept_id}")
async def get(
    dept_id: int,
    user: CurrentUser = Depends(require_permission("department:read")),
):
    result = await department_service.get_department(dept_id, user.org_id)
    return success(result.model_dump())


@router.get("/{dept_id}/physicians")
async def list_physicians(
    dept_id: int,
    user: CurrentUser = Depends(require_permission("department:read")),
):
    return success(await department_service.list_department_physicians(dept_id, user.org_id))
