"""共享安全响应头中间件（UACA-014 后端侧）。

后端 API 自身不渲染页面，但 /docs、/openapi.json 与所有 JSON 响应同样经浏览器
加载，缺少 CSP/X-Frame-Options 时任何站点都能把服务页面框起来（点击劫持面）。

刻意不发的头：
- Cross-Origin-Opener-Policy：门户(3001)与子应用(3002…)是不同 origin，SSO 依赖
  window.open 的 opener 引用与 postMessage，COOP=same-origin 会直接切断该链路。
- 完整 CSP（default-src 等）：会打断 Swagger UI 的内联脚本，这里只约束嵌入策略。
"""
from __future__ import annotations

from starlette.datastructures import MutableHeaders

SECURITY_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "SAMEORIGIN",
    "Content-Security-Policy": "frame-ancestors 'self'",
    "Referrer-Policy": "same-origin",
}


class SecurityHeadersMiddleware:
    """纯 ASGI 包装：在响应起始处补安全头（已存在则不覆盖，便于网关定制）。"""

    def __init__(self, app, headers: dict[str, str] | None = None) -> None:
        self.app = app
        self.headers = headers or SECURITY_HEADERS

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def _send(message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for key, value in self.headers.items():
                    headers.setdefault(key, value)
            await send(message)

        await self.app(scope, receive, _send)


def add_security_headers(app) -> None:
    """挂到 FastAPI/Starlette 应用（CORS 之后调用，确保头对跨域响应同样生效）。"""
    app.add_middleware(SecurityHeadersMiddleware)
