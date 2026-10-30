"""uaca-pre 安全模块 shim：转发 ywjg_common 统一安全实现。"""
from __future__ import annotations

from ywjg_common.security import (
    AES256GCM,
    burn_password_verify,
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_password_reset_token,
    get_aes,
    hash_password,
    verify_password,
)

__all__ = [
    "AES256GCM",
    "get_aes",
    "hash_password",
    "verify_password",
    "burn_password_verify",
    "create_access_token",
    "create_refresh_token",
    "decode_token",
    "generate_password_reset_token",
]
