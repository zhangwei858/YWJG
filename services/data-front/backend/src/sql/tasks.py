"""df_sync_task / df_consume_task 两张任务表 SQL（跑批调度中心核心）。"""
from __future__ import annotations


# ---------- df_sync_task（同步任务：HIS→datafront，data-front 执行） ----------

async def list_sync_tasks(db):
    return await db.fetch(
        """
        SELECT t.id, t.task_code, t.view_def_id, t.cron_expr, t.enabled,
               t.batch_size, t.max_rows_per_run, t.overlap_policy, t.priority,
               t.next_run_at, t.last_run_at, t.last_status, t.last_message,
               v.view_code, v.view_name, v.sync_mode, v.target_table, v.status AS view_status
        FROM datafront.df_sync_task t
        JOIN datafront.df_view_def v ON v.id = t.view_def_id
        ORDER BY t.priority, t.id
        """
    )


async def get_sync_task(db, task_id: int):
    return await db.fetchrow(
        """
        SELECT t.*, v.view_code, v.source_conn_id, v.source_object, v.sync_mode,
               v.uniq_field, v.relation_field, v.watermark_field, v.target_table, v.status AS view_status
        FROM datafront.df_sync_task t
        JOIN datafront.df_view_def v ON v.id = t.view_def_id
        WHERE t.id = $1
        """,
        task_id,
    )


async def get_sync_task_by_code(db, task_code: str):
    return await db.fetchrow(
        """
        SELECT t.*, v.view_code, v.source_conn_id, v.source_object, v.sync_mode,
               v.uniq_field, v.relation_field, v.watermark_field, v.target_table, v.status AS view_status
        FROM datafront.df_sync_task t
        JOIN datafront.df_view_def v ON v.id = t.view_def_id
        WHERE t.task_code = $1
        """,
        task_code,
    )


async def update_sync_task(db, *, task_id, cron_expr, enabled, batch_size,
                           max_rows_per_run, overlap_policy, priority):
    return await db.execute(
        """
        UPDATE datafront.df_sync_task
        SET cron_expr=$2, enabled=$3, batch_size=$4, max_rows_per_run=$5,
            overlap_policy=$6, priority=$7, updated_at=now()
        WHERE id=$1
        """,
        task_id, cron_expr, enabled, batch_size, max_rows_per_run, overlap_policy, priority,
    )


async def touch_sync_task_status(db, *, task_id, status, message):
    return await db.execute(
        """
        UPDATE datafront.df_sync_task
        SET last_run_at=now(), last_status=$2, last_message=$3, updated_at=now()
        WHERE id=$1
        """,
        task_id, status, (message or "")[:500],
    )


async def set_next_run_at(db, *, task_id: int, next_run_at):
    """回填下次触发时间（调度器按 CronTrigger 计算；P2-2 修复 next_run_at 从不更新）。

    next_run_at: naive datetime（北京时间）或 None（cron 不可解析时清空）。
    """
    return await db.execute(
        "UPDATE datafront.df_sync_task SET next_run_at=$2, updated_at=now() WHERE id=$1",
        task_id, next_run_at,
    )


async def enabled_sync_tasks(db):
    return await db.fetch(
        """
        SELECT t.id, t.task_code, t.cron_expr, t.batch_size, t.max_rows_per_run,
               t.overlap_policy, t.priority
        FROM datafront.df_sync_task t WHERE t.enabled = 1
        ORDER BY t.priority, t.id
        """
    )


async def set_next_run_at(db, *, task_id, next_run_at):
    """回写调度器算出的下次触发时间（DF-031：该列改前只有 SELECT，永远为 null）。

    next_run_at 传 None 表示任务当前没有下次触发（cron 非法/已完成），如实清空。
    """
    return await db.execute(
        "UPDATE datafront.df_sync_task SET next_run_at=$2, updated_at=now() WHERE id=$1",
        task_id, next_run_at,
    )


# ---------- df_consume_task（消费任务：datafront→各服务，各服务自执行） ----------

async def list_consume_tasks(db, consumer_service: str | None = None):
    return await db.fetch(
        """
        SELECT id, task_code, consumer_service, task_name, cron_expr, enabled,
               depends_on_task_code, trigger_requested, next_run_at, last_run_at,
               last_status, last_message, rows_processed, duration_ms, version
        FROM datafront.df_consume_task
        WHERE ($1 IS NULL OR consumer_service = $1)
        ORDER BY consumer_service, id
        """,
        consumer_service,
    )


async def update_consume_task(db, *, task_id, cron_expr, enabled, depends_on_task_code):
    return await db.execute(
        """
        UPDATE datafront.df_consume_task
        SET cron_expr=$2, enabled=$3, depends_on_task_code=$4, updated_at=now()
        WHERE id=$1
        """,
        task_id, cron_expr, enabled, depends_on_task_code,
    )


async def request_consume_trigger(db, task_id: int):
    """界面手动触发：置 trigger_requested=1，各消费服务 30s 轮询该标志。"""
    return await db.execute(
        "UPDATE datafront.df_consume_task SET trigger_requested=1, updated_at=now() WHERE id=$1",
        task_id,
    )


# 消费服务侧（bern-drg/quota/administration 直接调用，白名单例外见 V1 头注释）
async def claim_triggered_tasks(db, consumer_service: str):
    """消费服务轮询：认领触发标志并清零（返回认领的任务）。

    MySQL 的 UPDATE 不回读被改行：同一事务内先 SELECT...FOR UPDATE SKIP LOCKED 锁定，再按 id 清零。
    """
    async with db.transaction() as conn:
        rows = await conn.fetch(
            """
            SELECT id, task_code, task_name, cron_expr, depends_on_task_code
            FROM datafront.df_consume_task
            WHERE consumer_service=$1 AND enabled=1 AND trigger_requested=1
            FOR UPDATE SKIP LOCKED
            """,
            consumer_service,
        )
        if rows:
            ids = [r["id"] for r in rows]
            ph = ", ".join(f"${i + 1}" for i in range(len(ids)))
            await conn.execute(
                f"UPDATE datafront.df_consume_task "
                f"SET trigger_requested=0, updated_at=now(), version=version+1 "
                f"WHERE id IN ({ph})",
                *ids,
            )
        return rows


async def report_consume_status(db, *, task_code: str, status, message,
                                rows_processed, duration_ms):
    """消费服务回写任务状态（乐观锁 version+1）。"""
    return await db.execute(
        """
        UPDATE datafront.df_consume_task
        SET last_run_at=now(), last_status=$2, last_message=$3,
            rows_processed=$4, duration_ms=$5, version=version+1, updated_at=now()
        WHERE task_code=$1
        """,
        task_code, status, (message or "")[:500], rows_processed, duration_ms,
    )
