"""uaca-pre 服务配置 shim：转发 ywjg_common，注入服务专属配置。

业务代码保持 `from .config import get_settings` / `from ..config import Settings` 不变。
"""
from __future__ import annotations

import logging

from ywjg_common.config import Settings, init_settings, is_placeholder_aes_key

logger = logging.getLogger(__name__)

_settings = init_settings(app_name="uaca-pre")


def _alert_insecure_encryption_key(settings: Settings) -> None:
    """UACA-015：启动即校验 PII 加密密钥。

    判定与兜底的唯一权威在 `ywjg_common.config.Settings.aes_key_bytes`：占位值/过短
    按未配置处理，非 development/local/test 环境直接 RuntimeError 拒绝启动，
    本地开发才走补零兜底。这里在 import 期触发一次校验并点名告警，
    避免开发环境长期无感运行于众所周知的密钥上。
    """
    key = settings.effective_encryption_key
    key_bytes = settings.aes_key_bytes  # 非本地环境弱密钥在此直接拒绝启动
    if is_placeholder_aes_key(key) or key.encode("utf-8") != key_bytes:
        logger.critical(
            "[UACA-015] ENCRYPTION_KEY %s：手机号/身份证使用不安全的兜底密钥加密，"
            "任何拿到仓库的人均可解密存量密文。请执行 start-dev.sh 生成 "
            ".secrets.local/aes-key，或注入随机 32 字节密钥（openssl rand -base64 24）；"
            "历史数据轮换需另行制定 key_version 方案。",
            "为仓库占位值（众所周知的密钥）" if is_placeholder_aes_key(key)
            else "缺失/长度非 32 字节",
        )


_alert_insecure_encryption_key(_settings)


def get_settings() -> Settings:
    return _settings


__all__ = ["Settings", "get_settings"]
