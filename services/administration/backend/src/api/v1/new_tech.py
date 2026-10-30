"""新技术准入 API 路由。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.new_tech import NewTechCreate, NewTechQuery, NewTechUpdate
from ...services import new_tech_service

router = APIRouter(prefix="/new-tech")


@router.get("")
async def list_new_techs(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    status: int | None = Query(None, ge=0, le=6),
    tech_name: str | None = None,
    dept_id: int | None = None,
    user: CurrentUser = Depends(require_permission("new_tech:read")),
):
    """新技术准入列表（分页）。"""
    req = NewTechQuery(
        page=page, page_size=page_size, status=status,
        tech_name=tech_name, dept_id=dept_id,
    )
    result = await new_tech_service.list_new_techs(req, user.org_id)
    return success(result)


@router.post("")
async def create_new_tech(
    req: NewTechCreate,
    user: CurrentUser = Depends(require_permission("new_tech:create")),
):
    """提交新技术准入申请。"""
    result = await new_tech_service.create_new_tech(req, user.user_id, user.org_id)
    return success(result, "申请已提交")


@router.get("/{tech_id}")
async def get_new_tech(
    tech_id: int,
    user: CurrentUser = Depends(require_permission("new_tech:read")),
):
    """新技术准入详情。"""
    result = await new_tech_service.get_new_tech(tech_id)
    return success(result)


@router.put("/{tech_id}")
async def update_new_tech(
    tech_id: int,
    req: NewTechUpdate,
    user: CurrentUser = Depends(require_permission("new_tech:approve")),
):
    """新技术审批流转。"""
    result = await new_tech_service.update_new_tech(tech_id, req, user.user_id, user.org_id)
    return success(result, "状态已更新")
