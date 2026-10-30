"""源库连接管理 API：CRUD + 测试连接（密码 AES-256-GCM 加密存储，永不明文回显）。"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import NotFoundError, ValidationError, success
from ...database import db
from ...engine import source_adapter as adapter
from ...sql import connections as conn_sql
from ywjg_common.security import get_aes

router = APIRouter(prefix="/connections", tags=["连接管理"])

_DB_TYPES = ("oracle", "mssql")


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


@router.get("")
async def list_connections(_: CurrentUser = Depends(require_permission("df:monitor:read"))):
    return success(data=[dict(r) for r in await conn_sql.list_connections(db)])


@router.post("", status_code=201)
async def create_connection(
    c: ConnectionIn,
    user: CurrentUser = Depends(require_permission("df:connection:write")),
):
    _validate(c)
    if not c.password:
        raise ValidationError("新建连接必须填写密码")
    row = await conn_sql.create_connection(
        db, conn_name=c.conn_name, db_type=c.db_type, host=c.host, port=c.port,
        service_name=c.service_name, username=c.username,
        password_enc=get_aes().encrypt(c.password), created_by=user.user_id,
    )
    return success(data={"id": row["id"]}, message="连接已创建")


@router.put("/{conn_id}")
async def update_connection(
    conn_id: int,
    c: ConnectionIn,
    _: CurrentUser = Depends(require_permission("df:connection:write")),
):
    _validate(c)
    if await conn_sql.get_connection(db, conn_id) is None:
        raise NotFoundError("连接不存在")
    enc = get_aes().encrypt(c.password) if c.password else None
    await conn_sql.update_connection(
        db, conn_id=conn_id, conn_name=c.conn_name, db_type=c.db_type, host=c.host,
        port=c.port, service_name=c.service_name, username=c.username,
        password_enc=enc, status=c.status,
    )
    return success(message="连接已更新")


@router.delete("/{conn_id}")
async def delete_connection(
    conn_id: int, _: CurrentUser = Depends(require_permission("df:connection:write"))
):
    n = await conn_sql.delete_connection(db, conn_id)
    if n == 0:
        raise NotFoundError("连接不存在或已被视图引用，禁止删除")
    return success(message="连接已删除")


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
    await conn_sql.touch_test_result(db, conn_id, ok, msg)
    return success(data={"ok": ok, "message": msg})
