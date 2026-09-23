"""审计日志服务 shim：转发 ywjg_common.auth.audit_service 共享实现。"""
from __future__ import annotations

from ..database import db
from ywjg_common.auth.audit_service import configure, list_audit_logs

configure(db=db)

__all__ = ["configure", "list_audit_logs"]
