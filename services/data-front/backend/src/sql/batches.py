"""df_batch / df_check_result 表 SQL。"""
from __future__ import annotations


async def create_batch(db, *, task_type, task_id, view_def_id, trigger_type,
                       status: str = "running"):
    """建批次行。status='queued' 用于手动触发：任务还在排队/抢锁，此时
    行若记 running 就与"上一批未结束"的 skip 判据混在一起，看不出真实状态。
    """
    new_id = await db.insert(
        """
        INSERT INTO datafront.df_batch (task_type, task_id, view_def_id, trigger_type, status)
        VALUES ($1, $2, $3, $4, $5)
        """,
        task_type, task_id, view_def_id, trigger_type, status,
    )
    return {"id": new_id}


async def get_batch(db, batch_id: int):
    """按 id 取单批次（对账/重跑入口先验存在性，DF-018）。"""
    return await db.fetchrow(
        "SELECT id, task_type, task_id, view_def_id, status FROM datafront.df_batch WHERE id=$1",
        batch_id,
    )


async def mark_batch_running(db, *, batch_id):
    """手动触发的 queued 批次正式开始执行时翻正（不新增行，列表行数=真实执行次数）。"""
    return await db.execute(
        "UPDATE datafront.df_batch SET status='running' WHERE id=$1 AND status='queued'",
        batch_id,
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


async def list_batches(db, *, task_type=None, view_def_id=None, offset=0, limit=100):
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
        WHERE ($1 IS NULL OR b.task_type = $1)
          AND ($2 IS NULL OR b.view_def_id = $2)
        ORDER BY b.started_at DESC LIMIT $3 OFFSET $4
        """,
        task_type, view_def_id, limit, offset,
    )


async def count_batches(db, *, task_type=None, view_def_id=None):
    """分页总数：改前列表只有 LIMIT 无 OFFSET，前端翻不了页也不知道自己截断了（DF-025）。"""
    row = await db.fetchrow(
        """
        SELECT COUNT(*) AS total
        FROM datafront.df_batch
        WHERE ($1 IS NULL OR task_type = $1)
          AND ($2 IS NULL OR view_def_id = $2)
        """,
        task_type, view_def_id,
    )
    return int(row["total"]) if row else 0


async def mark_zombie_batches(db):
    """启动回收：把上一进程遗留的 running/queued 批次判为 failed（DF-031）。

    只动本服务写的 sync/import 批次——消费批次由其它服务执行，它们的 running
    是别的进程现场，这里不能替人收尾。
    """
    return await db.execute(
        """
        UPDATE datafront.df_batch
        SET finished_at=now(), status='failed',
            error_summary=COALESCE(NULLIF(error_summary, ''),
                                   '服务重启时仍处于执行中，判为中断（未回写收尾）')
        WHERE status IN ('running', 'queued') AND task_type IN ('sync', 'import')
        """
    )


async def batch_stats(db):
    """监控看板：今日/近7日两类任务汇总。"""
    return await db.fetchrow(
        """
        SELECT
          COALESCE(SUM(CASE WHEN DATE(started_at) = CURDATE() THEN 1 ELSE 0 END), 0) AS today_total,
          COALESCE(SUM(CASE WHEN DATE(started_at) = CURDATE() AND status = 'failed'
                            THEN 1 ELSE 0 END), 0) AS today_failed,
          COALESCE(SUM(CASE WHEN started_at >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)
                            THEN 1 ELSE 0 END), 0) AS week_total,
          COALESCE(SUM(CASE WHEN started_at >= DATE_SUB(CURDATE(), INTERVAL 7 DAY) AND status = 'failed'
                            THEN 1 ELSE 0 END), 0) AS week_failed
        FROM datafront.df_batch
        """
    )


async def add_check_result(db, *, batch_id, check_type, passed,
                           expect_value, actual_value, diff_detail_json):
    """按 (batch_id, check_type) 幂等写入（DF-018，唯一键由 V5 建立）。

    改前每次 POST /batches/{id}/check 都 INSERT 一行，点三下就有三份对账结果，
    前端把同一检查项渲染成三行且新旧结论并存，看不出哪个作数。
    """
    return await db.execute(
        """
        INSERT INTO datafront.df_check_result
            (batch_id, check_type, passed, expect_value, actual_value, diff_detail_json)
        VALUES ($1,$2,$3,$4,$5,$6)
        ON DUPLICATE KEY UPDATE
            passed=VALUES(passed), expect_value=VALUES(expect_value),
            actual_value=VALUES(actual_value), diff_detail_json=VALUES(diff_detail_json)
        """,
        batch_id, check_type, passed, expect_value, actual_value, diff_detail_json,
    )

