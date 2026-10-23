"""统一响应契约与全局异常处理器（共享实现）。

六服务原各自维护一份 `core/exceptions.py`：异常类逐字相同，处理器却各写各的——
uaca 有 422/409 收敛，其余四服务把 FastAPI 原生 `detail`（校验失败时是对象数组）
和 MySQL 1062 直接冒到前端，提示渲染成 `[object Object]`、唯一冲突变成 500
（UACA-021/CM-023 簇根因）。本模块是唯一权威，各服务 `core/exceptions.py` 只做转发。

契约：HTTP 状态码与 body.code 一致，body 恒为 `{code, message, data}`。
对外不回显表名/索引名/异常原文（生产环境），细节只进日志。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pymysql.err import IntegrityError
from pydantic import BaseModel

from .audit_context import TRACE_ID_HEADER, current_trace_id
from .config import get_settings

logger = logging.getLogger(__name__)

__all__ = [
    "AppException", "AuthError", "PermissionError_", "NotFoundError", "ConflictError",
    "ValidationError", "ParamError", "ServiceUnavailable", "CircuitBreakerError",
    "ApiResponse", "success", "error", "server_error", "register_exception_handlers",
]


# =====================================================
# 业务异常
# =====================================================
class AppException(Exception):
    """业务异常基类：code 与 HTTP 状态码同源，details 作为 data 回显。"""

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
    """权限不足或凭据状态不允许（403）。"""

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


class ParamError(ValidationError):
    """入参非法（422）。

    bern-drg `excel_reports.py:74` 一直 `from ...core.exceptions import ParamError`，
    但该名字从未在任何服务里定义过——命中 `except ValueError` 分支时抛的是
    ImportError（冒成 500）。收进共享层后这个引用才真正可解析。
    """

    def __init__(self, message: str = "参数错误", details: Optional[dict[str, Any]] = None):
        super().__init__(message=message, details=details)


class ServiceUnavailable(AppException):
    """依赖服务不可用（503）。"""

    def __init__(self, message: str = "服务暂时不可用", code: int = 503):
        super().__init__(code=code, message=message, http_status=503)


class CircuitBreakerError(AppException):
    """熔断打开（503）。"""

    def __init__(self, service: str):
        super().__init__(code=503, message=f"{service} 服务熔断中，请稍后重试", http_status=503)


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


def error(code: int, message: str, details: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """错误响应。"""
    resp: dict[str, Any] = {"code": code, "message": message, "data": None}
    if details:
        resp["details"] = details
    return resp


# =====================================================
# 异常处理器注册
# =====================================================
def _mysql_errno(exc: IntegrityError) -> Optional[int]:
    args = getattr(exc, "args", ())
    return args[0] if args and isinstance(args[0], int) else None


def server_error(message: str = "服务器内部错误", code: int = 500) -> JSONResponse:
    """5xx 响应：对外只给一句可行动的话，trace_id 进 body.data 与响应头。

    运维拿到 trace_id 就能在日志里 grep 到同一请求的堆栈（DF-011/DF-031）；
    在此之前 500 只有一个"服务器内部错误"，用户报障、客服记录都无法关联日志。
    各服务的专属 5xx（如 data-front 的源库 AdapterError→502）也走这里，口径统一。
    """
    trace_id = current_trace_id()
    content: dict[str, Any] = {
        "code": code,
        "message": message,
        "data": {"trace_id": trace_id} if trace_id else None,
    }
    headers = {TRACE_ID_HEADER: trace_id} if trace_id else None
    return JSONResponse(status_code=code, content=content, headers=headers)


def register_exception_handlers(app: FastAPI) -> None:
    """注册全局异常处理器（六服务唯一入口，main.py 调用一次）。"""

    @app.exception_handler(AppException)
    async def _handle_app_exc(_: Request, exc: AppException):
        return JSONResponse(
            status_code=exc.http_status,
            content={"code": exc.code, "message": exc.message, "data": exc.details},
        )

    # 422：Pydantic/FastAPI 校验失败原本回原生 detail 数组，前端只能显示
    # [object Object]；这里收敛成契约结构并把逐字段错误放进 data.errors
    @app.exception_handler(RequestValidationError)
    async def _handle_validation(_: Request, exc: RequestValidationError):
        errors = [
            {
                "field": ".".join(str(x) for x in err.get("loc", []) if x not in ("body",)),
                "msg": err.get("msg"),
                "type": err.get("type"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={"code": 422, "message": "参数校验失败", "data": {"errors": errors}},
        )

    # 409：唯一索引冲突（含"软删除行仍占位"）以往冒泡成 500「服务器内部错误」，
    # 用户既看不懂也改不动；对外只给可行动的提示，真实异常进日志
    @app.exception_handler(IntegrityError)
    async def _handle_integrity(_: Request, exc: IntegrityError):
        errno = _mysql_errno(exc)
        if errno == 1062:
            logger.warning("唯一约束冲突: %s", exc)
            return JSONResponse(
                status_code=409,
                content={
                    "code": 409,
                    "message": "数据已存在，请检查编码/名称等唯一字段（已删除的历史记录仍会占用）",
                    "data": None,
                },
            )
        if errno == 1451:  # 外键：子记录仍存在，不可删除
            logger.warning("外键约束拦截删除: %s", exc)
            return JSONResponse(
                status_code=409,
                content={
                    "code": 409,
                    "message": "该记录仍被其他数据引用，无法删除",
                    "data": None,
                },
            )
        logger.exception(
            "数据库完整性约束错误: errno=%s（trace_id=%s）", errno, current_trace_id() or "-"
        )
        return server_error()

    @app.exception_handler(Exception)
    async def _handle_unknown(_: Request, exc: Exception):
        settings = get_settings()
        # 生产环境禁止 APP_DEBUG 透传内部异常/SQL 细节（CM-022）
        debug_effective = settings.app_debug and settings.app_env != "production"
        msg = str(exc) if debug_effective else "服务器内部错误"
        # 兜底必须留堆栈：只记异常名等于没有现场，trace_id 让用户报障能定位到这一行
        logger.exception(
            "未处理异常 %s（trace_id=%s）: %s",
            type(exc).__name__,
            current_trace_id() or "-",
            exc,
        )
        return server_error(msg)
