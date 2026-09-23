"""cooperation-main 数据库 shim：转发 ywjg_common，绑定服务默认库 `public`。

跨域表在 SQL 中显式写 `库名`.`表名`（MySQL 无 search_path）。
"""
from __future__ import annotations

from ywjg_common.database import Database, create_database

db = create_database("public")

__all__ = ["db", "Database", "create_database"]
