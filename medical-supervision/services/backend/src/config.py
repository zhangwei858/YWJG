"""配置管理：从 .env 读取环境变量。"""
from __future__ import annotations

import base64
from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置（从 .env 文件读取）。"""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore"
    )

    # 数据库
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "medical_supervision"
    db_user: str = "med_admin"
    db_password: str = "MedAdmin@2026!"
    db_pool_min: int = 2
    db_pool_max: int = 10

    # Redis
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_password: str = ""
    redis_db: int = 0
    redis_enabled: bool = False

    # JWT
    jwt_algorithm: str = "HS256"
    jwt_secret_key: str = ""
    jwt_access_expire_minutes: int = 30
    jwt_refresh_expire_days: int = 7
    jwt_issuer: str = "medical-supervision"
    jwt_private_key_path: str = ""
    jwt_public_key_path: str = ""

    # AES
    aes_key: str = ""

    # 应用
    app_name: str = "医院医务监管系统"
    app_env: str = "development"
    app_debug: bool = True
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    # CORS
    cors_origins: str = "http://localhost:5173"

    # 登录安全
    login_max_fail: int = 5
    login_lock_minutes: int = 30

    # 审计日志
    audit_log_retention_days: int = 180

    @field_validator("cors_origins")
    @classmethod
    def _parse_cors(cls, v: str) -> str:
        return v

    @property
    def cors_origin_list(self) -> List[str]:
        """CORS 允许来源列表。"""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def database_url(self) -> str:
        """asyncpg 连接串。"""
        return (
            f"postgresql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    @property
    def aes_key_bytes(self) -> bytes:
        """AES-256-GCM 密钥（32 字节）。从 base64 解码。"""
        if not self.aes_key:
            raise ValueError("AES_KEY 未配置")
        key = base64.b64decode(self.aes_key)
        if len(key) != 32:
            raise ValueError(f"AES_KEY 长度应为 32 字节，实际 {len(key)} 字节")
        return key

    @property
    def jwt_signing_key(self) -> str | bytes:
        """JWT 签名密钥：HS256 返回字符串，RS256 返回 PEM 文件内容。"""
        if self.jwt_algorithm == "HS256":
            if not self.jwt_secret_key:
                raise ValueError("JWT_SECRET_KEY 未配置")
            return self.jwt_secret_key
        elif self.jwt_algorithm.startswith("RS"):
            if not self.jwt_private_key_path:
                raise ValueError("RS256 模式需配置 JWT_PRIVATE_KEY_PATH")
            with open(self.jwt_private_key_path, "r", encoding="utf-8") as f:
                return f.read()
        raise ValueError(f"不支持的 JWT 算法: {self.jwt_algorithm}")

    @property
    def jwt_verify_key(self) -> str | bytes:
        """JWT 验签密钥：HS256 返回字符串，RS256 返回公钥 PEM。"""
        if self.jwt_algorithm == "HS256":
            return self.jwt_secret_key
        elif self.jwt_algorithm.startswith("RS"):
            if not self.jwt_public_key_path:
                raise ValueError("RS256 模式需配置 JWT_PUBLIC_KEY_PATH")
            with open(self.jwt_public_key_path, "r", encoding="utf-8") as f:
                return f.read()
        raise ValueError(f"不支持的 JWT 算法: {self.jwt_algorithm}")


@lru_cache
def get_settings() -> Settings:
    """单例配置。"""
    return Settings()
