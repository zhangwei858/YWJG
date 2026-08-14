"""当前用户机构 API 路由。"""
from __future__ import annotations

from fastapi import APIRouter

from ...core.dependencies import CurrentUserDep
from ...core.exceptions import success
from ...services import institution_service

router = APIRouter(prefix="/auth", tags=["认证"])


@router.get("/me/org")
async def get_current_org(user: CurrentUserDep):
    """获取当前用户所属机构。"""
    result = await institution_service.get_user_current_org(user.user_id)
    return success(result)
