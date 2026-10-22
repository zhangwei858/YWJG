"""医疗机构 API 路由。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import NotFoundError, success
from ...schemas.institution import InstitutionCreate, InstitutionUpdate
from ...services import institution_service

router = APIRouter(prefix="/institutions", tags=["医疗机构"])


@router.get("")
async def list_institutions(
    user: CurrentUser = Depends(require_permission("institution:read")),
):
    """获取机构列表。"""
    result = await institution_service.list_institutions()
    return success(result)


@router.get("/{institution_id}")
async def get_institution(
    institution_id: int,
    user: CurrentUser = Depends(require_permission("institution:read")),
):
    """获取机构详情。"""
    result = await institution_service.get_institution(institution_id)
    if not result:
        raise NotFoundError("机构不存在")
    return success(result)


@router.post("")
async def create_institution(
    data: InstitutionCreate,
    user: CurrentUser = Depends(require_permission("institution:write")),
):
    """创建机构。"""
    result = await institution_service.create_institution(data, user.user_id)
    return success(result, "创建成功")


@router.put("/{institution_id}")
async def update_institution(
    institution_id: int,
    data: InstitutionUpdate,
    user: CurrentUser = Depends(require_permission("institution:write")),
):
    """更新机构。"""
    result = await institution_service.update_institution(
        institution_id, data, user.user_id
    )
    return success(result, "更新成功")


@router.delete("/{institution_id}")
async def delete_institution(
    institution_id: int,
    user: CurrentUser = Depends(require_permission("institution:write")),
):
    """软删除机构。"""
    result = await institution_service.delete_institution(institution_id, user.user_id)
    # CM-020: 删除不存在/已删除的机构返回 404，不再静默成功
    if not result:
        raise NotFoundError("机构不存在或已删除")
    return success(None, "删除成功")
