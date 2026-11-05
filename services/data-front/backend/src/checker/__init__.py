"""对账器：行数一致 / 幂等键重复 / 费用三方 / 孤儿行。

DF-018 的三处口径修正：
- 失败/跳过批次不再"恒通过"：这类批次没有可对账的写入，如实记 N/A（不落 df_check_result 行）；
- 行数一致改成相等判定：改前 `actual >= expect` 只防"少写"不防"多挂"，
  且与 uniq_dup 各查各的，看不出两者互为解释；
- 幂等键重复用**目标列**（映射解析 + ods 表真实唯一键），不再把源端字段名当目标列
  （B7a 遗留：`GROUP BY {view['uniq_field']}` 在 HIS 大写字典下直接 Unknown column）；
- 结果按 (batch_id, check_type) 覆盖写（V5 建唯一键），不再一次点击累一份。
"""
from __future__ import annotations

import json
import logging

from ..database import db
from ..sql import batches as batch_sql
from ..sql import views as view_sql

logger = logging.getLogger(__name__)

# 目标表里由引擎维护的公共列，不参与业务唯一键
_META_COLS = {"_id", "org_id", "source_system", "sync_batch_id", "synced_at", "is_revoked"}


def _na(check_type: str, note: str) -> dict:
    """不可对账的检查项：字段名与 df_check_result 列同名，界面一份渲染口径。

    passed 列是 SMALLINT NOT NULL，N/A 本来就不能落库；这里只回给调用方，
    让"这项没跑"在界面上看得见，而不是从结果里消失。
    """
    return {"check_type": check_type, "passed": None,
            "expect_value": None, "actual_value": None, "note": note}


async def _load_batch(batch_id: int) -> dict | None:
    return await db.fetchrow("SELECT * FROM datafront.df_batch WHERE id=$1", batch_id)


async def _load_view(batch: dict) -> dict | None:
    if not batch["view_def_id"]:
        return None
    return await db.fetchrow(
        "SELECT * FROM datafront.df_view_def WHERE id=$1", batch["view_def_id"]
    )


async def _check_row_count(batch_id: int, batch: dict, view: dict) -> dict:
    """行数一致：批次登记写入数 vs 目标表本批 sync_batch_id 命中数。"""
    actual = await db.fetchval(
        f"SELECT count(*) FROM datafront.{view['target_table']} "
        f"WHERE sync_batch_id=$1", batch_id,
    ) or 0
    expect = batch["rows_upserted"] or 0
    ok = actual == expect
    await _save(batch_id, "row_count", ok, str(expect), str(actual),
                {"note": "本批 sync_batch_id 命中行数应与批次登记写入数相等；"
                         "少出的行数若与 uniq_dup 的重复数吻合，则是源内重复键被 upsert 折叠"})
    return {"check_type": "row_count", "passed": ok,
            "expect_value": str(expect), "actual_value": str(actual)}


async def _check_unique_duplicates(batch_id: int, view: dict) -> dict:
    """幂等键重复：按目标列唯一键分组，重复计数必须为 0。"""
    key_cols = await _dup_key_columns(view)
    if not key_cols:
        return _na("uniq_dup", f"{view['target_table']} 无可用唯一键，跳过重复检测")
    dup = await db.fetchval(
        f"SELECT count(*) FROM (SELECT 1 FROM datafront.{view['target_table']} "
        f"GROUP BY {', '.join(f'`{c}`' for c in key_cols)} HAVING count(*)>1) d"
    ) or 0
    ok = dup == 0
    await _save(batch_id, "uniq_dup", ok, "0", str(dup),
                {"key_columns": key_cols})
    return {"check_type": "uniq_dup", "passed": ok,
            "expect_value": "0", "actual_value": str(dup),
            "note": f"按 ({', '.join(key_cols)}) 查重"}


async def _check_fee_three_way(batch_id: int) -> dict | None:
    """费用三方：首页索引总费用 vs 明细合计，容忍 1 元差；缺数据时不产出结果。

    总费用 zfy 在首页索引表 ods_ba_index（ods_ba 是 211 字段基本信息表，没有费用列）。
    """
    fee = await db.fetchrow(
        """
        SELECT
          (SELECT zfy FROM datafront.ods_ba_index WHERE org_id=1 AND zfy IS NOT NULL
           ORDER BY synced_at DESC LIMIT 1) AS ba_zfy,
          (SELECT SUM(je) FROM datafront.ods_fee_detail WHERE org_id=1
           AND relation_field = (SELECT relation_field FROM datafront.ods_ba_index
                                 WHERE org_id=1 ORDER BY synced_at DESC LIMIT 1)) AS detail_sum
        """
    )
    if not (fee and fee["ba_zfy"] is not None and fee["detail_sum"] is not None):
        return None
    diff = abs(float(fee["ba_zfy"]) - float(fee["detail_sum"]))
    ok = diff <= 1.0
    await _save(batch_id, "fee_three_way", ok, str(fee["ba_zfy"]),
                str(fee["detail_sum"]), {"diff": diff})
    return {"check_type": "fee_three_way", "passed": ok,
            "expect_value": str(fee["ba_zfy"]),
            "actual_value": str(fee["detail_sum"]),
            "note": f"差额 {diff:.2f}，容忍 1 元"}


async def check_batch(batch_id: int) -> list[dict]:
    """对单个 sync 批次执行可用检查，结果写 df_check_result。"""
    batch = await _load_batch(batch_id)
    if batch is None:
        return []
    # 未成功的批次：本轮没有完整写入，任何"通过"都是假的（改前硬记 ok=True）
    if batch["status"] != "success":
        return [_na("row_count", f"批次状态为 {batch['status']}，无写入可对账")]

    results: list[dict] = []
    view = await _load_view(batch)
    if view:
        # 1) 行数一致（批次登记 vs 目标表本批计数）
        results.append(await _check_row_count(batch_id, batch, view))
        # 2) 幂等键重复
        results.append(await _check_unique_duplicates(batch_id, view))

    # 3) 费用三方（每日首个成功批次后跑，容忍 1 元差）
    fee_result = await _check_fee_three_way(batch_id)
    if fee_result is not None:
        results.append(fee_result)
    return results


async def _dup_key_columns(view: dict) -> list[str]:
    """重复检测要按的列：ods 表真实唯一键优先，退回 uniq_field 映射出的目标列。

    改前 `GROUP BY {view['uniq_field']}` 用的是**源端**字段名（HIS 字典大写），
    而目标表列名小写——B7a 把写侧的大小写命名空间分开了，这里当时没跟上。
    """
    real = await view_sql.first_unique_key(db, view["target_table"])
    if real:
        # 原样使用（含 org_id）：去掉租户列会把"不同院区同病案号"误判成重复
        return real
    uniq = view["uniq_field"]
    if not uniq:
        return []
    maps = await view_sql.list_field_maps(db, view["id"])
    for m in maps:
        if m["source_field"].lower() == uniq.lower() and m["target_column"].lower() not in _META_COLS:
            return [m["target_column"]]
    return []


async def _save(batch_id, check_type, passed, expect, actual, detail):
    await batch_sql.add_check_result(
        db, batch_id=batch_id, check_type=check_type, passed=1 if passed else 0,
        expect_value=expect, actual_value=actual,
        diff_detail_json=json.dumps(detail, ensure_ascii=False) if detail else None,
    )
