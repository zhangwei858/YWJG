"""请求级中间件：X-Request-ID 链路追踪 + 日志注入（规范 §6.2）。

- RequestIdMiddleware：读入站 X-Request-ID（无则生成 uuid4 hex 前 16 位），
  写入 contextvars，响应头回写，供跨服务串联排障。
- setup_logging()：根日志统一格式，每条日志经 RequestIdLogFilter 自动携带
  当前请求的 request_id（非请求上下文显示 "-"）。

各服务 main.py 统一接入：setup_logging(...) + app.add_middleware(RequestIdMiddleware)。
"""
from __future__ import annotations

import logging
import re
import uuid
from contextvars import ContextVar
from typing import Optional

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# 请求 ID 请求/响应头名
REQUEST_ID_HEADER = "X-Request-ID"

# 非请求上下文（启动期/后台任务）日志显示占位符
_REQUEST_ID_DEFAULT = "-"

# 合法请求 ID：字母数字与 -_. ，最长 64（防注入/防超长响应头）
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

_request_id_var: ContextVar[str] = ContextVar("request_id", default=_REQUEST_ID_DEFAULT)


def get_request_id() -> str:
    """取当前请求 ID（请求上下文外返回 "-"）。"""
    return _request_id_var.get()


def new_request_id() -> str:
    """生成新请求 ID：uuid4 hex 前 16 位（32^16 ≈ 3.4e19，单请求周期内足够）。"""
    return uuid.uuid4().hex[:16]


def _sanitize_request_id(raw: Optional[str]) -> Optional[str]:
    """清洗入站请求 ID：非法或超长一律视为未提供（服务端重新生成）。"""
    if not raw:
        return None
    value = raw.strip()
    if not _REQUEST_ID_RE.fullmatch(value):
        return None
    return value


class RequestIdMiddleware:
    """纯 ASGI 中间件：入站取/生成请求 ID，contextvars 绑定 + 响应头回写。

    纯 ASGI 实现避免 BaseHTTPMiddleware 的额外任务开销与后台任务生命周期问题。
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":  # websocket/lifespan 直通
            await self.app(scope, receive, send)
            return

        inbound = Headers(scope=scope).get(REQUEST_ID_HEADER.lower())
        request_id = _sanitize_request_id(inbound) or new_request_id()
        token = _request_id_var.set(request_id)

        async def send_with_request_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers") or [])
                headers.append(
                    (REQUEST_ID_HEADER.lower().encode("latin-1"), request_id.encode("latin-1"))
                )
                message = dict(message, headers=headers)
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            _request_id_var.reset(token)


class RequestIdLogFilter(logging.Filter):
    """日志过滤器：为每条记录注入 request_id 属性（供 Formatter 的 %(request_id)s）。"""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = _request_id_var.get()
        return True


def setup_logging(level: str = "info") -> None:
    """初始化根日志：统一格式并自动携带请求 ID。

    幂等：先移除根 logger 既有 handler 再重建，重复调用（测试/多入口）不叠加。
    uvicorn 自有 logger（uvicorn / uvicorn.error / uvicorn.access）保留独立
    handler 与格式，不经根 logger 传播，行为不变。

    Args:
        level: 日志级别字符串（settings.log_level，如 "info"），非法值回退 INFO。
    """
    log_level = getattr(logging, str(level).upper(), logging.INFO)
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s [%(levelname)s] [%(request_id)s] %(name)s: %(message)s"
        )
    )
    handler.addFilter(RequestIdLogFilter())
    root = logging.getLogger()
    for existing in list(root.handlers):
        root.removeHandler(existing)
    root.addHandler(handler)
    root.setLevel(log_level)
