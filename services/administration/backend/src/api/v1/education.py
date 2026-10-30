"""教育经历 API（嵌套在医师下）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.physician import EducationCreate, EducationUpdate
from ...services import physician_service

router = APIRouter(prefix="/physicians")


@router.get("/{physician_id}/education")
async def list_education(
    physician_id: int,
    user: CurrentUser = Depends(require_permission("t_admin_physician:read")),
):
    # P3-①：SQL 收敛至 service（原 API 层内联查询）；org 归属校验随之下沉
    rows = await physician_service.list_education(physician_id, user.org_id)
    return success(rows)


@router.post("/{physician_id}/education")
async def add_education(
    physician_id: int,
    req: EducationCreate,
    user: CurrentUser = Depends(require_permission("t_admin_physician:update")),
):
    edu_id = await physician_service.add_education(physician_id, req, user.user_id, user.org_id)
    return success({"id": edu_id}, "添加成功")


@router.put("/{physician_id}/education/{edu_id}")
async def update_education(
    physician_id: int,
    edu_id: int,
    req: EducationUpdate,
    user: CurrentUser = Depends(require_permission("t_admin_physician:update")),
):
    await physician_service.update_education(physician_id, edu_id, req, user.user_id, user.org_id)
    return success(None, "更新成功")


@router.delete("/{physician_id}/education/{edu_id}")
async def delete_education(
    physician_id: int,
    edu_id: int,
    user: CurrentUser = Depends(require_permission("t_admin_physician:update")),
):
    await physician_service.delete_education(physician_id, edu_id, user.user_id, user.org_id)
    return success(None, "已删除")
