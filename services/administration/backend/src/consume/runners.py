"""administration 消费任务跑批实现：datafront.ods_* → admin 自己库表。

admin_dict_batch：ods_dict_physician 增量（synced_at 水位）→ t_admin_physician upsert；
admin_med_batch：ods_order 月度医嘱量 → t_admin_drug_usage（全院口径哨兵 department_id=0）。
"""
from __future__ import annotations

import logging

from ..sql import consume as sql

logger = logging.getLogger(__name__)


async def run_admin_dict_batch(db) -> tuple[int, str]:
    state = await sql.get_state(db, "admin_dict_batch")
    wm = state["watermark_value"] if state else None
    rows_total = (state["rows_processed"] if state else 0) or 0

    processed, max_wm, last_wm = 0, wm, wm
    while True:
        rows = await sql.fetch_new_physicians(db, last_wm, limit=1000)
        if not rows:
            break
        for r in rows:
            if not r["ysdm"]:
                continue
            try:
                await sql.upsert_physician(
                    db, ysmc=r["ysmc"], ysdm=r["ysdm"], ys_ksmc=r["ys_ksmc"],
                    ys_ksdm=r["ys_ksdm"], yscode=r["yscode"], zc=r["zc"],
                    zyzs=r["zyzs"], zylb=r["zylb"], zyfw=r["zyfw"], zzzt=r["zzzt"],
                )
                processed += 1
            except Exception:  # noqa: BLE001 - 单行失败收集后继续
                logger.exception("医师 upsert 失败: %s", r["ysdm"])
        last_wm = rows[-1]["synced_text"]
        if max_wm is None or last_wm > max_wm:
            max_wm = last_wm
        if len(rows) < 1000:
            break
    rows_total += processed
    await sql.set_state(
        db, task_code="admin_dict_batch", watermark=max_wm, rows_total=rows_total
    )
    return processed, (
        f"ods_dict_physician→t_admin_physician 增量 {processed} 行（累计 {rows_total}）；"
        "注：源无性别/入职字段，gender=0、hire_date=导入日"
    )


async def run_admin_med_batch(db) -> tuple[int, str]:
    # 同一事务：DELETE 成功但 INSERT 失败会丢整月统计，必须原子
    async with db.transaction() as conn:
        await sql.delete_monthly_orders(conn)
        n = await sql.insert_monthly_orders(conn)
    await sql.set_state(db, task_code="admin_med_batch", watermark=None, rows_total=0)
    return n, f"月度医嘱量统计已刷新（影响 {n} 行，全院口径）"


RUNNERS = {
    "admin_dict_batch": run_admin_dict_batch,
    "admin_med_batch": run_admin_med_batch,
}
