"""uaca-pre 服务配置 shim：转发 ywjg_common，注入服务专属配置。

业务代码保持 `from .config import get_settings` / `from ..config import Settings` 不变。
"""
from __future__ import annotations

import logging

from ywjg_common.config import Settings, init_settings

logger = logging.getLogger(__name__)

_settings = init_settings(app_name="uaca-pre")


def _alert_insecure_encryption_key(settings: Settings) -> None:
    """UACA-015：开发态密钥告警。

    共享 config 已做 CRITICAL 告警与长度校验（<32 字节 dev 兜底、>32 字节 RuntimeError）；
    这里在服务启动时再做一次显式检查，把"仓库占位密钥"这类典型情形点名提示，
    避免开发环境长期无感运行于众所周知的密钥上。
    """
    key = (settings.encryption_key or "").strip()
    if not key or len(key.encode("utf-8")) != 32:
        logger.critical(
            "[UACA-015] ENCRYPTION_KEY 缺失/长度非 32 字节：手机号/身份证字段使用不安全的"
            " dev 兜底密钥（padded）加密，任何拿到仓库的人均可解密存量密文。"
            "请通过环境变量注入随机 32 字节密钥（openssl rand -base64 32），"
            "并为历史数据制定 key_version 轮换方案。"
        )
    elif key.startswith(("your_", "change", "placeholder", "test")) or "!!!" in key:
        logger.critical(
            "[UACA-015] ENCRYPTION_KEY 为仓库内占位值（众所周知的密钥）："
            "PII 加密形同虚设。请立即更换为随机密钥并重加密存量数据。"
        )


_alert_insecure_encryption_key(_settings)


def get_settings() -> Settings:
    return _settings


__all__ = ["Settings", "get_settings"]
