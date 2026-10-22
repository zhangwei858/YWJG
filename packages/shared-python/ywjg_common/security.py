"""共享安全模块：JWT 令牌 + AES-256-GCM 加密 + bcrypt 密码 + 数据脱敏。

统一原 162 行完整版与 104 行压缩版两个分叉（功能等价，此处保留完整注释版）。
"""
from __future__ import annotations

import base64
import hashlib
import os
import secrets
import time
import uuid
from typing import Any, Optional

import bcrypt
import jwt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .config import Settings, get_settings


# =====================================================
# AES-256-GCM 敏感数据加密
# =====================================================
class AES256GCM:
    """AES-256-GCM 加密器：用于身份证号、手机号等敏感字段。"""

    def __init__(self, key: bytes):
        if len(key) != 32:
            raise ValueError("AES-256 密钥必须为 32 字节")
        self._key = key

    def encrypt(self, plaintext: str) -> str:
        """加密：返回 base64(nonce + ciphertext + tag)。"""
        if not plaintext:
            return ""
        aesgcm = AESGCM(self._key)
        nonce = os.urandom(12)
        ciphertext_tag = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
        return base64.b64encode(nonce + ciphertext_tag).decode("ascii")

    def decrypt(self, encrypted: str) -> str:
        """解密。"""
        if not encrypted:
            return ""
        aesgcm = AESGCM(self._key)
        raw = base64.b64decode(encrypted)
        nonce = raw[:12]
        ciphertext_tag = raw[12:]
        return aesgcm.decrypt(nonce, ciphertext_tag, None).decode("utf-8")

    @staticmethod
    def mask_phone(phone: str) -> str:
        """手机号脱敏：138****1234。"""
        if not phone or len(phone) < 7:
            return "****"
        return phone[:3] + "****" + phone[-4:]

    @staticmethod
    def mask_id_card(id_card: str) -> str:
        """身份证脱敏：110101********1234。"""
        if not id_card or len(id_card) < 10:
            return "****"
        return id_card[:6] + "********" + id_card[-4:]


# 全局加密器实例（延迟初始化）
_aes: Optional[AES256GCM] = None


def get_aes() -> AES256GCM:
    global _aes
    if _aes is None:
        _aes = AES256GCM(get_settings().aes_key_bytes)
    return _aes


# =====================================================
# bcrypt 密码哈希
# =====================================================
# SHR-029：bcrypt 只消费口令的前 72 字节，超出部分静默丢弃——两个长口令只要前
# 72 字节相同即等价（攻击面显著缩小），含 NUL 的口令还会直接抛 ValueError。
# 统一先做 SHA-256 再 base64（定长 44 字节、无 NUL），口令长度对哈希强度不再有意义。
# 新哈希带 `v2$` 前缀，无此前缀的存量哈希（含 pgcrypto crypt() 生成的 $2a$）按原始
# 字节校验，随各写路径改密自然升级——校验不改库，避免登录路径产生隐式写入。
_HASH_PREFIX_V2 = "v2$"


def _prehash(plain: str) -> bytes:
    return base64.b64encode(hashlib.sha256(plain.encode("utf-8")).digest())


def hash_password(plain: str) -> str:
    """生成 bcrypt hash（cost=12，SHR-029 预哈希版）。"""
    salt = bcrypt.gensalt(rounds=12)
    return _HASH_PREFIX_V2 + bcrypt.hashpw(_prehash(plain), salt).decode("ascii")


def verify_password(plain: str, hashed: str) -> bool:
    """校验密码与 bcrypt hash 是否匹配。

    兼容两类存量哈希：无 `v2$` 前缀的旧版直接 bcrypt、pgcrypto crypt() 的 $2a$ 前缀。
    """
    if not plain or not hashed:
        return False
    try:
        if hashed.startswith(_HASH_PREFIX_V2):
            return bcrypt.checkpw(
                _prehash(plain), hashed[len(_HASH_PREFIX_V2):].encode("ascii")
            )
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


# UACA-022：登录接口对"用户名不存在"的分支也必须走一次同成本 bcrypt，
# 否则响应耗时 ~1.4ms vs ~385ms 可直接枚举有效用户名。
# 该哈希由 cost=12 随机明文生成，不对应任何账号，仅用于消耗等量时间。
# 带 v2$ 前缀：与真实校验走同一条预哈希分支，成本与分支完全一致（SHR-029）。
_DUMMY_PASSWORD_HASH = "v2$$2b$12$.tUXNSGR8GI61HBcamaCcOULprcrjDS/6S3KWrN1CuvHwLBBfwgCW"


def burn_password_verify(plain: str) -> None:
    """执行一次与真实校验同成本的 bcrypt 比对，结果丢弃（恒时化用途）。"""
    verify_password(plain or "", _DUMMY_PASSWORD_HASH)


# =====================================================
# JWT 令牌
# =====================================================
# SHR-033：这些声明由令牌工厂自己写入，任何 extra 都不得覆盖——
# 调用方一旦把 role/type/exp 之类塞进 extra，等于绕过签名去改授权语义
_CORE_CLAIMS = frozenset(
    {"sub", "username", "role", "type", "jti", "iat", "exp", "iss", "pwd_expired"}
)


def create_access_token(
    user_id: int,
    username: str,
    role_code: str,
    extra: Optional[dict[str, Any]] = None,
) -> tuple[str, str, int]:
    """生成 Access Token。返回 (token, jti, expires_in_seconds)。"""
    settings = get_settings()
    jti = uuid.uuid4().hex
    now = int(time.time())
    expire_seconds = settings.jwt_access_expire_minutes * 60
    payload: dict[str, Any] = {}
    if extra:
        conflicts = sorted(set(extra) & _CORE_CLAIMS)
        if conflicts:
            raise ValueError(f"extra 不得覆盖核心 JWT 声明: {', '.join(conflicts)}")
        payload.update(extra)
    payload.update(
        {
            "sub": str(user_id),
            "username": username,
            "role": role_code,
            "type": "access",
            "jti": jti,
            "iat": now,
            "exp": now + expire_seconds,
            "iss": settings.jwt_issuer,
        }
    )
    token = jwt.encode(
        payload, settings.jwt_signing_key, algorithm=settings.jwt_algorithm
    )
    return token, jti, expire_seconds


def create_refresh_token(user_id: int, username: str) -> tuple[str, str, int]:
    """生成 Refresh Token。返回 (token, jti, expires_in_seconds)。"""
    settings = get_settings()
    jti = uuid.uuid4().hex
    now = int(time.time())
    expire_seconds = settings.jwt_refresh_expire_days * 86400
    payload = {
        "sub": str(user_id),
        "username": username,
        "type": "refresh",
        "jti": jti,
        "iat": now,
        "exp": now + expire_seconds,
        "iss": settings.jwt_issuer,
    }
    token = jwt.encode(
        payload, settings.jwt_signing_key, algorithm=settings.jwt_algorithm
    )
    return token, jti, expire_seconds


def decode_token(token: str) -> dict[str, Any]:
    """解码并验证 JWT。验证失败抛 jwt.PyJWTError。

    SHR-015：PyJWT 默认"有 exp 才校验"，缺失即跳过——未传 require 时任何
    内部组件/泄漏密钥可签出永不过期的 token。这里强制要求全部核心声明存在。
    """
    settings = get_settings()
    return jwt.decode(
        token,
        settings.jwt_verify_key,
        algorithms=[settings.jwt_algorithm],
        issuer=settings.jwt_issuer,
        options={"require": ["exp", "iat", "sub", "type", "jti"]},
    )


def generate_password_reset_token(length: int = 32) -> str:
    """生成密码重置随机令牌（非 JWT，用于一次性临时令牌）。"""
    return secrets.token_urlsafe(length)
