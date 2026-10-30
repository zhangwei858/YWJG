"""同步执行器：incremental / full / group_refresh 三模式（TEMP 直通映射，重构方向见设计方案 3.4）。

安全缓解（TEMP 期）：
- 目标列名/表名白名单正则 ^[a-z_][a-z0-9_]{0,62}$ 且必须已存在于 ods 表（information_schema 校验）
- 标识符过白名单后用反引号拼接；值全部走 $n 占位符，由 ywjg_common.sqlbind 渲染成字面量后发送
- 水位只在批次成功后推进
- 增量拉取用 keyset 游标（P0-G）：源库适配层见 source_adapter.fetch_page
"""
from __future__ import annotations

import asyncio
import logging
import re
import time
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from ..database import db
from ..sql import batches as batch_sql
from ..sql import connections as conn_sql
from ..sql import sync as sync_sql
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
    if not col or not PG_IDENT_RE.match(col):
        raise SyncError(f"非法目标列名: {col!r}")
    return col


def _lower_ident(v, field: str) -> str | None:
    """标识符统一小写后过白名单。

    P1-2 运行时兜底：种子/历史数据可能存大写（UPDATE_DATE/RELATION_FIELD 等），
    目标侧白名单只认小写，这里统一 lower 再校验；源库侧 Oracle/SQL Server 对
    未加引号标识符均大小写不敏感（Oracle 内部归一大写，适配层会再 upper，
    见 source_adapter._src_ident），小写传递不影响源库解析。
    """
    if v is None or str(v) == "":
        return None
    return _pg_safe(str(v).lower())


def _normalize_wm_value(v):
    """水位值归一为可比较类型（P2-4：修复数值型水位按字符串比较 "9" > "10" 的回退）。

    datetime/date → datetime；数值/数值字符串 → Decimal；日期格式字符串 → datetime；
    其余（既非日期也非数值）抛 SyncError 明确报错，不做静默字符串比较。
    """
    if v is None:
        return None
    if isinstance(v, datetime):
        return v
    if isinstance(v, date):
        return datetime(v.year, v.month, v.day)
    if isinstance(v, Decimal):
        return v
    if isinstance(v, bool):
        raise SyncError(f"水位值类型不支持: {v!r}")
    if isinstance(v, (int, float)):
        return Decimal(str(v))
    if isinstance(v, str):
        s = v.strip()
        try:
            return datetime.fromisoformat(s)
        except ValueError:
            pass
        try:
            return Decimal(s)
        except InvalidOperation:
            raise SyncError(f"水位值既非日期也非数值格式，无法归一比较: {v!r}")
    raise SyncError(f"水位值类型不支持: {type(v).__name__}")


async def _load_task_context(task: dict) -> dict:
    """组装任务上下文：连接配置（解密）+ 归一标识符 + 映射列 + 目标表列校验。"""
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
    ctx = {
        "cfg": cfg, "maps": maps,
        # 标识符统一小写 + 白名单（uniq/relation/watermark 任一为大写都会在 _pg_safe 崩任务）
        "source_object": _lower_ident(task["source_object"], "source_object"),
        "target_table": _lower_ident(task["target_table"], "target_table"),
        "uniq_field": _lower_ident(task["uniq_field"], "uniq_field"),
        "relation_field": _lower_ident(task["relation_field"], "relation_field"),
        "watermark_field": _lower_ident(task["watermark_field"], "watermark_field"),
    }
    # 目标列必须已存在于 ods 表（information_schema 校验，防任意列注入）
    table_cols = {r["column_name"] for r in await view_sql.table_columns(db, ctx["target_table"])}
    bad = [m["target_column"] for m in maps if m["target_column"] not in table_cols]
    if bad:
        raise SyncError(f"目标列不存在于 {ctx['target_table']}: {bad[:5]}")
    return ctx


def _pick_tie_field(maps: list[dict], ctx: dict) -> str:
    """keyset tiebreak 列选择（P0-G）：主键标记列 > uniq_field > 水位列自身（退化）。

    uniq_field 即源视图声明的唯一字段（种子口径，同名直通下通常也在映射内），
    未入映射也可作 ORDER BY/WHERE 列直接引用；都没有时退化为水位列自身——
    页内元组游标 ``(wm = :last AND wm > :last_tie)`` 恒假，等效 ``wm > :last``，
    同水位组跨页边界存在截断风险；断点续跑用 ``wm >= :last`` 整组重拉
    （upsert 幂等无副作用），保证上一轮边界行不丢失。非退化时元组游标完全无截断。
    """
    for m in maps:
        if m.get("pk_yn") and m.get("source_field"):
            return str(m["source_field"]).lower()
    if ctx["uniq_field"]:
        return ctx["uniq_field"]
    return ctx["watermark_field"] or ""


def _build_upsert_sql(table: str, maps, uniq_field: str) -> tuple[str, list[str], list]:
    """构造 upsert（ON DUPLICATE KEY 幂等）。返回 (sql, 目标列, transform 元数据)。

    拼接模板集中在 sql/sync.build_upsert_sql；此处负责全部标识符的白名单校验。
    """
    cols = ["org_id", "source_system", "sync_batch_id"] + [_pg_safe(m["target_column"]) for m in maps]
    enc_flags = [m["transform_type"] == "encrypt" for m in maps]
    uniq = _pg_safe(uniq_field)
    # ods 表只有 (org_id, uniq_field) 一个唯一键，故不指定冲突目标列的 ON DUPLICATE KEY 与原 PG 语义等价
    sql = sync_sql.build_upsert_sql(_pg_safe(table), cols, uniq)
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
    """水位增量：keyset 分页拉取（P0-G 修复）→ upsert → 成功后推进水位。

    游标推进：
    - 首页以库中持久化水位（仅值）做 ``wm >= :last`` 断点重拉——上轮若同水位组
      恰好截断在页边界，重拉保证不丢（upsert 幂等）
    - 后续页以"上一页最后一行 (wm, tie)"做元组游标：拉取期间源库新写入只会落在
      游标之后，不再有 OFFSET 窗口后推导致的静默漏数
    - 水位只在整批成功后推进；断点续跑绑定归一后的类型值（datetime/Decimal），
      驱动按原生类型发送，避免字符串隐式转换（P2-4）
    """
    if not ctx["watermark_field"]:
        raise SyncError("增量同步缺少水位字段（watermark_field），请先在视图配置中设置")
    wm_row = await view_sql.get_watermark(db, task["view_def_id"])
    stored_wm = wm_row["watermark_value"] if wm_row else None
    sql, cols, enc_flags = _build_upsert_sql(ctx["target_table"], ctx["maps"], ctx["uniq_field"])
    wf = ctx["watermark_field"]
    tie_field = _pick_tie_field(ctx["maps"], ctx)
    try:
        norm_max = _normalize_wm_value(stored_wm)
        initial_norm = norm_max
    except SyncError as e:
        raise SyncError(f"库中存量水位无法归一: {e}")
    cur_wm, cur_tie = norm_max, None  # 断点：仅水位值（>= 重拉同值组）
    max_wm = stored_wm  # 待回写的原始值（str() 后落 df_watermark）
    total = 0
    prev_cursor: tuple[str, str] | None = None
    while True:
        rows = await asyncio.to_thread(
            adapter.fetch_page, ctx["cfg"], ctx["source_object"],
            [m["source_field"] for m in ctx["maps"]],
            wf, tie_field, cur_wm, cur_tie, task["batch_size"],
        )
        if not rows:
            break
        async with db.transaction() as conn:
            for r in rows:
                await conn.execute(sql, *_row_values(r, ctx["maps"], cols, enc_flags, batch_id, task["view_code"]))
        total += len(rows)
        # 水位最大值（归一类型比较，类型不一致/不可解析时明确报错而非静默错序）
        for r in rows:
            v = r.get(wf)
            if v is None:
                continue
            try:
                nv = _normalize_wm_value(v)
                if norm_max is None or nv > norm_max:
                    norm_max, max_wm = nv, v
            except TypeError:
                raise SyncError(f"水位值类型不一致，无法比较: {max_wm!r} vs {v!r}")
        if task["max_rows_per_run"] and total >= task["max_rows_per_run"]:
            break
        if len(rows) < task["batch_size"]:
            break  # 短页即到底（keyset 下重读安全，此处直接省一次空页往返）
        # 整页拉满 → 用最后一行推进页游标；水位列为 NULL 无法续读时大声失败
        last = rows[-1]
        cur_wm = last.get(wf)
        if cur_wm is None:
            raise SyncError(f"源表水位列 {wf} 存在 NULL 值，无法推进 keyset 游标")
        cur_tie = last.get(tie_field) if tie_field else None
        # 游标停滞守卫：tie 列在页边界为 NULL 时会触发 >= 重拉，若游标两次相同
        # 说明下一页仍是同一页（排序不稳定/组超页且 tie 全 NULL），大声失败防死循环
        cursor = (str(cur_wm), str(cur_tie))
        if cursor == prev_cursor:
            raise SyncError(
                "keyset 游标停滞（相邻两页游标相同），请检查水位/tie 列是否含 NULL 或排序不稳定")
        prev_cursor = cursor
    if norm_max != initial_norm and max_wm is not None:
        await view_sql.set_watermark(db, view_def_id=task["view_def_id"], value=str(max_wm), batch_id=batch_id)
    return total, total


async def _run_full(task: dict, ctx: dict, batch_id: int) -> tuple[int, int]:
    """全量（字典小表）：OFFSET 分页。

    全量模式面向字典小表，拉取期间源库 churn 低且 upsert 幂等，OFFSET 风窗偏移
    风险可接受（真正高并发写入的增量链路已改 keyset，见 _run_incremental）。
    """
    sql, cols, enc_flags = _build_upsert_sql(ctx["target_table"], ctx["maps"], ctx["uniq_field"])
    order_by = str(ctx["maps"][0]["source_field"]).lower() if ctx["maps"] else None
    total, skip = 0, 0
    while True:
        rows = await asyncio.to_thread(
            adapter.fetch_page_offset, ctx["cfg"], ctx["source_object"],
            [m["source_field"] for m in ctx["maps"]], skip, task["batch_size"],
            order_by=order_by,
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
    if not ctx["relation_field"]:
        raise SyncError("整组刷新缺少关联字段（relation_field），请先在视图配置中设置")
    rel = _pg_safe(ctx["relation_field"])
    relations = await db.fetch(sync_sql.build_distinct_relations_sql(rel))
    rel_list = [r[rel] for r in relations]
    if not rel_list:
        return 0, 0
    rows = await asyncio.to_thread(
        adapter.fetch_relations, ctx["cfg"], ctx["source_object"],
        ctx["relation_field"], rel_list,
    )
    table = ctx["target_table"]
    cols = [_pg_safe(m["target_column"]) for m in ctx["maps"]]
    enc_flags = [m["transform_type"] == "encrypt" for m in ctx["maps"]]
    aes = get_aes()
    async with db.transaction() as conn:
        # 整组替换：删清单内旧明细再插入
        for i in range(0, len(rel_list), 1000):
            chunk = rel_list[i:i + 1000]
            await conn.execute(
                sync_sql.build_delete_by_relations_sql(table, rel, len(chunk)), *chunk,
            )
    # P2-6：逐行 INSERT 大事务 → 分批 executemany（每 2000 行一提交，缩短事务持锁时间）。
    # 分批后中途失败会留下半量数据：批次标记 failed + checker 对账兜底，重跑按整组替换幂等。
    all_cols = ["org_id", "source_system", "sync_batch_id"] + cols
    insert_sql = sync_sql.build_insert_plain_sql(table, all_cols)
    params: list[list] = []
    for r in rows:
        vals = []
        for m, c, enc in zip(ctx["maps"], cols, enc_flags):
            v = r.get(m["source_field"].lower())
            if enc and v:
                v = aes.encrypt(str(v))
            vals.append(v)
        params.append([1, task["view_code"], batch_id] + vals)
    for i in range(0, len(params), 2000):
        chunk = params[i:i + 2000]
        async with db.transaction() as conn:
            await conn.executemany(insert_sql, chunk)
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
    """试跑预览：SELECT * 拉取前 N 行 + 每列空值率（只读不写，不落任何表）。

    P1-1：`*` 不进标识符白名单（原实现 `_assert_ident('*')` 必抛错导致试跑 100% 崩），
    走 fetch_page_offset 直通 SELECT *；返回补 elapsed_ms 供前端展示。
    """
    started = time.monotonic()
    rows = await asyncio.to_thread(
        adapter.fetch_page_offset, conn_cfg_decrypted, source_object,
        ["*"], 0, limit, order_by=None,
    )
    elapsed_ms = int((time.monotonic() - started) * 1000)
    if rows:
        cols = list(rows[0].keys())
        null_rate = {c: round(sum(1 for r in rows if r.get(c) is None) / len(rows), 4) for c in cols}
        return {"rows": rows[:20], "total": len(rows), "columns": cols,
                "null_rate": null_rate, "elapsed_ms": elapsed_ms}
    return {"rows": [], "total": 0, "columns": [], "null_rate": {}, "elapsed_ms": elapsed_ms}
