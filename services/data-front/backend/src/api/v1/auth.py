"""data-front 认证 API：me / refresh / logout（SSO 子服务，无登录接口，token 由 uaca-pre 签发）。

前端 @ywjg/shared/auth 初始化固定调用 /auth/me 与 /auth/refresh，
本路由直接转发 `ywjg_common.auth.auth_service` 共享实现，与各子服务共用同一套
白名单轮换协议：原子消费 rt:{jti}（SHR-003）+ 登出写 access 黑名单（SHR-002）。

/me 保留本服务的精简响应形状（前端 auth store 按此消费）。
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Header

from ...core.dependencies import CurrentUserDep
from ...core.exceptions import success
from ywjg_common.auth import auth_service
from ywjg_common.auth.schemas import RefreshRequest
from ywjg_common.security import decode_token

router = APIRouter(prefix="/auth", tags=["认证"])


@router.get("/me")
async def me(user: CurrentUserDep):
    """当前用户信息（供前端 auth store 初始化）。"""
    return success({
        "id": user.user_id,
        "username": user.username,
        "real_name": user.real_name,
        "role_code": user.role_code,
        "role_name": user.role_name,
        "dept_id": user.dept_id,
        "org_id": user.org_id,
        "perms": sorted(user.permissions),
    })


@router.post("/refresh")
async def refresh(req: RefreshRequest):
    """刷新令牌：转发共享实现（rt:{jti} 原子消费轮换 + epoch 世代校验）。"""
    return success(await auth_service.refresh(req.refresh_token))


@router.post("/logout")
async def logout(req: RefreshRequest,
                 authorization: Optional[str] = Header(default=None)):
    """登出：吊销 Refresh Token，并把本次 Access Token 的 jti 写入黑名单（SHR-002）。

    收敛前本服务只删 rt 白名单，登出后手里的 access token 在有效期内照样能用。
    """
    access_jti = None
    if authorization and authorization.startswith("Bearer "):
        try:
            access_jti = decode_token(authorization.split(None, 1)[1]).get("jti")
        except Exception:
            access_jti = None  # 令牌无效也视为登出成功
    await auth_service.logout(req.refresh_token, access_jti)
    return success(None, "已登出")
