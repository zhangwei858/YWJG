"""全局异常与统一响应。"""
from __future__ import annotations

import logging
from typing import Any, Optional

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

logger = logging.getLogger(__name__)


# =====================================================
# 业务异常
# =====================================================
class AppException(Exception):
    """业务异常基类。"""

    def __init__(
        self,
        code: int,
        message: str,
        http_status: int = 400,
        details: Optional[dict[str, Any]] = None,
    ):
        self.code = code
        self.message = message
        self.http_status = http_status
        self.details = details
        super().__init__(message)


class AuthError(AppException):
    """认证失败（401）。"""

    def __init__(self, message: str = "认证失败", code: int = 401):
        super().__init__(code=code, message=message, http_status=401)


class PermissionError_(AppException):
    """权限不足（403）。"""

    def __init__(self, message: str = "权限不足", code: int = 403):
        super().__init__(code=code, message=message, http_status=403)


class NotFoundError(AppException):
    """资源不存在（404）。"""

    def __init__(self, message: str = "资源不存在", code: int = 404):
        super().__init__(code=code, message=message, http_status=404)


class ConflictError(AppException):
    """资源冲突（409）。"""

    def __init__(self, message: str = "资源已存在", code: int = 409):
        super().__init__(code=code, message=message, http_status=409)


class ValidationError(AppException):
    """业务校验失败（422）。"""

    def __init__(self, message: str = "数据校验失败", code: int = 422, details=None):
        super().__init__(code=code, message=message, http_status=422, details=details)


# =====================================================
# 统一响应模型
# =====================================================
class ApiResponse(BaseModel):
    """统一 API 响应结构。"""

    code: int = 200
    message: str = "success"
    data: Optional[Any] = None


def success(data: Any = None, message: str = "success") -> dict[str, Any]:
    """成功响应。"""
    return {"code": 200, "message": message, "data": data}


def error(
    code: int, message: str, details: Optional[dict[str, Any]] = None
) -> dict[str, Any]:
    """错误响应。"""
    resp = {"code": code, "message": message, "data": None}
    if details:
        resp["details"] = details
    return resp


# =====================================================
# 异常处理器注册
# =====================================================
def register_exception_handlers(app: FastAPI) -> None:
    """注册全局异常处理器。"""

    @app.exception_handler(AppException)
    async def _handle_app_exc(_: Request, exc: AppException):
        return JSONResponse(
            status_code=exc.http_status,
            content={"code": exc.code, "message": exc.message, "data": exc.details},
        )

    @app.exception_handler(Exception)
    async def _handle_unknown(_: Request, exc: Exception):
        from ..config import get_settings

        settings = get_settings()
        # CM-022: 生产环境禁止 APP_DEBUG 透传内部异常/SQL 细节
        debug_effective = settings.app_debug and settings.app_env != "production"
        msg = str(exc) if debug_effective else "服务器内部错误"
        # 单行记录避免日志出现大段 Traceback 文本（详细栈由 uvicorn/error 日志决定）
        logger.error("未处理异常 %s: %s", type(exc).__name__, exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"code": 500, "message": msg, "data": None},
        )
