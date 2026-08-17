"""uaca-pre 数据库 shim：转发 ywjg_common（沿用默认 search_path，与原实现一致）。"""
from __future__ import annotations

from ywjg_common.database import Database, create_database

db = create_database()

__all__ = ["db", "Database", "create_database"]
