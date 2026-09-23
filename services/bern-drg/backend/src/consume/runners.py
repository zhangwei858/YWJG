"""bern-drg 消费任务跑批实现：datafront.ods_* → drg 自己库表。

drg_case_batch：ods_ba 增量（synced_at 水位）→ t_drg_mr 核心字段整行替换；
               首批映射列以 t_drg_mr 实际列集动态收敛（完整 211 列映射在后续版本补齐）。
drg_dict_batch：ods_dict_dept → t_drg_dept_dict；ods_dip_case(drgdm/drgmc) → t_drg_main。
"""
from __future__ import annotations

import logging

from ..sql import consume as sql

logger = logging.getLogger(__name__)


async def run_drg_case_batch(db) -> tuple[int, str]:
    state = await sql.get_state(db, "drg_case_batch")
    wm = state["watermark_value"] if state else None
    rows_total = (state["rows_processed"] if state else 0) or 0

    cols = await sql.mr_columns(db)
    mapping = {zh: src for zh, src in sql.MR_COLUMN_MAP.items() if zh in cols}
    if "病案号" not in mapping:
        raise RuntimeError("t_drg_mr 缺少「病案号」列，无法跑批")
    zh_cols = list(mapping.keys())
    src_cols = [mapping[z] for z in zh_cols]
    cols_sql = ", ".join(src_cols)

    processed, max_wm, last_wm = 0, wm, wm
    while True:
        rows = await sql.fetch_ba_increment(db, cols_sql, last_wm, limit=2000)
        if not rows:
            break
        for r in rows:
            values = [r.get(src) for src in src_cols]
            if values[0] is None:  # 无病案号跳过
                continue
            await sql.replace_mr_row(db, zh_cols, values)
            processed += 1
        last_wm = str(rows[-1]["synced_at"])
        if rows[-1]["synced_at"] is not None:
            s = str(rows[-1]["synced_at"])
            if max_wm is None or s > max_wm:
                max_wm = s
        if len(rows) < 2000:
            break
    rows_total += processed
    await sql.set_state(
        db, task_code="drg_case_batch", watermark=max_wm, rows_total=rows_total
    )
    return processed, (
        f"ods_ba→t_drg_mr 增量 {processed} 行（映射 {len(zh_cols)}/{len(sql.MR_COLUMN_MAP)} 列，"
        f"累计 {rows_total}）"
    )


def _affected(status: str) -> int:
    """db.execute 返回 asyncpg 风格状态串（'INSERT 0 N'/'UPDATE N'），取末段计数。"""
    return int(status.split()[-1])


async def run_drg_dict_batch(db) -> tuple[int, str]:
    n_dept = _affected(await sql.upsert_dept_dict(db))
    n_group = _affected(await sql.upsert_drg_main(db))
    await sql.set_state(db, task_code="drg_dict_batch", watermark=None, rows_total=0)
    return n_group, f"科室字典 upsert 完成；新增病组目录 {n_group} 条（dept 影响行 {n_dept}）"


RUNNERS = {
    "drg_case_batch": run_drg_case_batch,
    "drg_dict_batch": run_drg_dict_batch,
}
