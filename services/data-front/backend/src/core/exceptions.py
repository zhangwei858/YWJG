"""data-front 异常与统一响应 shim：全量转发 `ywjg_common.exceptions`。

B1 收敛：异常类与全局处理器此前在六服务各存一份，处理器行为却互不一致
（422 校验错误回原生 detail 数组、MySQL 1062 唯一冲突冒成 500）。异常类必须是
同一个对象——共享认证代码经 configure() 注入的 AuthError 与各服务 raise 的
是同一个类，跨服务的 except 才能命中。

因此 `register_exception_handlers` 保持"就是共享那一个函数"（qa-tests/unit/
test_shared_exceptions.py 逐服务断言身份相等）；本服务专属的异常映射另开一个
入口 `register_service_handlers`，由 main.py 在共享注册之后调用。
"""
from __future__ import annotations

import logging

from fastapi import FastAPI

from ywjg_common.exceptions import (
    ApiResponse,
    AppException,
    AuthError,
    CircuitBreakerError,
    ConflictError,
    NotFoundError,
    ParamError,
    PermissionError_,
    ServiceUnavailable,
    ValidationError,
    error,
    register_exception_handlers,
    server_error,
    success,
)

logger = logging.getLogger(__name__)

__all__ = [
    "ApiResponse", "AppException", "AuthError", "CircuitBreakerError", "ConflictError",
    "NotFoundError", "ParamError", "PermissionError_", "ServiceUnavailable",
    "ValidationError", "error", "register_exception_handlers",
    "register_service_handlers", "server_error", "success",
]


def register_service_handlers(app: FastAPI) -> None:
    """源库异常 → 502（DF-011）。

    AdapterError（源库连不上 / 驱动缺失 / 源对象不存在 / 标识符非法）以往落到
    兜底 handler，用户看到"服务器内部错误"——那既不是本服务的错，也不该由用户猜；
    映射成 502（上游不可达）并带上可行动的原文摘要，trace_id 照旧随响应回传。
    """
    from ..engine.source_adapter import AdapterError
    from .redact import mask_error

    async def _handle_adapter_error(_: object, exc: AdapterError):
        logger.warning("源库交互失败：%s", exc)
        # 502 响应体是直接回给调用方的第二个面：驱动原文里常带 TNS 串
        # （HOST/PORT/SERVICE_NAME/USER），必须与落库的测试消息同一口径脱敏
        return server_error(f"源库交互失败：{mask_error(exc)}", code=502)

    app.add_exception_handler(AdapterError, _handle_adapter_error)
