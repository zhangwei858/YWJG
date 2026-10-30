"""df_batch / df_check_result 表 SQL。"""
from __future__ import annotations


async def create_batch(db, *, task_type, task_id, view_def_id, trigger_type):
    new_id = await db.insert(
        """
        INSERT INTO datafront.df_batch (task_type, task_id, view_def_id, trigger_type)
        VALUES ($1, $2, $3, $4)
        """,
        task_type, task_id, view_def_id, trigger_type,
    )
    return {"id": new_id}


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
        WHERE ($1 IS NULL OR b.task_type = $1)
          AND ($2 IS NULL OR b.view_def_id = $2)
        ORDER BY b.started_at DESC LIMIT $3
        """,
        task_type, view_def_id, limit,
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
    return await db.execute(
        """
        INSERT INTO datafront.df_check_result
            (batch_id, check_type, passed, expect_value, actual_value, diff_detail_json)
        VALUES ($1,$2,$3,$4,$5,$6)
        """,
        batch_id, check_type, passed, expect_value, actual_value, diff_detail_json,
    )


# ---------------- S7 收敛自 api/v1/batches.py 与 checker/__init__.py ----------------

async def get_batch(db, batch_id):
    return await db.fetchrow("SELECT * FROM datafront.df_batch WHERE id=$1", batch_id)


async def get_view_def(db, view_def_id):
    return await db.fetchrow("SELECT * FROM datafront.df_view_def WHERE id=$1", view_def_id)


async def get_check_results(db, batch_id):
    return await db.fetch(
        "SELECT check_type, passed, expect_value, actual_value, diff_detail_json "
        "FROM datafront.df_check_result WHERE batch_id=$1 ORDER BY id",
        batch_id,
    )


async def get_batch_brief(db, batch_id):
    return await db.fetchrow(
        "SELECT id, task_type, task_id FROM datafront.df_batch WHERE id=$1", batch_id
    )


# 对账动态计数模板：{table}/{uniq} 由调用侧过 _pg_safe 白名单校验后 format 注入（模板不落白名单逻辑）
COUNT_TARGET_BY_BATCH = "SELECT count(*) FROM datafront.{table} WHERE sync_batch_id=$1"

COUNT_UNIQ_DUP = (
    "SELECT count(*) FROM (SELECT 1 FROM datafront.{table} "
    "WHERE org_id=1 GROUP BY {uniq} HAVING count(*)>1) d"
)

# 费用三方（每日首个成功批次后跑，容忍 1 元差）
FEE_THREE_WAY = """
        SELECT o.zfy AS ba_zfy,
               (SELECT SUM(d.je) FROM datafront.ods_fee_detail d
                 WHERE d.org_id = 1 AND d.relation_field = o.relation_field) AS detail_sum
        FROM datafront.ods_ba_index o
        WHERE o.org_id = 1 AND o.zfy IS NOT NULL AND o.relation_field IS NOT NULL
        ORDER BY o.synced_at DESC
        LIMIT 1
        """


async def fee_three_way(db):
    return await db.fetchrow(FEE_THREE_WAY)
