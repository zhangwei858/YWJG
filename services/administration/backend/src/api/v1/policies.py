"""制度文档 API 路由。

设计稿第4轮 §三 制度文档 API。
路径前缀：/api/v1/policies
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.medadmin import PolicyCreate, PolicyQuery
from ...services import policy_service

router = APIRouter(prefix="/policies")


@router.get("")
async def list_policies(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    category: str | None = None,
    keyword: str | None = None,
    is_active: int | None = Query(None, ge=0, le=1),
    user: CurrentUser = Depends(require_permission("policy:read")),
):
    """制度文档列表。"""
    req = PolicyQuery(
        page=page, page_size=page_size, category=category,
        keyword=keyword, is_active=is_active,
    )
    result = await policy_service.list_policies(req, user.org_id)
    return success(result)


@router.post("")
async def create_policy(
    req: PolicyCreate,
    user: CurrentUser = Depends(require_permission("policy:write")),
):
    """发布制度。"""
    result = await policy_service.create_policy(req, user.user_id, user.org_id)
    return success(result, "制度已发布")


@router.get("/{policy_id}")
async def get_policy(
    policy_id: int,
    user: CurrentUser = Depends(require_permission("policy:read")),
):
    """制度详情。"""
    result = await policy_service.get_policy(policy_id)
    return success(result)


@router.put("/{policy_id}")
async def update_policy(
    policy_id: int,
    req: PolicyCreate,
    user: CurrentUser = Depends(require_permission("policy:write")),
):
    """更新制度。"""
    result = await policy_service.update_policy(policy_id, req, user.user_id, user.org_id)
    return success(result, "制度已更新")


@router.delete("/{policy_id}")
async def revoke_policy(
    policy_id: int,
    user: CurrentUser = Depends(require_permission("policy:write")),
):
    """撤回制度。"""
    result = await policy_service.revoke_policy(policy_id, user.user_id, user.org_id)
    return success(result, "制度已撤回")
