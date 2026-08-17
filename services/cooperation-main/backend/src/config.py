"""cooperation-main 服务配置 shim：转发 ywjg_common，注入服务专属配置。

业务代码保持 `from .config import get_settings` / `from ..config import Settings` 不变。
"""
from __future__ import annotations

from ywjg_common.config import Settings, init_settings

_settings = init_settings(app_name="cooperation-main")


def get_settings() -> Settings:
    return _settings


__all__ = ["Settings", "get_settings"]
