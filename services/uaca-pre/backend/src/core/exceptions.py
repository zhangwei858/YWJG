from __future__ import annotations
from typing import Any, Optional
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pymysql.err import IntegrityError
from pydantic import BaseModel
import logging

logger = logging.getLogger(__name__)


class AppException(Exception):
    def __init__(self, code: int, message: str, http_status: int = 400, details: Optional[dict] = None):
        self.code = code
        self.message = message
        self.http_status = http_status
        self.details = details
        super().__init__(message)


class AuthError(AppException):
    def __init__(self, message: str = "认证失败"):
        super().__init__(code=401, message=message, http_status=401)


class PermissionError_(AppException):
    def __init__(self, message: str = "权限不足"):
        super().__init__(code=403, message=message, http_status=403)


class NotFoundError(AppException):
    def __init__(self, message: str = "资源不存在"):
        super().__init__(code=404, message=message, http_status=404)


class ConflictError(AppException):
    def __init__(self, message: str = "资源已存在"):
        super().__init__(code=409, message=message, http_status=409)


class ValidationError(AppException):
    def __init__(self, message: str = "数据校验失败", details: Optional[dict] = None):
        super().__init__(code=422, message=message, http_status=422, details=details)


class ServiceUnavailable(AppException):
    def __init__(self, message: str = "服务暂时不可用"):
        super().__init__(code=503, message=message, http_status=503)


class CircuitBreakerError(AppException):
    def __init__(self, service: str):
        super().__init__(code=503, message=f"{service} 服务熔断中，请稍后重试", http_status=503)


class ApiResponse(BaseModel):
    code: int = 200
    message: str = "success"
    data: Optional[Any] = None


def success(data: Any = None, message: str = "success") -> dict:
    return {"code": 200, "message": message, "data": data}


def error(code: int, message: str, details: Optional[dict] = None) -> dict:
    resp = {"code": code, "message": message, "data": None}
    if details:
        resp["details"] = details
    return resp


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppException)
    async def _handle_app_exc(_: Request, exc: AppException):
        return JSONResponse(status_code=exc.http_status, content={"code": exc.code, "message": exc.message, "data": exc.details})

    # UACA-021：422 校验错误统一为 {code,message,data} 契约，
    # 前端不再拿到 FastAPI 原生 detail 数组（否则提示 [object Object]）
    @app.exception_handler(RequestValidationError)
    async def _handle_validation(_: Request, exc: RequestValidationError):
        errors = [
            {
                "field": ".".join(str(x) for x in err.get("loc", []) if x != "body"),
                "msg": err.get("msg"),
                "type": err.get("type"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={"code": 422, "message": "参数校验失败", "data": {"errors": errors}},
        )

    # UACA-005：唯一索引冲突（软删除行仍占位）以往冒泡成 500「服务器内部错误」，
    # 统一转 409；对外不回显库内表名/索引名，真实异常只进日志
    @app.exception_handler(IntegrityError)
    async def _handle_integrity(_: Request, exc: IntegrityError):
        errno = exc.args[0] if exc.args else None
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
        logger.exception("数据库完整性约束错误: errno=%s", errno)
        return JSONResponse(status_code=500, content={"code": 500, "message": "服务器内部错误", "data": None})

    @app.exception_handler(Exception)
    async def _handle_unknown(_: Request, exc: Exception):
        return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={"code": 500, "message": "服务器内部错误", "data": None})
