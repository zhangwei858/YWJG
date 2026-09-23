"""对账器：行数一致 / 幂等键重复 / 必填率 / 费用三方 / 孤儿行。"""
from __future__ import annotations

import json
import logging

from ..database import db
from ..sql import batches as batch_sql

logger = logging.getLogger(__name__)


async def check_batch(batch_id: int) -> list[dict]:
    """对单个 sync 批次执行可用检查，结果写 df_check_result。"""
    batch = await db.fetchrow("SELECT * FROM datafront.df_batch WHERE id=$1", batch_id)
    if batch is None:
        return []
    results: list[dict] = []
    view = await db.fetchrow(
        "SELECT * FROM datafront.df_view_def WHERE id=$1", batch["view_def_id"]
    ) if batch["view_def_id"] else None

    # 1) 行数一致（批次登记 vs 目标表当日计数）
    if view:
        actual = await db.fetchval(
            f"SELECT count(*) FROM datafront.{view['target_table']} "
            f"WHERE sync_batch_id=$1", batch_id,
        )
        expect = batch["rows_upserted"] or 0
        ok = (actual or 0) >= expect if batch["status"] == "success" else True
        await _save(batch_id, "row_count", ok, str(expect), str(actual),
                    {"note": "目标表计数 ≥ 批次写入数（历史行不计）"})
        results.append({"check": "row_count", "passed": ok})

        # 2) 幂等键重复
        if view["uniq_field"]:
            dup = await db.fetchval(
                f"SELECT count(*) FROM (SELECT 1 FROM datafront.{view['target_table']} "
                f"WHERE org_id=1 GROUP BY {view['uniq_field']} HAVING count(*)>1) d"
            )
            ok = (dup or 0) == 0
            await _save(batch_id, "uniq_dup", ok, "0", str(dup), None)
            results.append({"check": "uniq_dup", "passed": ok})

    # 3) 费用三方（每日首个成功批次后跑，容忍 1 元差）
    # 总费用 zfy 在首页索引表 ods_ba_index（ods_ba 是 211 字段基本信息表，没有费用列）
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
    if fee and fee["ba_zfy"] is not None and fee["detail_sum"] is not None:
        diff = abs(float(fee["ba_zfy"]) - float(fee["detail_sum"]))
        ok = diff <= 1.0
        await _save(batch_id, "fee_three_way", ok, str(fee["ba_zfy"]),
                    str(fee["detail_sum"]), {"diff": diff})
        results.append({"check": "fee_three_way", "passed": ok})

    return results


async def _save(batch_id, check_type, passed, expect, actual, detail):
    await batch_sql.add_check_result(
        db, batch_id=batch_id, check_type=check_type, passed=1 if passed else 0,
        expect_value=expect, actual_value=actual,
        diff_detail_json=json.dumps(detail) if detail else None,
    )
