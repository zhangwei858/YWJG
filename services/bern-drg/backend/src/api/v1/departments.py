"""科室 API（bern-drg 服务，供前端筛选使用）。"""
from __future__ import annotations
from fastapi import APIRouter, Depends
from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...database import db

router = APIRouter(prefix="/departments")


@router.get("")
async def list_departments(
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    rows = await db.fetch(
        "SELECT id, dept_code, dept_name, parent_id, category, sort_order, status "
        "FROM `public`.`department` WHERE is_deleted = 0 ORDER BY sort_order, id"
    )
    return success(rows)


@router.get("/tree")
async def list_departments_tree(
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    return success(await db.fetch(
        "SELECT id, dept_code, dept_name, parent_id, category, sort_order, status "
        "FROM `public`.`department` WHERE is_deleted = 0 ORDER BY sort_order, id"
    ))
