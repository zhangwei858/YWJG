"""认证相关 Schema shim：转发 ywjg_common.auth.schemas 共享实现。"""
from __future__ import annotations

from ywjg_common.auth.schemas import (
    LoginRequest,
    LoginResponse,
    RefreshRequest,
    RefreshResponse,
    UserInfo,
)

__all__ = [
    "LoginRequest",
    "LoginResponse",
    "RefreshRequest",
    "RefreshResponse",
    "UserInfo",
]
