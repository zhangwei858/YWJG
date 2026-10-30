"""administration 异常与统一响应 shim：全量转发 `ywjg_common.exceptions`。

B1 收敛：异常类与全局处理器此前在六服务各存一份，处理器行为却互不一致
（422 校验错误回原生 detail 数组、MySQL 1062 唯一冲突冒成 500）。异常类必须是
同一个对象——共享认证代码经 configure() 注入的 AuthError 与各服务 raise 的
是同一个类，跨服务的 except 才能命中。
"""
from __future__ import annotations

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
    success,
)

__all__ = [
    "ApiResponse", "AppException", "AuthError", "CircuitBreakerError", "ConflictError",
    "NotFoundError", "ParamError", "PermissionError_", "ServiceUnavailable",
    "ValidationError", "error", "register_exception_handlers", "success",
]
