"""视图对接配置 API：主档 CRUD + 元数据发现（TEMP 同名直通）+ 字段映射 + 试跑 + DDL 生成。

TEMP 方案声明（用户 2026-08-18 确认为临时实现，后续必须重构）：
  "同名直通 + 自动生成 DDL" 仅作开荒期降低对接门槛用，安全边界依赖
  列名白名单正则 + information_schema 存在性校验 + $n 占位符绑定三重缓解，
  重构方向见 docs/data-front服务设计方案.md 3.4 节。
"""
from __future__ import annotations

import asyncio
import hashlib
import re

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import NotFoundError, ValidationError, success
from ...database import db
from ...engine import source_adapter as adapter
from ...engine.sync_runner import PG_IDENT_RE, test_view_preview
from ...engine.value_ops import ValueOpError, validate_transform
from ...sql import connections as conn_sql
from ...sql import views as view_sql
from ywjg_common.security import get_aes

router = APIRouter(prefix="/views", tags=["视图对接配置"])

_SYNC_MODES = ("incremental", "full", "group_refresh", "file_import")
# 允许界面设置的状态机流转
_STATUSES = ("draft", "mapping", "tested", "live", "paused", "error")

# DF-001：两套标识符命名空间。source_object / uniq_field / relation_field / watermark_field
# 是**源库**对象与字段名，HIS 数据字典就是大写（种子 23 条全大写），必须走源端白名单；
# target_column / target_table 是本地 ods 表列，建表即小写，走小写白名单。
# 改前一处 `^[a-z_]…` 两用，PUT 回传种子值必 422、generate-ddl 必 422、同步必败。
_SRC_FIELDS = ("source_object", "uniq_field", "relation_field", "watermark_field")
_SRC_IDENT_RE = adapter.IDENT_RE


def _safe_ident(v: str | None, field: str, required: bool = False) -> str | None:
    """目标侧标识符（ods 表名/列名，小写）。"""
    if v is None or v == "":
        if required:
            raise ValidationError(f"{field} 不能为空")
        return None
    if not PG_IDENT_RE.match(v):
        raise ValidationError(f"{field} 非法: {v!r}")
    return v


def _safe_src_ident(v: str | None, field: str, required: bool = False) -> str | None:
    """源侧标识符（源表名/源字段名，大小写均可，仍只允许单段标识符）。"""
    if v is None or v == "":
        if required:
            raise ValidationError(f"{field} 不能为空")
        return None
    if not _SRC_IDENT_RE.match(v):
        raise ValidationError(f"{field} 非法: {v!r}")
    return v


def _src_key_in_maps(value: str | None, mapped: list[str], field: str,
                     target_table: str) -> str | None:
    """源侧键字段必须已在映射里（DF-024：改前可以填一个没映射的列，运行期才炸）。"""
    if not value:
        return None
    low = {m.lower() for m in mapped}
    if value.lower() not in low:
        raise ValidationError(
            f"{field}={value!r} 未出现在字段映射的源字段清单里，"
            f"无法定位 {target_table} 的目标列（请先保存映射或修正 {field}）")
    return value


def _validate_view_state(state: dict, mapped: list[str]) -> None:
    """按同步模式校验配置完整性（DF-024：模式要求的键字段必须存在且已映射）。"""
    mode = state["sync_mode"]
    if mode == "incremental" and not state["watermark_field"]:
        raise ValidationError("增量模式（incremental）必须配置水位字段 watermark_field")
    if mode in ("full", "file_import") and not state["uniq_field"]:
        raise ValidationError(f"{mode} 模式必须配置唯一键字段 uniq_field（撤销/去重判定靠它）")
    if mode == "group_refresh" and not state["relation_field"]:
        raise ValidationError("整组刷新模式（group_refresh）必须配置关系字段 relation_field")
    if not mapped:
        return  # 尚未配置映射（draft 期允许），运行期由引擎按同一口径拒绝
    if mode == "incremental":
        _src_key_in_maps(state["watermark_field"], mapped, "watermark_field", state["target_table"])
        _src_key_in_maps(state["uniq_field"], mapped, "uniq_field", state["target_table"])
    elif mode in ("full", "file_import"):
        _src_key_in_maps(state["uniq_field"], mapped, "uniq_field", state["target_table"])
    elif mode == "group_refresh":
        _src_key_in_maps(state["relation_field"], mapped, "relation_field", state["target_table"])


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
    page: int = Query(1, ge=1),
    page_size: int = Query(200, ge=1, le=500),
    _: CurrentUser = Depends(require_permission("df:monitor:read")),
):
    total = await view_sql.count_views(db, status)
    rows = await view_sql.list_views(db, status, offset=(page - 1) * page_size, limit=page_size)
    return success(data={
        "total": total, "page": page, "page_size": page_size,
        "items": [dict(r) for r in rows],
    })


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
    v = await view_sql.get_view(db, view_id)
    if v is None:
        raise NotFoundError("视图不存在")
    # DF-004：只更新显式提交的字段。改前未传即回落到 `""`/`incremental`/`draft`，
    # 界面上"只改备注"的一次 PUT 会把水位字段和状态机一起抹掉。
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        return success(message="无字段变更")
    if "sync_mode" in changes and changes["sync_mode"] not in _SYNC_MODES:
        raise ValidationError(f"sync_mode 仅支持 {_SYNC_MODES}")
    if "status" in changes and changes["status"] not in _STATUSES:
        raise ValidationError(f"status 仅支持 {_STATUSES}")
    for f in _SRC_FIELDS:
        if f in changes:
            changes[f] = _safe_src_ident(changes[f], f)
    if "source_conn_id" in changes and changes["source_conn_id"] is not None:
        if await conn_sql.get_connection(db, changes["source_conn_id"]) is None:
            raise ValidationError(f"源连接不存在: {changes['source_conn_id']}")
    state = {**dict(v), **{k: val for k, val in changes.items() if k in v}}
    mapped = [m["source_field"] for m in await view_sql.list_field_maps(db, view_id)]
    _validate_view_state(state, mapped)
    await view_sql.update_view(db, view_id=view_id, **changes)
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


async def _load_discover_context(view_id: int) -> tuple[dict, list[dict], list[dict], set[str]]:
    """加载发现所需上下文：视图、源字段、已有映射、目标表真实列。"""
    v = await view_sql.get_view(db, view_id)
    if v is None:
        raise NotFoundError("视图不存在")
    if v["source_conn_id"] is None:
        raise ValidationError("请先为视图指定源连接")
    cfg = await _decrypted_cfg(v["source_conn_id"])
    fields = await asyncio.to_thread(adapter.discover, cfg, v["source_object"])
    existing = [dict(m) for m in await view_sql.list_field_maps(db, view_id)]
    real_cols = {r["column_name"] for r in await view_sql.table_columns(db, v["target_table"])}
    return v, fields, existing, real_cols


def _merge_discovered_fields(
    v: dict, fields: list[dict], existing: list[dict], real_cols: set[str]
) -> tuple[list[FieldMapIn], list[str], list[dict]]:
    """只补尚未映射的源字段；已有映射原样保留，非法/不存在的目标列跳过。"""
    mapped_src = {m["source_field"].lower() for m in existing}
    merged = [
        FieldMapIn(seq=m["seq"], source_field=m["source_field"],
                   source_type_raw=m["source_type_raw"], target_column=m["target_column"],
                   target_type=m["target_type"], transform_type=m["transform_type"],
                   required_yn=m["required_yn"], pk_yn=m["pk_yn"], remark=m["remark"])
        for m in existing
    ]
    added: list[str] = []
    skipped: list[dict[str, str]] = []
    seq = max((m.seq for m in merged), default=0)
    for f in fields:
        if f["name"].lower() in mapped_src:
            continue
        target_col = f["name"].lower()
        if not PG_IDENT_RE.match(target_col):
            skipped.append({"source_field": f["name"], "reason": f"同名目标列 {target_col} 非法，需人工命名"})
            continue
        if real_cols and target_col not in real_cols:
            skipped.append({"source_field": f["name"],
                            "reason": f"目标列 {target_col} 不存在于 {v['target_table']}"})
            continue
        seq += 1
        merged.append(FieldMapIn(seq=seq, source_field=f["name"], source_type_raw=f["type"],
                                 target_column=target_col))
        added.append(f["name"])
    return merged, added, skipped


async def _persist_discovered_maps(v: dict, view_id: int, merged: list[FieldMapIn]) -> int:
    """校验并整份落库；草稿状态顺带推进到 mapping。"""
    await _validate_field_maps(merged, v)
    rows = [
        (m.seq, m.source_field, m.source_type_raw, m.target_column, m.target_type,
         m.transform_type, m.required_yn, m.pk_yn, m.remark)
        for m in merged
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
    return len(rows)


@router.post("/{view_id}/discover")
async def discover_fields(
    view_id: int,
    _: CurrentUser = Depends(require_permission("df:view:write")),
):
    """源库元数据发现 → 增量补齐同名直通映射（TEMP 方案，见文件头声明）。

    DF-014 改前两件事：① 全量 replace_field_maps，人工改过的目标列/transform/pk_yn
    被一键抹掉；② 直通时把源字段名小写当目标列，不校验该列是否真的存在于 ods 表。
    现只补"尚未映射的源字段"，已有映射原样保留，并且整份映射集走与人工保存
    同一套 `_validate_field_maps`（原先人工路径有校验、自动发现没有，同一张表两套口径）。
    """
    v, fields, existing, real_cols = await _load_discover_context(view_id)
    merged, added, skipped = _merge_discovered_fields(v, fields, existing, real_cols)
    mapped = await _persist_discovered_maps(v, view_id, merged)
    return success(
        data={"fields": fields, "mapped": mapped, "added": added, "kept": len(existing),
              "skipped": skipped},
        message=(f"发现 {len(fields)} 列：新增直通 {len(added)} 列、"
                 f"保留人工映射 {len(existing)} 列"
                 + (f"，{len(skipped)} 列需人工处理" if skipped else "")),
    )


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
    await _validate_field_maps(maps, v)
    rows = [
        (m.seq, m.source_field, m.source_type_raw, m.target_column, m.target_type,
         m.transform_type, m.required_yn, m.pk_yn, m.remark)
        for m in maps
    ]
    async with db.transaction() as conn:
        await view_sql.replace_field_maps(conn, view_def_id=view_id, rows=rows)
    return success(message=f"已保存 {len(rows)} 列映射")


async def _validate_field_maps(maps: list[FieldMapIn], v: dict) -> None:
    """映射集合校验（DF-024 + DF-017）。

    改前只逐列跑一次小写正则，于是目标列重复、源字段重复、映射了 ods 表里不存在的列、
    transform 写了引擎不实现的值，全部要到跑批时才炸（或干脆静默按 direct 处理）。
    """
    real_cols = {r["column_name"] for r in await view_sql.table_columns(db, v["target_table"])}
    seen_target: dict[str, str] = {}
    seen_src: dict[str, str] = {}
    for m in maps:
        _safe_src_ident(m.source_field, "source_field", required=True)
        _safe_ident(m.target_column, "target_column", required=True)
        if m.source_field.lower() in seen_src:
            raise ValidationError(
                f"源字段重复映射: {m.source_field}（{seen_src[m.source_field.lower()]} → "
                f"{m.target_column}）——同名源字段映射两次会让引擎无法定位取值")
        seen_src[m.source_field.lower()] = m.target_column
        if m.target_column in seen_target:
            raise ValidationError(
                f"目标列重复: {m.target_column}（源 {seen_target[m.target_column]} 与 {m.source_field}）"
                "——两个源字段写同一列，后写的会覆盖前者")
        seen_target[m.target_column] = m.source_field
        if real_cols and m.target_column not in real_cols:
            raise ValidationError(
                f"目标列 {m.target_column} 不存在于 {v['target_table']}（请先生成/落表，再保存映射）")
        try:
            validate_transform(m.transform_type)
        except ValueOpError as exc:
            raise ValidationError(f"{m.target_column}: {exc}") from exc
        if m.required_yn not in (0, 1) or m.pk_yn not in (0, 1):
            raise ValidationError(f"{m.target_column}: required_yn/pk_yn 仅支持 0/1")
    mapped = [m.source_field for m in maps]
    _validate_view_state({**v, "sync_mode": v["sync_mode"]}, mapped)


@router.post("/{view_id}/preview-run")
async def preview_run(
    view_id: int,
    limit: int = Query(100, ge=1, le=500),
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


def _ddl_header_lines(v: dict) -> list[str]:
    """DDL 头部：固定审计列与 ods 表基线口径。"""
    return [
        f"-- TEMP 自动生成（同名直通）：视图 {v['view_code']} → {v['target_table']}",
        "-- 生成后请落成 V{n+1}__xxx.sql 走 Migration Runner，禁止直接在库上执行",
        f"CREATE TABLE IF NOT EXISTS datafront.{v['target_table']} (",
        "  `_id` BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,",
        "  `org_id` BIGINT NOT NULL DEFAULT 1,",
        "  `source_system` VARCHAR(64) NULL,",
        "  `sync_batch_id` BIGINT NULL,",
        "  `synced_at` DATETIME(3) NULL DEFAULT CURRENT_TIMESTAMP(3),",
        "  `is_revoked` SMALLINT NOT NULL DEFAULT 0,",
    ]


def _ddl_columns(maps: list[dict]) -> list[tuple[str, str]]:
    """映射列 → (目标列, MySQL 类型)；标识符与类型在生成期完成校验。"""
    return [(_safe_ident(m["target_column"], "target_column"),
             _to_mysql_type(m["source_type_raw"])) for m in maps]


def _resolve_unique_key(v: dict, maps: list[dict],
                        real_key: list[str]) -> tuple[list[str], str | None]:
    """唯一键口径：ods 表真实唯一键 > 映射 pk_yn 标记 > uniq_field 直通列（DF-033）。"""
    pk_cols = [m["target_column"] for m in maps if m["pk_yn"]]
    uniq = _safe_src_ident(v["uniq_field"], "uniq_field")
    uniq_col = None
    if uniq:
        by_src = {m["source_field"].lower(): m["target_column"] for m in maps}
        uniq_col = by_src.get(uniq.lower())
    if real_key:
        return real_key, "ods 表现有唯一键"
    if pk_cols:
        return pk_cols, "字段映射中 pk_yn 标记"
    if uniq_col:
        return [uniq_col], "uniq_field 映射出的目标列"
    if uniq:
        raise ValidationError(
            f"uniq_field={uniq!r} 未配置字段映射，无法生成唯一键（请先在映射里登记该源字段）")
    return [], None


def _unique_key_line(key_cols: list[str],
                     cols: list[tuple[str, str]]) -> tuple[list[str], str | None]:
    """渲染 UNIQUE KEY；租户列 org_id 必须打头，TEXT 列按 191 字符前缀入索引。"""
    if not key_cols:
        return key_cols, None
    if "org_id" not in [c.lower() for c in key_cols]:
        key_cols = ["org_id", *key_cols]
    declared = {col for col, _ in cols}
    unknown = [c for c in key_cols if c not in declared and c != "org_id"]
    if unknown:
        raise ValidationError(
            f"唯一键列 {unknown} 不在本次生成的列清单里（映射与建表口径不一致，请核对）")
    type_of = {"org_id": "BIGINT", **dict(cols)}
    exprs = [f"`{c}`(191)" if type_of[c] == "TEXT" else f"`{c}`" for c in key_cols]
    return key_cols, f"  UNIQUE KEY ({', '.join(exprs)})"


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

    lines = _ddl_header_lines(v)
    cols = _ddl_columns(maps)
    lines.extend(f"  `{col}` {mysql_t} NULL," for col, mysql_t in cols)

    real_key = await view_sql.first_unique_key(db, v["target_table"])
    key_cols, key_source = _resolve_unique_key(v, maps, real_key)
    key_cols, unique_line = _unique_key_line(key_cols, cols)
    if unique_line:
        lines.append(unique_line)
    else:
        lines[-1] = lines[-1].rstrip(",")
    lines.append(") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci "
                 "ROW_FORMAT=DYNAMIC;")

    ddl = "\n".join(lines)
    ddl_hash = hashlib.sha256(ddl.encode("utf-8")).hexdigest()
    # DF-033：改前每次点击都 INSERT 一行，同一份 DDL 点五次留五条"审计"，
    # 既看不出哪条是最新，也让 df_ddl_history 只剩下噪价值
    inserted = await view_sql.add_ddl_history(
        db, view_def_id=view_id, target_table=v["target_table"],
        ddl_content=ddl, ddl_hash=ddl_hash,
    )
    return success(
        data={
            "ddl": ddl, "ddl_hash": ddl_hash, "deduped": not inserted,
            "unique_key": key_cols, "unique_key_source": key_source,
            "existing_unique_key": real_key,
            "matches_existing": (not real_key) or (real_key == key_cols),
        },
        message=("DDL 草稿已生成并登记审计（TEMP）" if inserted
                 else "DDL 与已登记记录完全一致，未重复登记（TEMP）"),
    )


@router.get("/{view_id}/ddl-history")
async def list_ddl_history(
    view_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _: CurrentUser = Depends(require_permission("df:monitor:read")),
):
    """DDL 生成历史（DF-033：改前只写不读，登记了等于丢进黑洞）。"""
    if await view_sql.get_view(db, view_id) is None:
        raise NotFoundError("视图不存在")
    total = await view_sql.count_ddl_history(db, view_id)
    rows = await view_sql.list_ddl_history(
        db, view_id, offset=(page - 1) * page_size, limit=page_size)
    return success(data={
        "total": total, "page": page, "page_size": page_size,
        "items": [dict(r) for r in rows],
    })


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
