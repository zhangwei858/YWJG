"""cooperation-main 数据库 shim：转发 ywjg_common，绑定服务 search_path。"""
from __future__ import annotations

from ywjg_common.database import Database, create_database

db = create_database("public, admin")

__all__ = ["db", "Database", "create_database"]
