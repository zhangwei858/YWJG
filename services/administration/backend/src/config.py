from __future__ import annotations
import logging
import os
from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "administration"
    app_env: str = "development"
    app_debug: bool = False

    db_host: str = Field(default="postgresql", alias="DB_HOST")
    db_port: int = Field(default=5432, alias="DB_PORT")
    db_name: str = Field(default="medical_supervision", alias="DB_NAME")
    db_user: str = Field(default="med_admin", alias="DB_USER")
    db_password: str = Field(default="", alias="DB_PASSWORD")

    redis_host: str = Field(default="redis", alias="REDIS_HOST")
    redis_port: int = Field(default=6379, alias="REDIS_PORT")
    redis_password: str = Field(default="", alias="REDIS_PASSWORD")
    redis_enabled: bool = Field(default=False, alias="REDIS_ENABLED")

    jwt_algorithm: str = Field(default="RS256", alias="JWT_ALGORITHM")
    jwt_access_expire_minutes: int = Field(default=30, alias="JWT_ACCESS_EXPIRE_MINUTES")
    jwt_refresh_expire_days: int = Field(default=7, alias="JWT_REFRESH_EXPIRE_DAYS")
    jwt_issuer: str = Field(default="medical-supervision", alias="JWT_ISSUER")

    encryption_key: str = Field(default="", alias="ENCRYPTION_KEY")

    @property
    def jwt_signing_key(self) -> str:
        key_path = os.getenv("JWT_PRIVATE_KEY_PATH", "/app/secrets/jwt-private.pem")
        with open(key_path, "r") as f:
            return f.read()

    @property
    def jwt_verify_key(self) -> str:
        key_path = os.getenv("JWT_PUBLIC_KEY_PATH", "/app/secrets/jwt-public.pem")
        with open(key_path, "r") as f:
            return f.read()

    @property
    def aes_key_bytes(self) -> bytes:
        key = self.encryption_key
        if len(key) < 32:
            if self.app_env == "production":
                raise RuntimeError(
                    "ENCRYPTION_KEY must be configured (>=32 chars) in production"
                )
            logging.getLogger(__name__).critical(
                "ENCRYPTION_KEY missing/too short: using insecure padded key "
                "(dev-only fallback). Set ENCRYPTION_KEY (32+ chars) for AES-256."
            )
            key = key.ljust(32, "0")
        return key[:32].encode("utf-8")

    cors_origin_list: List[str] = Field(
        default=[
            "http://localhost:3001",
            "http://localhost:3002",
            "http://localhost:3003",
            "http://localhost:3004",
            "http://localhost:3005",
            "http://localhost:3006",
        ],
        alias="CORS_ORIGINS",
    )
    login_max_fail: int = Field(default=5, alias="LOGIN_MAX_FAIL")
    login_lock_minutes: int = Field(default=15, alias="LOGIN_LOCK_MINUTES")
    log_level: str = Field(default="info", alias="LOG_LEVEL")

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "case_sensitive": True}


_settings = None


def get_settings():
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
