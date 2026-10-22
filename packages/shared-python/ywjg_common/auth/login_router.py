"""/auth 登录路由工厂：生成与各服务原 api/v1/login.py 一致的 router。

参数：
- current_user_dep  服务 src/core/dependencies.CurrentUserDep（Annotated 依赖别名）
- ok                服务 src/core/exceptions.success（统一响应包装）

注意：本模块刻意不使用 `from __future__ import annotations`——
端点函数注解需要直接引用闭包里的 current_user_dep / LoginRequest 对象，
字符串化注解会让 FastAPI 解析失败。
"""
from typing import Optional

from fastapi import APIRouter, Header

from . import auth_service
from .schemas import LoginRequest, RefreshRequest
from ..security import decode_token


def build_login_router(current_user_dep, ok):
    """构造与四服务原实现逐端点等价的 /auth 路由。"""
    router = APIRouter(prefix="/auth", tags=["认证"])

    @router.post("/login")
    async def login(req: LoginRequest):
        """用户登录。"""
        return ok(await auth_service.login(req), "登录成功")

    @router.post("/refresh")
    async def refresh(req: RefreshRequest):
        """刷新 Access Token。"""
        return ok(await auth_service.refresh(req.refresh_token), "刷新成功")

    @router.post("/logout")
    async def logout(req: RefreshRequest,
                     authorization: Optional[str] = Header(default=None)):
        """登出：吊销 Refresh Token，并将 Access Token jti 写入黑名单（SHR-002）。

        前端统一经拦截器带 Authorization 头，从这里解析 access jti；
        无效令牌/无头请求仍视为登出成功（不阻断）。
        """
        access_jti = None
        if authorization and authorization.startswith("Bearer "):
            try:
                access_jti = decode_token(authorization.split(None, 1)[1]).get("jti")
            except Exception:
                access_jti = None
        await auth_service.logout(req.refresh_token, access_jti)
        return ok(None, "已登出")

    @router.get("/me")
    async def me(user: current_user_dep):
        """获取当前用户信息。"""
        info = await auth_service.get_current_user_info(user.user_id)
        return ok(info)

    return router
