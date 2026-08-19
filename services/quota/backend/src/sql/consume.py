"""quota 消费跑批 SQL（读 datafront.ods_* → 写 quota 自己库表）。"""
from __future__ import annotations

# ---------- 调度契约（与 data-front 共享表，方案 3.5） ----------


async def my_tasks(db, service: str):
    return await db.fetch(
        """
        SELECT id, task_code, task_name, cron_expr, enabled, depends_on_task_code
        FROM datafront.df_consume_task
        WHERE consumer_service = $1
        ORDER BY id
        """,
        service,
    )


async def claim_triggered(db, service: str):
    return await db.fetch(
        """
        UPDATE datafront.df_consume_task
        SET trigger_requested=0, updated_at=now(), version=version+1
        WHERE id IN (
            SELECT id FROM datafront.df_consume_task
            WHERE consumer_service=$1 AND enabled=1 AND trigger_requested=1
            FOR UPDATE SKIP LOCKED
        )
        RETURNING id, task_code
        """,
        service,
    )


async def depends_ok(db, sync_task_code: str) -> bool:
    from datetime import date

    row = await db.fetchrow(
        "SELECT last_status, last_run_at FROM datafront.df_sync_task WHERE task_code=$1",
        sync_task_code,
    )
    return bool(
        row
        and row["last_status"] == "success"
        and row["last_run_at"] is not None
        and row["last_run_at"].date().isoformat() == date.today().isoformat()
    )


async def create_batch(db, *, task_id: int, trigger_type: str):
    return await db.fetchrow(
        """
        INSERT INTO datafront.df_batch (task_type, task_id, trigger_type)
        VALUES ('consume', $1, $2) RETURNING id
        """,
        task_id, trigger_type,
    )


async def finish_batch(db, *, batch_id, status, rows, duration_ms, error):
    await db.execute(
        """
        UPDATE datafront.df_batch
        SET finished_at=now(), status=$2, rows_scanned=$3, rows_upserted=$3,
            duration_ms=$4, error_summary=$5
        WHERE id=$1
        """,
        batch_id, status, rows, duration_ms, (error or "")[:2000],
    )


async def report_status(db, *, task_code, status, message, rows, duration_ms):
    await db.execute(
        """
        UPDATE datafront.df_consume_task
        SET last_run_at=now(), last_status=$2, last_message=$3,
            rows_processed=$4, duration_ms=$5, version=version+1, updated_at=now()
        WHERE task_code=$1
        """,
        task_code, status, (message or "")[:500], rows, duration_ms,
    )


# ---------- 本服务状态水位 ----------


async def get_state(db, task_code: str):
    return await db.fetchrow(
        "SELECT watermark_value, rows_processed FROM quota.t_quota_consume_state "
        "WHERE task_code=$1",
        task_code,
    )


async def set_state(db, *, task_code, watermark, rows_total):
    await db.execute(
        """
        INSERT INTO quota.t_quota_consume_state (task_code, watermark_value, rows_processed)
        VALUES ($1, $2, $3)
        ON CONFLICT (task_code) DO UPDATE
        SET watermark_value=EXCLUDED.watermark_value, rows_processed=EXCLUDED.rows_processed,
            updated_at=now()
        """,
        task_code, watermark, rows_total,
    )


# ---------- 业务跑批：quota_metric_batch（ods_ba_index 月度聚合 → t_quota_qc_data） ----------


async def upsert_monthly_metrics(db) -> int:
    """按出院月聚合：病案量 MR_COUNT / 平均总费用 AVG_TOTAL_FEE（全院口径）。

    幂等：UNIQUE(indicator_code, dept_id, period_start) ON CONFLICT 覆盖。
    """
    return await db.execute(
        """
        WITH agg AS (
          SELECT date_trunc('month', cysj) AS mon,
                 count(*) AS cnt,
                 avg(zfy) AS avg_fee
          FROM datafront.ods_ba_index
          WHERE org_id=1 AND is_revoked=0 AND cysj IS NOT NULL
          GROUP BY 1
        )
        INSERT INTO quota.t_quota_qc_data
            (indicator_code, dept_id, period_start, period_end, value, unit, source_note)
        SELECT 'MR_COUNT', NULL, mon::date, (mon + interval '1 month - 1 day')::date,
               cnt, '例', 'data-front:ods_ba_index'
        FROM agg
        UNION ALL
        SELECT 'AVG_TOTAL_FEE', NULL, mon::date, (mon + interval '1 month - 1 day')::date,
               round(avg_fee, 2), '元', 'data-front:ods_ba_index'
        FROM agg WHERE avg_fee IS NOT NULL
        ON CONFLICT (indicator_code, dept_id, period_start) DO UPDATE
        SET value=EXCLUDED.value, period_end=EXCLUDED.period_end,
            source_note=EXCLUDED.source_note, updated_at=now(), is_deleted=0
        """
    )


# ---------- 业务跑批：quota_qc_batch（ods_mr_doc 月度文书量 → t_quota_qc_data） ----------


async def upsert_doc_counts(db) -> int:
    return await db.execute(
        """
        WITH agg AS (
          SELECT date_trunc('month', create_date) AS mon, count(*) AS cnt
          FROM datafront.ods_mr_doc
          WHERE org_id=1 AND is_revoked=0 AND create_date IS NOT NULL
          GROUP BY 1
        )
        INSERT INTO quota.t_quota_qc_data
            (indicator_code, dept_id, period_start, period_end, value, unit, source_note)
        SELECT 'MR_DOC_COUNT', NULL, mon::date, (mon + interval '1 month - 1 day')::date,
               cnt, '份', 'data-front:ods_mr_doc'
        FROM agg
        ON CONFLICT (indicator_code, dept_id, period_start) DO UPDATE
        SET value=EXCLUDED.value, source_note=EXCLUDED.source_note,
            updated_at=now(), is_deleted=0
        """
    )
