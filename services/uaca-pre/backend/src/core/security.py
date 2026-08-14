from __future__ import annotations
import base64
import os
import secrets
import time
import uuid
from typing import Any, Optional

import bcrypt
import jwt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from ..config import Settings, get_settings


class AES256GCM:
    def __init__(self, key: bytes):
        if len(key) != 32:
            raise ValueError("AES-256 密钥必须为 32 字节")
        self._key = key

    def encrypt(self, plaintext: str) -> str:
        if not plaintext:
            return ""
        aesgcm = AESGCM(self._key)
        nonce = os.urandom(12)
        ciphertext_tag = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
        return base64.b64encode(nonce + ciphertext_tag).decode("ascii")

    def decrypt(self, encrypted: str) -> str:
        if not encrypted:
            return ""
        aesgcm = AESGCM(self._key)
        raw = base64.b64decode(encrypted)
        nonce = raw[:12]
        ciphertext_tag = raw[12:]
        return aesgcm.decrypt(nonce, ciphertext_tag, None).decode("utf-8")

    @staticmethod
    def mask_phone(phone: str) -> str:
        if not phone or len(phone) < 7:
            return "****"
        return phone[:3] + "****" + phone[-4:]

    @staticmethod
    def mask_id_card(id_card: str) -> str:
        if not id_card or len(id_card) < 10:
            return "****"
        return id_card[:6] + "********" + id_card[-4:]


_aes: Optional[AES256GCM] = None


def get_aes() -> AES256GCM:
    global _aes
    if _aes is None:
        _aes = AES256GCM(get_settings().aes_key_bytes)
    return _aes


def hash_password(plain: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain.encode("utf-8"), salt).decode("ascii")


def verify_password(plain: str, hashed: str) -> bool:
    if not plain or not hashed:
        return False
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_access_token(user_id: int, username: str, role_code: str, extra: Optional[dict[str, Any]] = None) -> tuple[str, str, int]:
    settings = get_settings()
    jti = uuid.uuid4().hex
    now = int(time.time())
    expire_seconds = settings.jwt_access_expire_minutes * 60
    payload = {"sub": str(user_id), "username": username, "role": role_code, "type": "access", "jti": jti, "iat": now, "exp": now + expire_seconds, "iss": settings.jwt_issuer}
    if extra:
        payload.update(extra)
    token = jwt.encode(payload, settings.jwt_signing_key, algorithm=settings.jwt_algorithm)
    return token, jti, expire_seconds


def create_refresh_token(user_id: int, username: str) -> tuple[str, str, int]:
    settings = get_settings()
    jti = uuid.uuid4().hex
    now = int(time.time())
    expire_seconds = settings.jwt_refresh_expire_days * 86400
    payload = {"sub": str(user_id), "username": username, "type": "refresh", "jti": jti, "iat": now, "exp": now + expire_seconds, "iss": settings.jwt_issuer}
    token = jwt.encode(payload, settings.jwt_signing_key, algorithm=settings.jwt_algorithm)
    return token, jti, expire_seconds


def decode_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    return jwt.decode(token, settings.jwt_verify_key, algorithms=[settings.jwt_algorithm], issuer=settings.jwt_issuer)


def generate_password_reset_token(length: int = 32) -> str:
    return secrets.token_urlsafe(length)
