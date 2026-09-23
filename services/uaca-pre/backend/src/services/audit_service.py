"""审计日志服务 shim：转发 ywjg_common.auth.audit_service 共享实现。

audit_log 的 owner 为 uaca-pre（约定 2.2），本服务只读查询与 cooperation-main
共用 ywjg_common 实现。
"""
from __future__ import annotations

from ..database import db
from ywjg_common.auth.audit_service import configure, list_audit_logs

configure(db=db)

__all__ = ["configure", "list_audit_logs"]
