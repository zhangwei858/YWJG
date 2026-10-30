"""视图对接配置 API：主档 CRUD + 元数据发现（TEMP 同名直通）+ 字段映射 + 试跑 + DDL 生成。

TEMP 方案声明（用户 2026-08-18 确认为临时实现，后续必须重构）：
  "同名直通 + 自动生成 DDL" 仅作开荒期降低对接门槛用，安全边界依赖
  列名白名单正则 + information_schema 存在性校验 + $n 占位符绑定三重缓解，
  重构方向见 docs/data-front服务设计方案.md 3.4 节。
"""
from __future__ import annotations

import asyncio
import re

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import ConflictError, NotFoundError, ValidationError, success
from ...database import db
from ...engine import source_adapter as adapter
from ...engine.sync_runner import PG_IDENT_RE, test_view_preview
from ...sql import connections as conn_sql
from ...sql import views as view_sql
from ywjg_common.security import get_aes

router = APIRouter(prefix="/views", tags=["视图对接配置"])

_SYNC_MODES = ("incremental", "full", "group_refresh", "file_import")
# 允许界面设置的状态机流转
_STATUSES = ("draft", "mapping", "tested", "live", "paused", "error")


def _safe_ident(v: str | None, field: str, required: bool = False) -> str | None:
    if v is None or v == "":
        if required:
            raise ValidationError(f"{field} 不能为空")
        return None
    if not PG_IDENT_RE.match(v):
        raise ValidationError(f"{field} 非法: {v!r}")
    return v


class ViewUpdateIn(BaseModel):
    source_conn_id: int | None = None
    source_object: str | None = None
    sync_mode: str | None = None
    uniq_field: str | None = None
    relation_field: str | None = None
    watermark_field: str | None = None
    status: str | None = None
    remark: str | None = Field(default=None, max_length=500)


class FieldMapIn(BaseModel):
    seq: int = 0
    source_field: str = Field(min_length=1, max_length=128)
    source_type_raw: str | None = None
    target_column: str = Field(min_length=1, max_length=64)
    target_type: str | None = None
    transform_type: str = "direct"
    required_yn: int = 0
    pk_yn: int = 0
    remark: str | None = None


@router.get("")
async def list_views(
    status: str | None = None,
    _: CurrentUser = Depends(require_permission("df:monitor:read")),
):
    return success(data=[dict(r) for r in await view_sql.list_views(db, status)])


@router.get("/{view_id}")
async def get_view(
    view_id: int, _: CurrentUser = Depends(require_permission("df:monitor:read"))
):
    v = await view_sql.get_view(db, view_id)
    if v is None:
        raise NotFoundError("视图不存在")
    maps = await view_sql.list_field_maps(db, view_id)
    wm = await view_sql.get_watermark(db, view_id)
    return success(data={"view": dict(v), "fields": [dict(m) for m in maps],
                         "watermark": dict(wm) if wm else None})


@router.put("/{view_id}")
async def update_view(
    view_id: int,
    body: ViewUpdateIn,
    _: CurrentUser = Depends(require_permission("df:view:write")),
):
    if await view_sql.get_view(db, view_id) is None:
        raise NotFoundError("视图不存在")
    # P2-1：局部更新语义——只更新请求显式传入的字段（model_fields_set 区分
    # "未传"与"传 null"），修复原全量覆盖导致漏传字段被清空/重置为默认值
    fs = body.model_fields_set
    fields: dict = {}
    if "source_conn_id" in fs:
        fields["source_conn_id"] = body.source_conn_id
    if "source_object" in fs:
        fields["source_object"] = _safe_ident(body.source_object, "source_object", required=True)
    if "sync_mode" in fs:
        if body.sync_mode is None:
            raise ValidationError("sync_mode 不能为空")
        if body.sync_mode not in _SYNC_MODES:
            raise ValidationError(f"sync_mode 仅支持 {_SYNC_MODES}")
        fields["sync_mode"] = body.sync_mode
    if "status" in fs:
        if body.status is None:
            raise ValidationError("status 不能为空")
        if body.status not in _STATUSES:
            raise ValidationError(f"status 仅支持 {_STATUSES}")
        fields["status"] = body.status
    if "uniq_field" in fs:
        fields["uniq_field"] = _safe_ident(body.uniq_field, "uniq_field")
    if "relation_field" in fs:
        fields["relation_field"] = _safe_ident(body.relation_field, "relation_field")
    if "watermark_field" in fs:
        fields["watermark_field"] = _safe_ident(body.watermark_field, "watermark_field")
    if "remark" in fs:
        fields["remark"] = body.remark
    if fields:
        await view_sql.update_view_fields(db, view_id=view_id, fields=fields)
    return success(message="视图配置已更新")


async def _decrypted_cfg(conn_id: int) -> dict:
    conn = await conn_sql.get_connection(db, conn_id)
    if conn is None:
        raise NotFoundError("源连接不存在")
    return {
        "db_type": conn["db_type"], "host": conn["host"], "port": conn["port"],
        "service_name": conn["service_name"], "username": conn["username"],
        "password": get_aes().decrypt(conn["password_enc"]),
    }


@router.post("/{view_id}/discover")
async def discover_fields(
    view_id: int,
    _: CurrentUser = Depends(require_permission("df:view:write")),
):
    """源库元数据发现 → 同名直通生成映射（TEMP 方案，见文件头声明）。"""
    v = await view_sql.get_view(db, view_id)
    if v is None:
        raise NotFoundError("视图不存在")
    if v["source_conn_id"] is None:
        raise ValidationError("请先为视图指定源连接")
    if v["status"] == "live":
        # P2-5：状态机保护——live 视图覆盖映射会破坏在跑任务的列契约
        raise ConflictError("视图已上线（live），请先暂停（paused）后再执行元数据发现")
    cfg = await _decrypted_cfg(v["source_conn_id"])
    fields = await asyncio.to_thread(adapter.discover, cfg, v["source_object"])
    # 同名直通：源字段名 → 同名小写目标列；源类型原样登记
    rows = [
        (i + 1, f["name"], f["type"], f["name"], None, "direct", 0, 0, None)
        for i, f in enumerate(fields)
    ]
    async with db.transaction() as conn:
        await view_sql.replace_field_maps(conn, view_def_id=view_id, rows=rows)
        if v["status"] == "draft":
            await view_sql.update_view(
                conn, view_id=view_id, source_conn_id=v["source_conn_id"],
                source_object=v["source_object"], sync_mode=v["sync_mode"],
                uniq_field=v["uniq_field"], relation_field=v["relation_field"],
                watermark_field=v["watermark_field"], status="mapping",
                remark=v["remark"],
            )
    return success(data={"fields": fields, "mapped": len(rows)},
                   message=f"已按同名直通生成 {len(rows)} 列映射（TEMP）")


@router.get("/{view_id}/fields")
async def get_fields(
    view_id: int, _: CurrentUser = Depends(require_permission("df:monitor:read"))
):
    return success(data=[dict(m) for m in await view_sql.list_field_maps(db, view_id)])


@router.post("/{view_id}/fields")
async def replace_fields(
    view_id: int,
    maps: list[FieldMapIn],
    _: CurrentUser = Depends(require_permission("df:view:write")),
):
    v = await view_sql.get_view(db, view_id)
    if v is None:
        raise NotFoundError("视图不存在")
    if v["status"] == "live":
        # P2-5：状态机保护——live 视图覆盖映射会破坏在跑任务的列契约
        raise ConflictError("视图已上线（live），请先暂停（paused）后再修改字段映射")
    for m in maps:
        _safe_ident(m.target_column, "target_column", required=True)
    rows = [
        (m.seq, m.source_field, m.source_type_raw, m.target_column, m.target_type,
         m.transform_type, m.required_yn, m.pk_yn, m.remark)
        for m in maps
    ]
    async with db.transaction() as conn:
        await view_sql.replace_field_maps(conn, view_def_id=view_id, rows=rows)
    return success(message=f"已保存 {len(rows)} 列映射")


@router.post("/{view_id}/preview-run")
async def preview_run(
    view_id: int,
    limit: int = Query(default=100, ge=1, le=500),  # P3-2：limit 下限 ge=1
    _: CurrentUser = Depends(require_permission("df:view:write")),
):
    """试跑：拉取源前 N 行 + 空值率（只读不写）。"""
    v = await view_sql.get_view(db, view_id)
    if v is None:
        raise NotFoundError("视图不存在")
    if v["source_conn_id"] is None:
        raise ValidationError("请先为视图指定源连接")
    cfg = await _decrypted_cfg(v["source_conn_id"])
    data = await test_view_preview(cfg, v["source_object"], limit=limit)
    return success(data=data)


@router.post("/{view_id}/generate-ddl")
async def generate_ddl(
    view_id: int,
    _: CurrentUser = Depends(require_permission("df:view:write")),
):
    """TEMP：按字段映射生成 ods 建表 DDL 草稿（登记 df_ddl_history，落库走 migration 纪律）。"""
    v = await view_sql.get_view(db, view_id)
    if v is None:
        raise NotFoundError("视图不存在")
    if not re.match(PG_IDENT_RE.pattern, v["target_table"]):
        raise ValidationError(f"目标表名非法: {v['target_table']!r}")
    maps = await view_sql.list_field_maps(db, view_id)
    if not maps:
        raise ValidationError("无字段映射，请先执行元数据发现")

    lines = [
        f"-- TEMP 自动生成（同名直通）：视图 {v['view_code']} → {v['target_table']}",
        f"-- 生成后请落成 V{{n+1}}__xxx.sql 走 Migration Runner，禁止直接在库上执行",
        f"CREATE TABLE IF NOT EXISTS datafront.{v['target_table']} (",
        "  `_id` BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,",
        "  `org_id` BIGINT NOT NULL DEFAULT 1,",
        "  `source_system` VARCHAR(64) NULL,",
        "  `sync_batch_id` BIGINT NULL,",
        "  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),",
        "  `is_revoked` SMALLINT NOT NULL DEFAULT 0,",
    ]
    cols = [(_safe_ident(m["target_column"], "target_column"),
             _to_mysql_type(m["source_type_raw"])) for m in maps]
    for col, mysql_t in cols:
        lines.append(f"  `{col}` {mysql_t} NULL,")
    uniq = _safe_ident(v["uniq_field"], "uniq_field")
    if uniq:
        # MySQL 不允许整列 TEXT 进索引：唯一键成员为 TEXT 时按 191 字符前缀建（utf8mb4 767 字节安全）
        key = f"`{uniq}`(191)" if any(c == uniq and t == "TEXT" for c, t in cols) else f"`{uniq}`"
        lines.append(f"  UNIQUE KEY (`org_id`, {key})")
    else:
        lines[-1] = lines[-1].rstrip(",")
    lines.append(") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci "
                 "ROW_FORMAT=DYNAMIC;")

    ddl = "\n".join(lines)
    await view_sql.insert_ddl_history(db, view_id=view_id, target_table=v["target_table"], ddl=ddl)
    return success(data={"ddl": ddl}, message="DDL 草稿已生成并登记审计（TEMP）")


def _to_mysql_type(raw: str | None) -> str:
    """源类型 → MySQL 类型（宽松归一，口径同 tools/mysql-migration/ddl_convert.py）。"""
    s = (raw or "").strip().lower()
    if not s:
        return "TEXT"
    if "date" in s or "timestamp" in s:
        return "DATETIME(3)"
    if re.match(r"^(?:number|numeric|decimal)\s*\(", s) or s in ("number",):
        # MySQL 的 DECIMAL 必须带精度：能取到就用源精度，否则按迁移工具口径 20,6
        mnum = re.match(r"^(?:number|numeric|decimal)\s*\(\s*(\d+)(?:\s*,\s*(\d+))?\s*\)", s)
        return f"DECIMAL({mnum.group(1)},{mnum.group(2) or 0})" if mnum else "DECIMAL(20,6)"
    if re.match(r"^(?:int|bigint|smallint)", s):
        return "BIGINT"
    m = re.match(r"^(?:var|nvar)?char2?\s*\(\s*(\d+)\s*\)?", s)
    if m:
        n = int(m.group(1))
        # utf8mb4 下单列 VARCHAR 上限 16383 字符（65535 字节 / 4），超出落 TEXT
        return "TEXT" if n < 1 or n > 16383 else f"VARCHAR({n})"
    return "TEXT"
