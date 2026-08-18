"""data-front 配置 shim。"""
from __future__ import annotations

from ywjg_common.config import Settings, init_settings

_settings = init_settings(app_name="data-front")


def get_settings() -> Settings:
    return _settings
