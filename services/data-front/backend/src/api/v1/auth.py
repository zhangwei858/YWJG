"""data-front 认证 API：me / refresh / logout（SSO 子服务，无登录接口，token 由 uaca-pre 签发）。

前端 @ywjg/shared/auth 初始化固定调用 /auth/me 与 /auth/refresh，
本路由与 bern-drg 等子服务保持一致的 Redis 白名单轮换协议。
"""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from ...core.dependencies import CurrentUserDep
from ...core.exceptions import AuthError, success
from ...database import db
from ...redis_client import redis_client
from ywjg_common.security import create_access_token, create_refresh_token, decode_token

router = APIRouter(prefix="/auth", tags=["认证"])

RT_KEY_PREFIX = "rt:"
EPOCH_KEY_PREFIX = "rt-epoch:"


class RefreshRequest(BaseModel):
    refresh_token: str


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
    """刷新令牌：轮换 Refresh Token（与各子服务同协议：rt:{jti} 白名单 + epoch 世代）。"""
    try:
        payload = decode_token(req.refresh_token)
    except Exception:
        raise AuthError("刷新令牌无效或已过期")
    if payload.get("type") != "refresh":
        raise AuthError("令牌类型错误")

    jti = payload.get("jti")
    stored = await redis_client.get(f"{RT_KEY_PREFIX}{jti}")
    if stored is None:
        raise AuthError("刷新令牌已失效，请重新登录")

    user_id_stored, _, token_epoch = stored.partition(":")
    current_epoch = await redis_client.get(f"{EPOCH_KEY_PREFIX}{payload['sub']}") or "0"
    if str(payload["sub"]) != user_id_stored or token_epoch != current_epoch:
        raise AuthError("刷新令牌已失效，请重新登录")

    row = await db.fetchrow(
        """
        SELECT u.id, u.username, u.status, r.role_code
        FROM `public`.`sys_user` u JOIN `public`.`sys_role` r ON u.role_id = r.id
        WHERE u.id = $1 AND u.is_deleted = 0
        """,
        int(payload["sub"]),
    )
    if row is None:
        raise AuthError("用户不存在")
    if row["status"] != 1:
        raise AuthError("账户已被禁用")

    access_token, _, access_expire = create_access_token(
        user_id=row["id"], username=row["username"], role_code=row["role_code"]
    )
    new_refresh_token, new_jti, new_expire = create_refresh_token(
        user_id=row["id"], username=row["username"]
    )
    await redis_client.delete(f"{RT_KEY_PREFIX}{jti}")
    await redis_client.set(
        f"{RT_KEY_PREFIX}{new_jti}",
        f"{row['id']}:{current_epoch}",
        expire=new_expire,
    )
    return success({
        "access_token": access_token,
        "refresh_token": new_refresh_token,
        "token_type": "Bearer",
        "expires_in": access_expire,
    })


@router.post("/logout")
async def logout(req: RefreshRequest):
    """登出：吊销 Refresh Token。"""
    try:
        payload = decode_token(req.refresh_token)
        if payload.get("type") == "refresh":
            await redis_client.delete(f"{RT_KEY_PREFIX}{payload.get('jti')}")
    except Exception:
        pass  # 令牌无效也视为登出成功
    return success(None, "已登出")
