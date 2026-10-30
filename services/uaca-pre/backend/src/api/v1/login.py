"""认证 API：登录、登出、刷新、当前用户。

UACA-006：logout 同步吊销当前 access token（从 Authorization 头解析 jti 写黑名单，
get_current_user 消费黑名单），不再只吊销 refresh token。
"""
from __future__ import annotations

import jwt

from fastapi import APIRouter, Header

from ...core.dependencies import CurrentUserDep
from ...core.exceptions import success
from ...core.security import decode_token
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
async def logout(req: RefreshRequest, authorization: str | None = Header(default=None)):
    """登出：吊销 Refresh Token；若携带 Bearer，将当前 access token jti 一并加入黑名单。"""
    access_jti = None
    access_exp = None
    if authorization and authorization.lower().startswith("bearer "):
        try:
            payload = decode_token(authorization[7:].strip())
            if payload.get("type") == "access":
                access_jti = payload.get("jti")
                # UACA-P2F：携带 exp 供黑名单按剩余有效期计算 TTL
                access_exp = payload.get("exp")
        except jwt.PyJWTError:
            pass  # 无效 token 无需黑名单（校验侧本就拒绝）
    await auth_service.logout(req.refresh_token, access_jti=access_jti, access_exp=access_exp)
    return success(None, "已登出")


@router.get("/me")
async def me(user: CurrentUserDep):
    """获取当前用户信息。"""
    info = await auth_service.get_current_user_info(user.user_id)
    return success(info)
