"""df_batch / df_check_result 表 SQL。"""
from __future__ import annotations


async def create_batch(db, *, task_type, task_id, view_def_id, trigger_type):
    return await db.fetchrow(
        """
        INSERT INTO datafront.df_batch (task_type, task_id, view_def_id, trigger_type)
        VALUES ($1, $2, $3, $4) RETURNING id
        """,
        task_type, task_id, view_def_id, trigger_type,
    )


async def finish_batch(db, *, batch_id, status, rows_scanned, rows_upserted,
                       rows_revoked, duration_ms, error_summary):
    return await db.execute(
        """
        UPDATE datafront.df_batch
        SET finished_at=now(), status=$2, rows_scanned=$3, rows_upserted=$4,
            rows_revoked=$5, duration_ms=$6, error_summary=$7
        WHERE id=$1
        """,
        batch_id, status, rows_scanned, rows_upserted, rows_revoked, duration_ms,
        (error_summary or "")[:2000],
    )


async def list_batches(db, *, task_type=None, view_def_id=None, limit=100):
    return await db.fetch(
        """
        SELECT b.id, b.task_type, b.task_id, b.view_def_id, b.trigger_type,
               b.started_at, b.finished_at, b.status, b.rows_scanned,
               b.rows_upserted, b.rows_revoked, b.duration_ms, b.error_summary,
               COALESCE(v.view_code, '') AS view_code,
               CASE b.task_type WHEN 'sync' THEN st.task_code ELSE ct.task_code END AS task_code
        FROM datafront.df_batch b
        LEFT JOIN datafront.df_view_def v ON v.id = b.view_def_id
        LEFT JOIN datafront.df_sync_task st ON st.id = b.task_id AND b.task_type = 'sync'
        LEFT JOIN datafront.df_consume_task ct ON ct.id = b.task_id AND b.task_type = 'consume'
        WHERE ($1::varchar IS NULL OR b.task_type = $1)
          AND ($2::bigint IS NULL OR b.view_def_id = $2)
        ORDER BY b.started_at DESC LIMIT $3
        """,
        task_type, view_def_id, limit,
    )


async def batch_stats(db):
    """监控看板：今日/近7日两类任务汇总。"""
    return await db.fetchrow(
        """
        SELECT
          count(*) FILTER (WHERE started_at::date = current_date) AS today_total,
          count(*) FILTER (WHERE started_at::date = current_date AND status = 'failed') AS today_failed,
          count(*) FILTER (WHERE started_at >= current_date - interval '7 days') AS week_total,
          count(*) FILTER (WHERE started_at >= current_date - interval '7 days' AND status = 'failed') AS week_failed
        FROM datafront.df_batch
        """
    )


async def add_check_result(db, *, batch_id, check_type, passed,
                           expect_value, actual_value, diff_detail_json):
    return await db.execute(
        """
        INSERT INTO datafront.df_check_result
            (batch_id, check_type, passed, expect_value, actual_value, diff_detail_json)
        VALUES ($1,$2,$3,$4,$5,$6::jsonb)
        """,
        batch_id, check_type, passed, expect_value, actual_value, diff_detail_json,
    )
