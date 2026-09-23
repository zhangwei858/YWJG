"""quota 消费任务跑批实现：datafront.ods_* → quota 自己库表。

quota_metric_batch：ods_ba_index 月度聚合（病案量/平均总费用）→ t_quota_qc_data；
quota_qc_batch：ods_mr_doc 月度文书量 → t_quota_qc_data。
首批为全院口径（dept_id=0 哨兵），科室维度随科室主数据统一后扩展。
"""
from __future__ import annotations

from ..sql import consume as sql


def _affected(status: str) -> int:
    return int(status.split()[-1])


async def run_quota_metric_batch(db) -> tuple[int, str]:
    n = _affected(await sql.upsert_monthly_metrics(db))
    await sql.set_state(db, task_code="quota_metric_batch", watermark=None, rows_total=0)
    return 2, f"月度指标已刷新（MR_COUNT/AVG_TOTAL_FEE，影响 {n} 行）"


async def run_quota_qc_batch(db) -> tuple[int, str]:
    n = _affected(await sql.upsert_doc_counts(db))
    await sql.set_state(db, task_code="quota_qc_batch", watermark=None, rows_total=0)
    return 1, f"文书量指标已刷新（MR_DOC_COUNT，影响 {n} 行）"


RUNNERS = {
    "quota_metric_batch": run_quota_metric_batch,
    "quota_qc_batch": run_quota_qc_batch,
}
