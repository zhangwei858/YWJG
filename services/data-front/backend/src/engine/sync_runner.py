"""同步执行器：incremental / full / group_refresh 三模式（TEMP 直通映射，重构方向见设计方案 3.4）。

安全缓解（TEMP 期）：
- 目标列名/表名白名单正则 ^[a-z_][a-z0-9_]{0,62}$ 且必须已存在于 ods 表（information_schema 校验）
- 标识符过白名单后用反引号拼接；值全部走 $n 占位符，由 ywjg_common.sqlbind 渲染成字面量后发送
- 水位只在批次成功后推进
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

logger = logging.getLogger(__name__)

PG_IDENT_RE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")

# 敏感字段加密列（transform_type=encrypt 时由引擎加密写入）
from ywjg_common.security import get_aes


class SyncError(Exception):
    pass


def _pg_safe(col: str) -> str:
    if not PG_IDENT_RE.match(col):
        raise SyncError(f"非法目标列名: {col!r}")
    return col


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
    # 目标列必须已存在于 ods 表（information_schema 校验，防任意列注入）
    table_cols = {r["column_name"] for r in await view_sql.table_columns(db, task["target_table"])}
    bad = [m["target_column"] for m in maps if m["target_column"] not in table_cols]
    if bad:
        raise SyncError(f"目标列不存在于 {task['target_table']}: {bad[:5]}")
    return {"cfg": cfg, "maps": maps}


def _bt(col: str) -> str:
    return f"`{_pg_safe(col)}`"


def _build_upsert_sql(table: str, maps, uniq_field: str) -> tuple[str, list[str], list]:
    """构造 upsert（ON DUPLICATE KEY 幂等）。返回 (sql, 目标列, transform 元数据)。"""
    cols = ["org_id", "source_system", "sync_batch_id"] + [_pg_safe(m["target_column"]) for m in maps]
    enc_flags = [m["transform_type"] == "encrypt" for m in maps]
    val_idx = [f"${i}" for i in range(1, len(cols) + 1)]
    uniq = _pg_safe(uniq_field)
    # ods 表只有 (org_id, uniq_field) 一个唯一键，故不指定冲突目标列的 ON DUPLICATE KEY 与原 PG 语义等价
    sql = (
        f"INSERT INTO datafront.{_pg_safe(table)} ({', '.join(_bt(c) for c in cols)}) "
        f"VALUES ({', '.join(val_idx)}) "
        f"ON DUPLICATE KEY UPDATE "
        + ", ".join(f"{_bt(c)}=VALUES({_bt(c)})" for c in cols if c not in ("org_id", uniq))
    )
    return sql, cols, enc_flags


def _row_values(row: dict, maps, cols: list[str], enc_flags, batch_id: int,
                source_system: str) -> list:
    vals: list = []
    aes = get_aes()
    for i, c in enumerate(cols):
        if c == "org_id":
            vals.append(1)
        elif c == "source_system":
            vals.append(source_system)
        elif c == "sync_batch_id":
            vals.append(batch_id)
        else:
            m = maps[i - 3]
            v = row.get(m["source_field"].lower())
            if enc_flags[i - 3] and v:
                v = aes.encrypt(str(v))
            vals.append(v)
    return vals


async def _run_incremental(task: dict, ctx: dict, batch_id: int) -> tuple[int, int]:
    """水位增量：分页拉取 → upsert → 成功后推进水位。"""
    wm_row = await view_sql.get_watermark(db, task["view_def_id"])
    wm_value = wm_row["watermark_value"] if wm_row else None
    sql, cols, enc_flags = _build_upsert_sql(task["target_table"], ctx["maps"], task["uniq_field"])
    total, skip = 0, 0
    max_wm = wm_value
    while True:
        rows = await asyncio.to_thread(
            adapter.fetch_page, ctx["cfg"], task["source_object"],
            [m["source_field"] for m in ctx["maps"]],
            task["watermark_field"], wm_value, skip, task["batch_size"],
        )
        if not rows:
            break
        async with db.transaction() as conn:
            for r in rows:
                await conn.execute(sql, *_row_values(r, ctx["maps"], cols, enc_flags, batch_id, task["view_code"]))
        total += len(rows)
        # 推进最大水位（假定 watermark_field 可比较字符串）
        if task["watermark_field"]:
            wf = task["watermark_field"].lower()
            for r in rows:
                v = r.get(wf)
                if v is not None and (max_wm is None or str(v) > str(max_wm)):
                    max_wm = str(v)
        skip += len(rows)
        if task["max_rows_per_run"] and total >= task["max_rows_per_run"]:
            break
    if task["watermark_field"] and max_wm != wm_value:
        await view_sql.set_watermark(db, view_def_id=task["view_def_id"], value=max_wm, batch_id=batch_id)
    return total, total


async def _run_full(task: dict, ctx: dict, batch_id: int) -> tuple[int, int]:
    """全量（字典小表）：行为等同增量但无水位。"""
    sql, cols, enc_flags = _build_upsert_sql(task["target_table"], ctx["maps"], task["uniq_field"])
    total, skip = 0, 0
    while True:
        rows = await asyncio.to_thread(
            adapter.fetch_page, ctx["cfg"], task["source_object"],
            [m["source_field"] for m in ctx["maps"]],
            None, None, skip, task["batch_size"],
        )
        if not rows:
            break
        async with db.transaction() as conn:
            for r in rows:
                await conn.execute(sql, *_row_values(r, ctx["maps"], cols, enc_flags, batch_id, task["view_code"]))
        total += len(rows)
        skip += len(rows)
        if task["max_rows_per_run"] and total >= task["max_rows_per_run"]:
            break
    return total, total


async def _run_group_refresh(task: dict, ctx: dict, batch_id: int) -> tuple[int, int]:
    """整组刷新：以主表（ods_ba 当日已同步病案）圈 relation 清单 → 按清单重拉整组替换。"""
    rel = _pg_safe(task["relation_field"])
    relations = await db.fetch(
        f"""
        SELECT DISTINCT `{rel}` FROM datafront.ods_ba
        WHERE DATE(synced_at) = CURDATE() AND `{rel}` IS NOT NULL
        LIMIT 5000
        """
    )
    rel_list = [r[rel] for r in relations]
    if not rel_list:
        return 0, 0
    rows = await asyncio.to_thread(
        adapter.fetch_relations, ctx["cfg"], task["source_object"],
        task["relation_field"], rel_list,
    )
    table = _pg_safe(task["target_table"])
    src_fields = [m["source_field"] for m in ctx["maps"]]
    cols = [_pg_safe(m["target_column"]) for m in ctx["maps"]]
    enc_flags = [m["transform_type"] == "encrypt" for m in ctx["maps"]]
    aes = get_aes()
    async with db.transaction() as conn:
        # 整组替换：删清单内旧明细再插入
        for i in range(0, len(rel_list), 1000):
            chunk = rel_list[i:i + 1000]
            ph = ", ".join(f"${j}" for j in range(1, len(chunk) + 1))
            await conn.execute(f"DELETE FROM datafront.{table} WHERE org_id=1 AND `{rel}` IN ({ph})", *chunk)
        for r in rows:
            vals = []
            for m, c, enc in zip(ctx["maps"], cols, enc_flags):
                v = r.get(m["source_field"].lower())
                if enc and v:
                    v = aes.encrypt(str(v))
                vals.append(v)
            all_cols = ["org_id", "source_system", "sync_batch_id"] + cols
            all_vals = [1, task["view_code"], batch_id] + vals
            ph = ", ".join(f"${j}" for j in range(1, len(all_cols) + 1))
            await conn.execute(
                f"INSERT INTO datafront.{table} "
                f"({', '.join(_bt(c) for c in all_cols)}) VALUES ({ph})", *all_vals
            )
    return len(rows), len(rel_list)


async def run_sync_task(task: dict, trigger_type: str = "cron") -> dict:
    """执行一个同步任务（入口：调度器 / 手动触发 / 回补）。"""
    started = time.monotonic()
    batch = await batch_sql.create_batch(
        db, task_type="sync", task_id=task["id"],
        view_def_id=task["view_def_id"], trigger_type=trigger_type,
    )
    batch_id = batch["id"]
    try:
        ctx = await _load_task_context(task)
        if task["sync_mode"] == "incremental":
            scanned, upserted = await _run_incremental(task, ctx, batch_id)
        elif task["sync_mode"] == "full":
            scanned, upserted = await _run_full(task, ctx, batch_id)
        elif task["sync_mode"] == "group_refresh":
            scanned, upserted = await _run_group_refresh(task, ctx, batch_id)
        else:
            raise SyncError(f"视图同步模式不支持执行: {task['sync_mode']}")
        duration = int((time.monotonic() - started) * 1000)
        await batch_sql.finish_batch(
            db, batch_id=batch_id, status="success", rows_scanned=scanned,
            rows_upserted=upserted, rows_revoked=0, duration_ms=duration, error_summary=None,
        )
        await task_sql.touch_sync_task_status(db, task_id=task["id"], status="success",
                                              message=f"扫描 {scanned} / 写入 {upserted}")
        return {"batch_id": batch_id, "status": "success", "rows": upserted}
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
    """试跑预览：拉取前 N 行 + 每列空值率（不写任何表）。"""
    rows = await asyncio.to_thread(
        adapter.fetch_page, conn_cfg_decrypted, source_object,
        ["*"], None, None, 0, limit,
    )
    if rows:
        cols = list(rows[0].keys())
        null_rate = {c: round(sum(1 for r in rows if r.get(c) is None) / len(rows), 4) for c in cols}
        return {"rows": rows[:20], "total": len(rows), "columns": cols, "null_rate": null_rate}
    return {"rows": [], "total": 0, "columns": [], "null_rate": {}}
