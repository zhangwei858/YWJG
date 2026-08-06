"""字典管理 API 路由。

设计稿第6轮 §三 字典管理 API。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.system_management import DictItemCreate, DictItemUpdate
from ...services import dict_service

router = APIRouter(prefix="/dicts")


@router.get("")
async def list_dicts(
    user: CurrentUser = Depends(require_permission("system:dict:read")),
):
    """字典分组列表。"""
    result = await dict_service.list_dicts()
    return success(result)


@router.get("/{code}")
async def list_dict_items(
    code: str,
    user: CurrentUser = Depends(require_permission("system:dict:read")),
):
    """指定字典编码下的所有项。"""
    result = await dict_service.list_dict_items(code)
    return success(result)


@router.post("")
async def create_dict_item(
    req: DictItemCreate,
    user: CurrentUser = Depends(require_permission("system:dict:write")),
):
    """新增字典项。"""
    result = await dict_service.create_dict_item(req, user.user_id)
    return success(result, "字典项创建成功")


@router.put("/{item_id}")
async def update_dict_item(
    item_id: int,
    req: DictItemUpdate,
    user: CurrentUser = Depends(require_permission("system:dict:write")),
):
    """更新字典项。"""
    result = await dict_service.update_dict_item(item_id, req, user.user_id)
    return success(result, "字典项更新成功")


@router.delete("/{item_id}")
async def delete_dict_item(
    item_id: int,
    user: CurrentUser = Depends(require_permission("system:dict:write")),
):
    """删除字典项。"""
    result = await dict_service.delete_dict_item(item_id, user.user_id)
    return success(result, "字典项已删除")
