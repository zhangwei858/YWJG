"""bern-drg 消费任务跑批实现：datafront.ods_* → drg 自己库表。

drg_case_batch：ods_ba 增量（synced_at 水位）→ t_drg_mr 核心字段整行替换；
               首批映射列以 t_drg_mr 实际列集动态收敛（完整 211 列映射在后续版本补齐）。
drg_dict_batch：ods_dict_dept → t_drg_dept_dict；ods_dip_case(drgdm/drgmc) → t_drg_main。
"""
from __future__ import annotations

import logging
import time

from ..sql import consume as sql

logger = logging.getLogger(__name__)


async def _refresh_mr_wide_mv(db) -> tuple[float, float]:
    """批次末尾全量刷新病案读模型物化：mv_drg_mr_wide（V6）+ mv_medical_record_fact（V13）。

    V6/V13 的刷新约定：任何写入 drg.t_drg_mr/_diag/_oper/_fee 的批处理
    结束后必须调用一次（存储过程事务内 DELETE+INSERT，读方由 InnoDB MVCC 保证
    看到完整旧快照）。读模型（v_drg_mr_wide / medical_record_fact → 物化表）
    依赖本挂钩保证增量病案可见。
    返回两个刷新各自的耗时（秒，供日志与批次信息记录）。
    """
    started = time.monotonic()
    await db.execute("CALL `drg`.`sp_refresh_mv_drg_mr_wide`()")
    wide_elapsed = time.monotonic() - started
    logger.info("mv_drg_mr_wide 宽表物化刷新完成，耗时 %.2fs", wide_elapsed)

    started = time.monotonic()
    await db.execute("CALL `drg`.`sp_refresh_mv_medical_record_fact`()")
    fact_elapsed = time.monotonic() - started
    logger.info("mv_medical_record_fact 病案物化刷新完成，耗时 %.2fs", fact_elapsed)
    return wide_elapsed, fact_elapsed


async def run_drg_case_batch(db) -> tuple[int, str]:
    state = await sql.get_state(db, "drg_case_batch")
    # 水位为 (synced_at, _id) 二元组；历史水位无 _id 段时按 0 起步
    # （同秒行会被重放一遍，replace_mr_row 幂等，无副作用）
    wm_raw = (state["watermark_value"] if state else None) or ""
    if "|" in wm_raw:
        init_wm, _, init_id = wm_raw.partition("|")
        last_wm, last_id = (init_wm or None), int(init_id or 0)
    else:
        last_wm, last_id = (wm_raw or None), 0
    rows_total = (state["rows_processed"] if state else 0) or 0

    cols = await sql.mr_columns(db)
    mapping = {zh: src for zh, src in sql.MR_COLUMN_MAP.items() if zh in cols}
    if "病案号" not in mapping:
        raise RuntimeError("t_drg_mr 缺少「病案号」列，无法跑批")
    zh_cols = list(mapping.keys())
    src_cols = [mapping[z] for z in zh_cols]
    cols_sql = ", ".join(src_cols)

    # P0-1：删除键按映射反查列索引（不写死 2/3），只以病案号判空跳过
    bah_idx = zh_cols.index("病案号")
    zycs_idx = zh_cols.index("住院次数") if "住院次数" in zh_cols else None

    processed = 0
    while True:
        rows = await sql.fetch_ba_increment(db, cols_sql, last_wm, last_id, limit=2000)
        if not rows:
            break
        for r in rows:
            values = [r.get(src) for src in src_cols]
            bah = values[bah_idx]
            if bah is None or not str(bah).strip():  # 空病案号才跳过
                logger.warning("ods_ba 行 _id=%s 病案号为空，跳过", r.get("_id"))
                continue
            zycs = values[zycs_idx] if zycs_idx is not None else None
            await sql.replace_mr_row(db, zh_cols, values, str(bah), zycs)
            processed += 1
        # 游标 = 末行 (synced_at, _id)：ORDER BY synced_at, _id 下末行即最大游标
        last_row = rows[-1]
        if last_row["synced_at"] is not None:
            last_wm = str(last_row["synced_at"])
            last_id = int(last_row["_id"])
        if len(rows) < 2000:
            break
    rows_total += processed
    await sql.set_state(
        db, task_code="drg_case_batch",
        watermark=(f"{last_wm}|{last_id}" if last_wm else None),
        rows_total=rows_total,
    )
    # 批次末尾刷新宽表/病案读模型物化，失败不吞——异常上抛让批次标 failed。
    # 数据未刷新比旧数据更危险：报表读路径（v_drg_mr_wide → mv_drg_mr_wide、
    # medical_record_fact → mv_medical_record_fact）已切到物化表，静默跳过刷新
    # 会让增量病案对报表不可见且无任何告警，宁可整批 failed 逼出人工介入。
    wide_elapsed, fact_elapsed = await _refresh_mr_wide_mv(db)
    return processed, (
        f"ods_ba→t_drg_mr 增量 {processed} 行（映射 {len(zh_cols)}/{len(sql.MR_COLUMN_MAP)} 列，"
        f"累计 {rows_total}）；mv_drg_mr_wide 刷新 {wide_elapsed:.2f}s，"
        f"mv_medical_record_fact 刷新 {fact_elapsed:.2f}s"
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
