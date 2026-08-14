"""认证 API：登录、登出、刷新、当前用户。"""
from __future__ import annotations

from fastapi import APIRouter

from ...core.dependencies import CurrentUserDep
from ...core.exceptions import success
from ...schemas.login import LoginRequest, RefreshRequest
from ...services import auth_service

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/login")
async def login(req: LoginRequest):
    """用户登录。"""
    return success(await auth_service.login(req), "登录成功")


@router.post("/refresh")
async def refresh(req: RefreshRequest):
    """刷新 Access Token。"""
    return success(await auth_service.refresh(req.refresh_token), "刷新成功")


@router.post("/logout")
async def logout(req: RefreshRequest):
    """登出（吊销 Refresh Token）。"""
    await auth_service.logout(req.refresh_token)
    return success(None, "已登出")


@router.get("/me")
async def me(user: CurrentUserDep):
    """获取当前用户信息。"""
    info = await auth_service.get_current_user_info(user.user_id)
    return success(info)
