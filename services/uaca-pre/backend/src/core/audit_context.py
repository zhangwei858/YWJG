"""请求级审计上下文（uaca-pre）。

配合 ywjg_common.database.set_user_context 使用：
- set_user_context 设置 @app_user_id/@app_user_name/@app_module（触发器消费）
- 本模块补齐 UACA-018 要求的 request_ip / user_agent / user_role 三列数据源：
  中间件把客户端 IP 与 User-Agent 存入 contextvars，写库前 apply_audit_session
  将其与操作人角色一并写入连接级会话变量，sp_audit_log（V3 迁移）读取落库。
"""
from __future__ import annotations

from contextvars import ContextVar
from typing import Optional

from fastapi import Request

_req_ip: ContextVar[Optional[str]] = ContextVar("audit_request_ip", default=None)
_req_ua: ContextVar[Optional[str]] = ContextVar("audit_request_ua", default=None)


def client_ip_of(request: Request) -> Optional[str]:
    """代理场景取 X-Forwarded-For 首段，否则取直连地址。"""
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()[:45] or None
    if request.client is not None and request.client.host:
        return request.client.host[:45]
    return None


def set_request_context(ip: Optional[str], ua: Optional[str]) -> None:
    _req_ip.set(ip)
    _req_ua.set((ua or "")[:256] or None)


def current_request_ip() -> Optional[str]:
    return _req_ip.get()


def current_user_agent() -> Optional[str]:
    return _req_ua.get()


async def apply_audit_session(conn, role_name: Optional[str] = None) -> None:
    """在已 set_user_context 的事务连接上补写 @app_ip/@app_user_agent/@app_role。"""
    await conn.execute(
        "SET @app_ip = $1, @app_user_agent = $2, @app_role = $3",
        _req_ip.get(),
        _req_ua.get(),
        role_name,
    )
