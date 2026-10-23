"""同步执行器：incremental / full / group_refresh 三模式（TEMP 直通映射，重构方向见设计方案 3.4）。

安全缓解（TEMP 期）：
- **双白名单**（DF-001）：源端对象名/字段名走 `source_adapter.IDENT_RE`（大小写均可，
  HIS 数据字典就是大写），目标表/列名走 `PG_IDENT_RE`（ods 表建表就是小写）
- 标识符过白名单后用反引号拼接；值全部走 $n 占位符，由 ywjg_common.sqlbind 渲染成字面量后发送
- 水位只在批次成功后推进；推进的是 (水位, 唯一键) 复合游标（DF-002）
"""
from __future__ import annotations

import asyncio
import logging
import re
import time

from ..database import db
from ..sql import batches as batch_sql
from ..sql import connections as conn_sql
from ..sql import tasks as task_sql
from ..sql import views as view_sql
from . import source_adapter as adapter
from .value_ops import (apply_transform, cast_value, coerce_to_column, dump_value,
                        validate_transform, ValueOpError)

logger = logging.getLogger(__name__)

PG_IDENT_RE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
SRC_IDENT_RE = adapter.IDENT_RE

# 敏感字段加密列（transform_type=encrypt 时由引擎加密写入）
from ywjg_common.security import get_aes

# 多值 INSERT 的参数上限：单条语句占位符个数（ods_ba 有 211 列），
# 按 4000 个参数切块 ≈ 每批十几行，既不逐条往返也不会把 SQL 文本顶到 max_allowed_packet
_PARAM_CAP = 4000


class SyncError(Exception):
    pass


def _pg_safe(col: str) -> str:
    if not PG_IDENT_RE.match(col):
        raise SyncError(f"非法目标列名: {col!r}")
    return col


def _src_safe(col: str, field: str = "源字段") -> str:
    """源端标识符（对象名/水位列/唯一键列/关系列）——允许大写（DF-001）。"""
    if not col or not SRC_IDENT_RE.match(col):
        raise SyncError(f"非法{field}名: {col!r}")
    return col


def _bt(col: str) -> str:
    return f"`{col}`"


def _rowcount(status: str) -> int:
    """解析 Session.execute 的 asyncpg 风格状态串（'UPDATE 3' / 'DELETE 0'）。"""
    parts = str(status or "").rsplit(" ", 1)
    return int(parts[1]) if len(parts) == 2 and parts[1].isdigit() else 0


# ---------------- 写入计划（纯函数，可单测） ----------------

# ODS 的关系列在所有明细表与主表 ods_ba 上同名（relation_field），是结构约定而非映射结果
MAIN_REL_COL = "relation_field"

# 固定列：org_id 恒 1（多机构口径见 DF-021，延后-产品）、is_revoked 由全量模式翻牌
_CONST_COL = {"org_id": 1, "is_revoked": 0}


def const_value(col: str, batch_id: int, source_system: str):
    if col == "source_system":
        return source_system
    if col == "sync_batch_id":
        return batch_id
    if col in _CONST_COL:
        return _CONST_COL[col]
    raise SyncError(f"未知的固定列: {col!r}")


def _plan(table: str, maps: list[dict], *, with_revoked: bool,
          type_by_col: dict[str, str] | None = None) -> dict:
    """把字段映射折成一份写入计划：目标列 + 每列取值口径（None=固定列）。

    `is_revoked` 固定写 0：全量模式会把本轮没出现的行标成已撤销（DF-006），
    重新出现的行必须在同一条 upsert 里翻回未撤销，否则"源库又有了"的行永久不可见。

    目标列类型一律以 **ods 表的真实列类型**（information_schema）为准（DF-017）：
    `df_field_map.target_type` 只是配置的副产品——同名直通时它由源类型推导，源列改成
    VARCHAR2(50) 而 ods 仍是 NUMBER 时，跟着配置走就是把脏值交给 MySQL 静默截断。
    """
    cols = ["org_id", "source_system", "sync_batch_id"] + (["is_revoked"] if with_revoked else [])
    src: list = [None] * len(cols)
    kind: list = [None] * len(cols)
    types_by_src: dict[str, str] = {}
    for m in maps:
        col = _pg_safe(m["target_column"])
        src_key = m["source_field"].lower()
        cols.append(_pg_safe(col))
        src.append(src_key)
        try:
            kind.append(validate_transform(m.get("transform_type")))
        except ValueOpError as exc:  # 运行期统一成 SyncError，批次失败原因如实进 error_summary
            raise SyncError(f"{m['target_column']}: {exc}") from exc
        types_by_src[src_key] = ((type_by_col or {}).get(col)
                                 or m.get("target_type") or "")
    return {"table": _pg_safe(table), "cols": cols, "src": src, "kind": kind,
            "types_by_src": types_by_src}


def _upsert_plan(table: str, maps: list[dict], type_by_col: dict[str, str]) -> dict:
    return _plan(table, maps, with_revoked=True, type_by_col=type_by_col)


def value_plan(table: str, columns: list[str], type_by_col: dict[str, str]) -> dict:
    """已折算好值的写值计划（导入路径用）。

    导入先把文件里的文本按目标列类型校验并折算，再交给写入器：计划里的"源字段"
    就是目标列本身，转换全为 direct。这样同步与导入共用同一套列白名单校验、
    参数切块与多值 upsert（DF-032），不再各写一份 INSERT。
    """
    maps = [{"target_column": c, "source_field": c, "transform_type": "direct"}
            for c in columns]
    return _plan(table, maps, with_revoked=False, type_by_col=type_by_col)


def row_values(plan: dict, row: dict, batch_id: int, source_system: str,
               aes=None) -> tuple[list, object]:
    """按计划取一行值（含 transform）；encrypt 需要加密器，返回它以便跨行复用。"""
    vals: list = []
    for col, src_field, transform in zip(plan["cols"], plan["src"], plan["kind"]):
        if src_field is None:
            vals.append(const_value(col, batch_id, source_system))
            continue
        v = row.get(src_field)
        if transform == "encrypt":
            # 空值不加密：密文非空意味着"这条有敏感值"，'' 的密文会骗过下游
            vals.append(v if v is None or v == ""
                        else apply_transform(v, transform, encryptor=(aes or get_aes()).encrypt))
            continue
        vals.append(coerce_to_column(apply_transform(v, transform),
                                     plan["types_by_src"].get(src_field, ""), col))
    return vals, aes


def multi_upsert_sql(table: str, cols: list[str], n_rows: int) -> str:
    """多值 INSERT ... ON DUPLICATE KEY UPDATE（DF-032：逐条往返 → 一条语句写一批）。

    冲突更新列不排除唯一键成员：命中 ON DUPLICATE 的行，其键列取值与既有行必然相等，
    `键=键` 是空操作；把"哪个列是键"从写入路径里彻底拿掉，就不再需要
    把配置里的**源端** uniq_field 当目标列用（DF-001 的大小写错配根因）。

    行值引用用 MySQL 8.0.19+ 的 `AS ywjg_new` 别名形态，不用已废弃的 `VALUES(col)`
    （后者每次跑批都刷一条 deprecation warning，且官方声明后续版本会移除）。

    表名与列名在这里再过一次白名单：调用方拿到的计划本身是安全的，但 SQL 拼接函数
    是标识符进 SQL 的最后一道门，不该依赖上游一定校验过。
    """
    if n_rows < 1:
        raise SyncError("多值 INSERT 至少一行")
    cols = [_pg_safe(c) for c in cols]
    width = len(cols)
    groups = []
    for k in range(n_rows):
        groups.append("(" + ", ".join(f"${i}" for i in range(k * width + 1, (k + 1) * width + 1)) + ")")
    update_cols = [c for c in cols if c != "org_id"]
    return (
        f"INSERT INTO datafront.{_pg_safe(table)} ({', '.join(_bt(c) for c in cols)}) "
        f"VALUES {', '.join(groups)} AS ywjg_new "
        "ON DUPLICATE KEY UPDATE "
        + ", ".join(f"{_bt(c)}=ywjg_new.{_bt(c)}" for c in update_cols)
    )


async def write_chunked(conn, plan: dict, rows: list[dict], batch_id: int,
                         source_system: str, *, upsert: bool = True) -> int:
    """在给定事务连接上按参数上限切块写入。

    返回的是**写入行数**（源侧行数控），不是 MySQL 的 affected 口径：多值 upsert 命中
    已存在行时 affected 记 2，拿它当"写入多少行"会让批次统计与批次列表页对不上。
    """
    if not rows:
        return 0
    cols = plan["cols"]
    width = len(cols)
    chunk = max(1, _PARAM_CAP // width)
    aes = None
    written = 0
    for start in range(0, len(rows), chunk):
        piece = rows[start:start + chunk]
        flat: list = []
        for r in piece:
            vals, aes = row_values(plan, r, batch_id, source_system, aes)
            flat.extend(vals)
        sql = (multi_upsert_sql(plan["table"], cols, len(piece)) if upsert
               else insert_sql(plan["table"], cols, len(piece)))
        await conn.execute(sql, *flat)
        written += len(piece)
    return written


async def _write_rows(plan: dict, rows: list[dict], batch_id: int, source_system: str,
                      *, upsert: bool = True) -> int:
    """一页数据一个事务（DF-003/DF-032：一页要么整体落库，要么整体回滚）。"""
    async with db.transaction() as conn:
        return await write_chunked(conn, plan, rows, batch_id, source_system, upsert=upsert)


# ---------------- 任务上下文 ----------------

async def _load_task_context(task: dict) -> dict:
    """组装任务上下文：连接配置（解密）+ 映射列 + 目标表列校验。"""
    conn = await conn_sql.get_connection(db, task["source_conn_id"])
    if conn is None:
        raise SyncError(f"源连接不存在: {task['source_conn_id']}")
    if not conn["status"]:
        raise SyncError(f"源连接已停用: {conn['conn_name']}")
    cfg = {
        "db_type": conn["db_type"], "host": conn["host"], "port": conn["port"],
        "service_name": conn["service_name"], "username": conn["username"],
        "password": get_aes().decrypt(conn["password_enc"]),
    }
    maps = await view_sql.list_field_maps(db, task["view_def_id"])
    if not maps:
        raise SyncError(f"视图 {task['view_code']} 未配置字段映射")
    # 目标列必须已存在于 ods 表（information_schema 校验，防任意列注入），
    # 真实列类型同时作为写值口径（DF-017）
    type_by_col = {r["column_name"]: r["data_type"]
                   for r in await view_sql.table_columns(db, task["target_table"])}
    bad = [m["target_column"] for m in maps if m["target_column"] not in type_by_col]
    if bad:
        raise SyncError(f"目标列不存在于 {task['target_table']}: {bad[:5]}")
    src_types = {m["source_field"].lower(): (m.get("source_type_raw") or "") for m in maps}
    return {"cfg": cfg, "maps": maps, "src_types": src_types, "type_by_col": type_by_col,
            "src_fields": [m["source_field"] for m in maps]}


def _field_type(ctx: dict, name: str | None) -> str:
    return ctx["src_types"].get((name or "").lower(), "")


def _target_col(ctx: dict, source_field: str, field_label: str) -> str:
    """配置里存的是**源端**字段名，落到 ods 侧要靠映射解析出目标列（DF-001/DF-024）。"""
    for m in ctx["maps"]:
        if m["source_field"].lower() == (source_field or "").lower():
            return _pg_safe(m["target_column"])
    raise SyncError(f"{field_label} {source_field!r} 未配置字段映射，无法定位目标列")


def _cursor_of(row: dict, wm_field: str | None, key_field: str | None) -> tuple:
    return (row.get(wm_field.lower()) if wm_field else None,
            row.get(key_field.lower()) if key_field else None)


# ---------------- 三模式 ----------------

async def _run_incremental(task: dict, ctx: dict, batch_id: int) -> tuple[int, int, int]:
    """水位增量：keyset 分页拉取 → 批量 upsert → 成功后推进复合游标。"""
    wm_src = _src_safe(task["watermark_field"], "水位字段") if task["watermark_field"] else None
    if not wm_src:
        raise SyncError(f"视图 {task['view_code']} 为增量模式但未配置水位字段")
    key_src = _src_safe(task["uniq_field"], "唯一键字段") if task["uniq_field"] else None
    if not key_src:
        raise SyncError(f"视图 {task['view_code']} 未配置 uniq_field：等值水位跨页时无处断游标")

    stored = await view_sql.get_watermark(db, task["view_def_id"])
    try:
        cur_wm = cast_value(stored["watermark_value"] if stored else None, _field_type(ctx, wm_src))
        cur_key = cast_value(stored["watermark_pk"] if stored else None, _field_type(ctx, key_src))
    except ValueError as exc:
        raise SyncError(f"水位无法还原: {exc}") from exc

    plan = _upsert_plan(task["target_table"], ctx["maps"], ctx["type_by_col"])
    total = 0
    async with adapter.open_session(ctx["cfg"]) as src:
        while True:
            rows = await asyncio.to_thread(
                src.fetch_page, task["source_object"], ctx["src_fields"],
                wm_field=wm_src, wm_value=cur_wm,
                key_field=key_src, key_value=cur_key, take=task["batch_size"],
            )
            if not rows:
                break
            missing = [r for r in rows if r.get(wm_src.lower()) is None]
            if missing:
                raise SyncError(
                    f"水位字段 {wm_src} 存在 NULL（本页 {len(missing)}/{len(rows)} 行）："
                    "增量模式无法拉取无水位行，请改用 full 模式或修正源数据")
            await _write_rows(plan, rows, batch_id, task["view_code"])
            total += len(rows)
            prev = (dump_value(cur_wm), dump_value(cur_key))
            cur_wm, cur_key = _cursor_of(rows[-1], wm_src, key_src)
            if (dump_value(cur_wm), dump_value(cur_key)) == prev:
                raise SyncError(
                    f"游标未推进（源端 {wm_src}/{key_src} 组合有重复），停止以免死循环")
            if task["max_rows_per_run"] and total >= task["max_rows_per_run"]:
                break

    if total:
        await view_sql.set_watermark(db, view_def_id=task["view_def_id"],
                                     value=dump_value(cur_wm), pk=dump_value(cur_key),
                                     batch_id=batch_id)
    return total, total, 0


async def _run_full(task: dict, ctx: dict, batch_id: int) -> tuple[int, int, int]:
    """全量（字典小表）：keyset 拉全表 upsert，再把本轮没出现的行标为已撤销。"""
    key_src = _src_safe(task["uniq_field"], "唯一键字段") if task["uniq_field"] else None
    if not key_src:
        raise SyncError(f"视图 {task['view_code']} 为全量模式但未配置 uniq_field（撤销判定与游标都靠它）")
    plan = _upsert_plan(task["target_table"], ctx["maps"], ctx["type_by_col"])
    cur_key = None
    total = 0
    truncated = False
    async with adapter.open_session(ctx["cfg"]) as src:
        while True:
            rows = await asyncio.to_thread(
                src.fetch_page, task["source_object"], ctx["src_fields"],
                key_field=key_src, key_value=cur_key, take=task["batch_size"],
            )
            if not rows:
                break
            await _write_rows(plan, rows, batch_id, task["view_code"])
            total += len(rows)
            cur_key = rows[-1].get(key_src.lower())
            if task["max_rows_per_run"] and total >= task["max_rows_per_run"]:
                truncated = True
                break

    revoked = 0
    if total and not truncated:
        revoked = await _revoke_absent(task, batch_id)
    elif total and truncated:
        logger.warning("全量任务 %s 被 max_rows_per_run 截断，本轮跳过撤销判定", task["view_code"])
    return total, total, revoked


async def _revoke_absent(task: dict, batch_id: int) -> int:
    """DF-006：full 模式本轮未出现的行标记 is_revoked=1（源库已删的字典码不再留在 ODS）。

    只圈定同一 source_system（=view_code）写入的行，别的视图写同一张表不受牵连；
    用影子标记而不是 DELETE，历史批次仍可追溯，下游按 is_revoked=0 过滤。
    """
    table = _pg_safe(task["target_table"])
    status = await db.execute(
        f"UPDATE datafront.{_bt(table)} SET is_revoked=1 "
        "WHERE org_id=1 AND source_system=$1 AND sync_batch_id<>$2 AND is_revoked=0",
        task["view_code"], batch_id,
    )
    return _rowcount(status)


async def _run_group_refresh(task: dict, ctx: dict, batch_id: int) -> tuple[int, int, int]:
    """整组刷新：以主表（ods_ba 当日已同步病案）圈 relation 清单 → 按清单重拉整组替换。

    DF-026：改前 `SELECT DISTINCT … LIMIT 5000` 无排序，当日超过 5000 个就诊号时后面的
    组永久拉不到；改成按关系键 keyset 流式圈选，每组一次"删旧明细 + 多值插入"。
    """
    if not task["relation_field"]:
        raise SyncError(f"视图 {task['view_code']} 为整组刷新模式但未配置 relation_field")
    rel_src = _src_safe(task["relation_field"], "关系字段")
    # 主表的关系列是 ODS 结构约定（所有 ods_* 同名 relation_field）；明细表的关系列按映射解析
    detail_rel = _target_col(ctx, task["relation_field"], "关系字段")
    table = _pg_safe(task["target_table"])
    chunk = 1000
    scanned = inserted = revoked = 0
    last_rel = None
    grp_plan = _plan(table, ctx["maps"], with_revoked=False,
                     type_by_col=ctx["type_by_col"])
    rel_col = _bt(MAIN_REL_COL)

    async with adapter.open_session(ctx["cfg"]) as src:
        while True:
            rel_rows = await db.fetch(
                f"SELECT DISTINCT {rel_col} AS rel FROM datafront.ods_ba "
                "WHERE DATE(synced_at) = CURDATE() "
                f"AND {rel_col} IS NOT NULL "
                f"AND ({rel_col} > $1 OR $1 IS NULL) "
                "ORDER BY rel LIMIT " + str(chunk),
                last_rel,
            )
            if not rel_rows:
                break
            rel_list = [r["rel"] for r in rel_rows]
            last_rel = rel_list[-1]
            rows = await asyncio.to_thread(
                src.fetch_relations, task["source_object"], rel_src, rel_list, chunk)
            scanned += len(rows)
            async with db.transaction() as conn:
                # 整组替换：删清单内旧明细再插入
                ph = ", ".join(f"${i}" for i in range(1, len(rel_list) + 1))
                status = await conn.execute(
                    f"DELETE FROM datafront.{_bt(table)} "
                    f"WHERE org_id=1 AND {_bt(detail_rel)} IN ({ph})", *rel_list)
                revoked += _rowcount(status)
                inserted += await write_chunked(conn, grp_plan, rows, batch_id,
                                                 task["view_code"], upsert=False)

    return scanned, inserted, revoked


def insert_sql(table: str, cols: list[str], n_rows: int) -> str:
    cols = [_pg_safe(c) for c in cols]
    groups = []
    width = len(cols)
    for k in range(n_rows):
        groups.append("(" + ", ".join(f"${i}" for i in range(k * width + 1, (k + 1) * width + 1)) + ")")
    return (f"INSERT INTO datafront.{_pg_safe(table)} ({', '.join(_bt(c) for c in cols)}) "
            f"VALUES {', '.join(groups)}")


async def run_sync_task(task: dict, trigger_type: str = "cron",
                        batch_id: "int | None" = None) -> dict:
    """执行一个同步任务（入口：调度器 / 手动触发 / 回补）。

    batch_id 可由调用方预先建好（手动触发的 queued 批次，DF-023）；
    不传则在此建批，行为与改前一致。
    """
    started = time.monotonic()
    if batch_id is None:
        batch = await batch_sql.create_batch(
            db, task_type="sync", task_id=task["id"],
            view_def_id=task["view_def_id"], trigger_type=trigger_type,
        )
        batch_id = batch["id"]
    else:
        await batch_sql.mark_batch_running(db, batch_id=batch_id)
    try:
        ctx = await _load_task_context(task)
        if task["sync_mode"] == "incremental":
            scanned, upserted, revoked = await _run_incremental(task, ctx, batch_id)
        elif task["sync_mode"] == "full":
            scanned, upserted, revoked = await _run_full(task, ctx, batch_id)
        elif task["sync_mode"] == "group_refresh":
            scanned, upserted, revoked = await _run_group_refresh(task, ctx, batch_id)
        else:
            raise SyncError(f"视图同步模式不支持执行: {task['sync_mode']}")
        # DF-026：整组刷新圈不到 relation（当日主表无数据）时，本轮什么都没做，
        # 记 success 会让监控页以为链路正常；如实标 skipped 交给运维。
        status = "skipped" if (scanned == 0 and task["sync_mode"] == "group_refresh") else "success"
        duration = int((time.monotonic() - started) * 1000)
        await batch_sql.finish_batch(
            db, batch_id=batch_id, status=status, rows_scanned=scanned,
            rows_upserted=upserted, rows_revoked=revoked, duration_ms=duration,
            error_summary="当日主表无待刷新明细" if status == "skipped" else None,
        )
        await task_sql.touch_sync_task_status(
            db, task_id=task["id"], status=status,
            message=f"扫描 {scanned} / 写入 {upserted} / 撤销 {revoked}")
        return {"batch_id": batch_id, "status": status, "rows": upserted,
                "revoked": revoked}
    except Exception as e:  # noqa: BLE001
        duration = int((time.monotonic() - started) * 1000)
        msg = f"{type(e).__name__}: {e}"
        logger.exception("同步任务失败 %s", task.get("task_code"))
        await batch_sql.finish_batch(
            db, batch_id=batch_id, status="failed", rows_scanned=0, rows_upserted=0,
            rows_revoked=0, duration_ms=duration, error_summary=msg,
        )
        await task_sql.touch_sync_task_status(db, task_id=task["id"], status="failed", message=msg)
        return {"batch_id": batch_id, "status": "failed", "error": msg[:500]}


async def test_view_preview(conn_cfg_decrypted: dict, source_object: str, limit: int = 100):
    """试跑预览：拉取前 N 行 + 每列空值率（不写任何表）。

    DF-005：改前传 columns=["*"] 给逐列标识符校验，`*` 必不过 → 点一次试跑 500 一次。
    取样走 `sample_sql` 的方言 LIMIT 形态，只校验对象名。
    """
    started = time.monotonic()
    rows = await asyncio.to_thread(adapter.sample, conn_cfg_decrypted, source_object, limit)
    elapsed_ms = int((time.monotonic() - started) * 1000)
    if rows:
        cols = list(rows[0].keys())
        null_rate = {c: round(sum(1 for r in rows if r.get(c) is None) / len(rows), 4) for c in cols}
        return {"rows": rows[:20], "total": len(rows), "columns": cols,
                "null_rate": null_rate, "elapsed_ms": elapsed_ms}
    return {"rows": [], "total": 0, "columns": [], "null_rate": {}, "elapsed_ms": elapsed_ms}
