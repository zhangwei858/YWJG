"""data-front 数据库 shim：search_path 绑定 datafront（唯一写者）。"""
from __future__ import annotations

from ywjg_common.database import Database, create_database

db = create_database("datafront, public")

__all__ = ["db", "Database", "create_database"]
