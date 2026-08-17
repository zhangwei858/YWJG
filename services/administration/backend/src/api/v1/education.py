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
    from ...database import db
    from ...sql.physicians import EDUCATION_LIST_BY_PHYSICIAN
    rows = await db.fetch(EDUCATION_LIST_BY_PHYSICIAN, physician_id)
    return success([
        {
            "id": r["id"],
            "physician_id": r["physician_id"],
            "education_level": r["education_level"],
            "school": r["school"],
            "major": r.get("major"),
            "degree": r.get("degree"),
            "start_date": r["start_date"].isoformat() if r["start_date"] else None,
            "graduate_date": r["graduate_date"].isoformat() if r["graduate_date"] else None,
            "is_primary": r["is_primary"],
        }
        for r in rows
    ])


@router.post("/{physician_id}/education")
async def add_education(
    physician_id: int,
    req: EducationCreate,
    user: CurrentUser = Depends(require_permission("t_admin_physician:update")),
):
    edu_id = await physician_service.add_education(physician_id, req, user.user_id)
    return success({"id": edu_id}, "添加成功")


@router.put("/{physician_id}/education/{edu_id}")
async def update_education(
    physician_id: int,
    edu_id: int,
    req: EducationUpdate,
    user: CurrentUser = Depends(require_permission("t_admin_physician:update")),
):
    await physician_service.update_education(physician_id, edu_id, req, user.user_id)
    return success(None, "更新成功")


@router.delete("/{physician_id}/education/{edu_id}")
async def delete_education(
    physician_id: int,
    edu_id: int,
    user: CurrentUser = Depends(require_permission("t_admin_physician:update")),
):
    await physician_service.delete_education(physician_id, edu_id, user.user_id)
    return success(None, "已删除")
