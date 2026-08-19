"""视图对接配置 API：主档 CRUD + 元数据发现（TEMP 同名直通）+ 字段映射 + 试跑 + DDL 生成。

TEMP 方案声明（用户 2026-08-18 确认为临时实现，后续必须重构）：
  "同名直通 + 自动生成 DDL" 仅作开荒期降低对接门槛用，安全边界依赖
  列名白名单正则 + pg_catalog 存在性校验 + 参数绑定三重缓解，
  重构方向见 docs/data-front服务设计方案.md 3.4 节。
"""
from __future__ import annotations

import asyncio
import re

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import NotFoundError, ValidationError, success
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
    if body.sync_mode and body.sync_mode not in _SYNC_MODES:
        raise ValidationError(f"sync_mode 仅支持 {_SYNC_MODES}")
    if body.status and body.status not in _STATUSES:
        raise ValidationError(f"status 仅支持 {_STATUSES}")
    await view_sql.update_view(
        db, view_id=view_id,
        source_conn_id=body.source_conn_id,
        source_object=_safe_ident(body.source_object, "source_object") or "",
        sync_mode=body.sync_mode or "incremental",
        uniq_field=_safe_ident(body.uniq_field, "uniq_field"),
        relation_field=_safe_ident(body.relation_field, "relation_field"),
        watermark_field=_safe_ident(body.watermark_field, "watermark_field"),
        status=body.status or "draft",
        remark=body.remark,
    )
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
    cfg = await _decrypted_cfg(v["source_conn_id"])
    fields = await asyncio.to_thread(adapter.discover, cfg, v["source_object"])
    # 同名直通：源字段名 → 同名小写目标列；源类型原样登记
    rows = [
        (i + 1, f["name"], f["type"], f["name"], None, "direct", 0, 0, None)
        for i, f in enumerate(fields)
    ]
    async with db.transaction():
        await view_sql.replace_field_maps(db, view_def_id=view_id, rows=rows)
        if v["status"] == "draft":
            await view_sql.update_view(
                db, view_id=view_id, source_conn_id=v["source_conn_id"],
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
    if await view_sql.get_view(db, view_id) is None:
        raise NotFoundError("视图不存在")
    for m in maps:
        _safe_ident(m.target_column, "target_column", required=True)
    rows = [
        (m.seq, m.source_field, m.source_type_raw, m.target_column, m.target_type,
         m.transform_type, m.required_yn, m.pk_yn, m.remark)
        for m in maps
    ]
    async with db.transaction():
        await view_sql.replace_field_maps(db, view_def_id=view_id, rows=rows)
    return success(message=f"已保存 {len(rows)} 列映射")


@router.post("/{view_id}/preview-run")
async def preview_run(
    view_id: int,
    limit: int = 100,
    _: CurrentUser = Depends(require_permission("df:view:write")),
):
    """试跑：拉取源前 N 行 + 空值率（只读不写）。"""
    v = await view_sql.get_view(db, view_id)
    if v is None:
        raise NotFoundError("视图不存在")
    if v["source_conn_id"] is None:
        raise ValidationError("请先为视图指定源连接")
    cfg = await _decrypted_cfg(v["source_conn_id"])
    data = await test_view_preview(cfg, v["source_object"], limit=min(limit, 500))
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
        "  _id BIGSERIAL PRIMARY KEY,",
        "  org_id BIGINT NOT NULL DEFAULT 1,",
        "  source_system VARCHAR(64),",
        "  sync_batch_id BIGINT,",
        "  synced_at TIMESTAMPTZ DEFAULT now(),",
        "  is_revoked SMALLINT NOT NULL DEFAULT 0,",
    ]
    for m in maps:
        col = _safe_ident(m["target_column"], "target_column")
        pg_t = _to_pg_type(m["source_type_raw"])
        lines.append(f"  {col} {pg_t},")
    uniq = _safe_ident(v["uniq_field"], "uniq_field")
    if uniq:
        lines.append(f"  UNIQUE (org_id, {uniq})")
    else:
        lines[-1] = lines[-1].rstrip(",")
    lines.append(");")

    ddl = "\n".join(lines)
    await db.execute(
        """
        INSERT INTO datafront.df_ddl_history (view_def_id, target_table, ddl_content, status)
        VALUES ($1, $2, $3, 'generated')
        """,
        view_id, v["target_table"], ddl,
    )
    return success(data={"ddl": ddl}, message="DDL 草稿已生成并登记审计（TEMP）")


def _to_pg_type(raw: str | None) -> str:
    """源类型 → PG 类型（宽松归一，与 docs/生成ods库表migration.py 同规则简化版）。"""
    s = (raw or "").strip().lower()
    if not s:
        return "text"
    if "date" in s or "timestamp" in s:
        return "timestamptz"
    if re.match(r"^(?:number|numeric|decimal)\s*\(", s) or s in ("number",):
        return "numeric"
    if re.match(r"^(?:int|bigint|smallint)", s):
        return "bigint"
    m = re.match(r"^(?:var|nvar)?char2?\s*\(\s*(\d+)\s*\)?", s)
    if m:
        n = int(m.group(1))
        return "text" if n < 1 or n > 60000 else f"varchar({min(n, 60000)})"
    return "text"
