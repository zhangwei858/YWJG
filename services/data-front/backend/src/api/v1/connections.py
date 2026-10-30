"""源库连接管理 API：CRUD + 测试连接（密码 AES-256-GCM 加密存储，永不明文回显）。"""
from __future__ import annotations

import asyncio
import json
import logging

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import ConflictError, NotFoundError, ValidationError, success
from ...core.redact import mask_error
from ...database import db
from ...engine import source_adapter as adapter
from ...sql import connections as conn_sql
from ywjg_common.security import get_aes

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/connections", tags=["连接管理"])

_DB_TYPES = ("oracle", "mssql")
# 报错文本里的资产信息口径见 core/redact.py（与 502 响应体共用同一套脱敏）
_mask_error = mask_error


class ConnectionIn(BaseModel):
    conn_name: str = Field(min_length=1, max_length=100)
    db_type: str
    host: str = Field(min_length=1, max_length=255)
    port: int = Field(gt=0, lt=65536)
    service_name: str = Field(min_length=1, max_length=255)
    username: str = Field(min_length=1, max_length=128)
    password: str | None = None  # 更新时留空=不改密码
    status: int = Field(default=1, ge=0, le=1)  # P3-3：启停状态限定 0/1


def _validate(c: ConnectionIn) -> None:
    if c.db_type not in _DB_TYPES:
        raise ValidationError(f"db_type 仅支持 {_DB_TYPES}")


def _conn_public(row: dict) -> dict:
    out = dict(row)
    if out.get("last_test_msg"):
        out["last_test_msg"] = _mask_error(out["last_test_msg"], out)
    return out


async def _audit_change(*, user: CurrentUser, action: str, conn_id, before, after) -> None:
    """df_* 表没有审计触发器（trg_audit_* 只建在 public 域），凭据变更在此显式留痕。

    before/after 一律不含密码（明文或密文）：审计行本身不该成为第二个凭据存放点。
    """
    try:
        async with db.transaction() as tx:
            await db.set_user_context(tx, user.user_id, user.username, "df_connection",
                                      role=user.role_code)
            await tx.execute(
                "CALL public.sp_audit_log($1, $2, $3, $4, $5, $6, 0)",
                "datafront", action, "df_connection", str(conn_id),
                json.dumps(before, ensure_ascii=False, default=str) if before else None,
                json.dumps(after, ensure_ascii=False, default=str) if after else None,
            )
    except Exception as exc:  # noqa: BLE001 - 审计落库失败不能阻断业务写入
        logger.warning("连接 %s 变更审计落库失败：%s", conn_id, exc)


def _audit_view(conn: dict, *, password_changed: bool) -> dict:
    return {
        "conn_name": conn["conn_name"], "db_type": conn["db_type"],
        "host": conn["host"], "port": conn["port"],
        "service_name": conn["service_name"], "username": conn["username"],
        "status": conn["status"], "password_changed": password_changed,
    }


@router.get("")
async def list_connections(_: CurrentUser = Depends(require_permission("df:monitor:read"))):
    rows = [_conn_public(r) for r in await conn_sql.list_connections(db)]
    return success(data={"total": len(rows), "items": rows})


@router.post("", status_code=201)
async def create_connection(
    c: ConnectionIn,
    user: CurrentUser = Depends(require_permission("df:connection:write")),
):
    _validate(c)
    if not c.password:
        raise ValidationError("新建连接必须填写密码")
    dup = await conn_sql.get_connection_by_name(db, c.conn_name)
    if dup:
        raise ConflictError(f"连接名已存在：{c.conn_name}（活跃连接的名称唯一，软删后可重建）")
    row = await conn_sql.create_connection(
        db, conn_name=c.conn_name, db_type=c.db_type, host=c.host, port=c.port,
        service_name=c.service_name, username=c.username,
        password_enc=get_aes().encrypt(c.password), created_by=user.user_id,
    )
    await _audit_change(user=user, action="CREATE", conn_id=row["id"],
                        before=None,
                        after={"id": row["id"], **_audit_view(c.model_dump(), password_changed=True)})
    return success(data={"id": row["id"]}, message="连接已创建")


@router.put("/{conn_id}")
async def update_connection(
    conn_id: int,
    c: ConnectionIn,
    user: CurrentUser = Depends(require_permission("df:connection:write")),
):
    _validate(c)
    old = await conn_sql.get_connection(db, conn_id)
    if old is None:
        raise NotFoundError("连接不存在")
    dup = await conn_sql.get_connection_by_name(db, c.conn_name)
    if dup and dup["id"] != conn_id:
        raise ConflictError(f"连接名已存在：{c.conn_name}")
    enc = get_aes().encrypt(c.password) if c.password else None
    await conn_sql.update_connection(
        db, conn_id=conn_id, conn_name=c.conn_name, db_type=c.db_type, host=c.host,
        port=c.port, service_name=c.service_name, username=c.username,
        password_enc=enc, status=c.status,
    )
    # DF-030：改前"换密码"这类动作在库里查不到任何痕迹
    await _audit_change(
        user=user, action="UPDATE", conn_id=conn_id,
        before={"id": conn_id, **_audit_view(old, password_changed=False)},
        after={"id": conn_id, **_audit_view(c.model_dump(), password_changed=bool(enc))},
    )
    return success(message="连接已更新")


@router.delete("/{conn_id}")
async def delete_connection(
    conn_id: int, user: CurrentUser = Depends(require_permission("df:connection:write"))
):
    if await conn_sql.get_connection(db, conn_id) is None:
        raise NotFoundError("连接不存在")
    used = await conn_sql.count_views_using(db, conn_id)
    if used:
        # DF-030：改前 not-found 与"被引用"共用一条 `连接不存在或已被视图引用`，
        # 用户既分不清也改不动
        raise ConflictError(f"该连接被 {used} 个视图引用，请先解绑或改指其它连接")
    await conn_sql.delete_connection(db, conn_id)
    await _audit_change(user=user, action="DELETE", conn_id=conn_id,
                        before={"id": conn_id}, after=None)
    return success(message="连接已删除（软删，历史批次的连接指向仍可追溯）")


@router.post("/{conn_id}/test")
async def test_connection(
    conn_id: int, _: CurrentUser = Depends(require_permission("df:connection:write"))
):
    conn = await conn_sql.get_connection(db, conn_id)
    if conn is None:
        raise NotFoundError("连接不存在")
    cfg = {
        "db_type": conn["db_type"], "host": conn["host"], "port": conn["port"],
        "service_name": conn["service_name"], "username": conn["username"],
        "password": get_aes().decrypt(conn["password_enc"]),
    }
    ok, msg = await asyncio.to_thread(adapter.test_connection, cfg)
    safe = _mask_error(msg, conn)
    if not ok:
        # 原文只进日志，不进库：df_connection 是配置表，任何 df:monitor:read 都能读
        logger.warning("连接测试失败 conn_id=%s: %s", conn_id, msg)
    await conn_sql.touch_test_result(db, conn_id, ok, safe)
    return success(data={"ok": ok, "message": safe})
