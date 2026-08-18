"""administration 消费跑批 SQL（读 datafront.ods_* → 写 admin 自己库表）。"""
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
        "SELECT watermark_value, rows_processed FROM admin.t_admin_consume_state "
        "WHERE task_code=$1",
        task_code,
    )


async def set_state(db, *, task_code, watermark, rows_total):
    await db.execute(
        """
        INSERT INTO admin.t_admin_consume_state (task_code, watermark_value, rows_processed)
        VALUES ($1, $2, $3)
        ON CONFLICT (task_code) DO UPDATE
        SET watermark_value=EXCLUDED.watermark_value, rows_processed=EXCLUDED.rows_processed,
            updated_at=now()
        """,
        task_code, watermark, rows_total,
    )


# ---------- 业务跑批：admin_dict_batch（ods_dict_physician → t_admin_physician） ----------


async def fetch_new_physicians(db, watermark: str | None, limit: int = 1000):
    """增量取医师字典（水位=上次处理的最大 synced_at 文本）。"""
    return await db.fetch(
        """
        SELECT _id, synced_at::text AS synced_text, ysmc, ysdm, ys_ksmc, ys_ksdm,
               yscode, zc, zyzs, zylb, zyfw, zyzsyxq, zzzt
        FROM datafront.ods_dict_physician
        WHERE org_id=1 AND is_revoked=0 AND synced_at > $1::timestamptz
        ORDER BY _id LIMIT $2
        """,
        watermark, limit,
    )


async def upsert_physician(db, *, ysmc, ysdm, ys_ksmc, ys_ksdm, yscode,
                           zc, zyzs, zylb, zyfw, zzzt) -> None:
    """upsert 医师档案（physician_code=ysdm 幂等）。

    说明：DICT_USER 无性别/出生/入职日期源字段，gender 以 0（未知）、
    hire_date 以导入日填充（ON CONFLICT 不覆盖已有 hire_date）。
    """
    await db.execute(
        """
        INSERT INTO admin.t_admin_physician
            (physician_code, practitioner_no, name, gender, hire_date,
             title_name, practice_scope, status, created_by, org_id)
        VALUES ($1, COALESCE(NULLIF($3,''), $1), $2, 0, current_date,
                $4, $5,
                CASE WHEN $6 IN ('0','离职','否') THEN 0 ELSE 1 END,
                0, 1)
        ON CONFLICT (physician_code) DO UPDATE
        SET name=EXCLUDED.name, practitioner_no=EXCLUDED.practitioner_no,
            title_name=EXCLUDED.title_name, practice_scope=EXCLUDED.practice_scope,
            status=EXCLUDED.status, updated_at=now()
        """,
        ysdm, ysmc, yscode, zc, zyfw, zzzt or "",
    )


# ---------- 业务跑批：admin_med_batch（ods_order 月度医嘱量 → t_admin_drug_usage） ----------


async def delete_monthly_orders(db) -> None:
    """幂等前置：清掉待重算月份的旧统计（department_id=0 哨兵=全院口径）。"""
    await db.execute(
        """
        DELETE FROM admin.t_admin_drug_usage d
        WHERE d.department_id=0 AND d.drug_category='全院医嘱'
          AND d.record_month IN (
            SELECT DISTINCT to_char(yzkjsj, 'YYYY-MM') FROM datafront.ods_order
            WHERE org_id=1 AND is_revoked=0 AND yzkjsj IS NOT NULL
          )
        """
    )


async def insert_monthly_orders(db) -> int:
    return await db.execute(
        """
        INSERT INTO admin.t_admin_drug_usage
            (department_id, drug_category, audit_count, record_month, created_by, org_id)
        SELECT 0, '全院医嘱', count(*), to_char(yzkjsj, 'YYYY-MM'), 0, 1
        FROM datafront.ods_order
        WHERE org_id=1 AND is_revoked=0 AND yzkjsj IS NOT NULL
        GROUP BY to_char(yzkjsj, 'YYYY-MM')
        """
    )
