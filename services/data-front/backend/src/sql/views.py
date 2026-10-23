"""df_view_def / df_field_map / df_watermark 表 SQL。"""
from __future__ import annotations


async def list_views(db, status=None):
    return await db.fetch(
        """
        SELECT v.id, v.view_code, v.view_name, v.category, v.sync_mode,
               v.uniq_field, v.relation_field, v.watermark_field,
               v.target_table, v.status, v.doc_ref, v.remark,
               c.conn_name AS source_conn_name,
               (SELECT count(*) FROM datafront.df_field_map m WHERE m.view_def_id = v.id) AS field_count,
               w.watermark_value, w.watermark_at
        FROM datafront.df_view_def v
        LEFT JOIN datafront.df_connection c ON c.id = v.source_conn_id
        LEFT JOIN datafront.df_watermark w ON w.view_def_id = v.id
        WHERE ($1 IS NULL OR v.status = $1)
        ORDER BY v.id
        """,
        status,
    )


async def get_view(db, view_id: int):
    return await db.fetchrow(
        """
        SELECT v.id, v.view_code, v.view_name, v.source_conn_id, v.source_object,
               v.category, v.sync_mode, v.uniq_field, v.relation_field,
               v.watermark_field, v.target_table, v.status, v.doc_ref, v.remark
        FROM datafront.df_view_def v WHERE v.id = $1
        """,
        view_id,
    )


# 可更新列（固定名单，标识符来自代码而非入参，拼接安全）
_VIEW_UPDATABLE = ("source_conn_id", "source_object", "sync_mode", "uniq_field",
                   "relation_field", "watermark_field", "status", "remark")


async def update_view(db, *, view_id, **changes):
    """只 SET 显式给出的列（DF-004）。

    改前无条件全列 SET，未提交的字段一律回落到 `""`/`incremental`/`draft`，
    于是界面上"只改备注"的一次 PUT 就把水位字段和状态机一起抹掉了。
    """
    cols = [c for c in _VIEW_UPDATABLE if c in changes]
    if not cols:
        return "UPDATE 0"
    sets = ", ".join(f"{c}=${i + 2}" for i, c in enumerate(cols))
    return await db.execute(
        f"UPDATE datafront.df_view_def SET {sets}, updated_at=now() WHERE id=$1",
        view_id, *[changes[c] for c in cols],
    )


# ---------- df_field_map ----------

async def list_field_maps(db, view_def_id: int):
    return await db.fetch(
        """
        SELECT id, seq, source_field, source_type_raw, target_column, target_type,
               transform_type, value_map_id, required_yn, pk_yn, remark
        FROM datafront.df_field_map WHERE view_def_id=$1 ORDER BY seq, id
        """,
        view_def_id,
    )


async def replace_field_maps(db, *, view_def_id, rows):
    """整体替换映射（事务由调用方控制）。rows: [(seq, source_field, source_type_raw,
    target_column, target_type, transform_type, required_yn, pk_yn, remark)]"""
    await db.execute("DELETE FROM datafront.df_field_map WHERE view_def_id=$1", view_def_id)
    for r in rows:
        await db.execute(
            """
            INSERT INTO datafront.df_field_map
                (view_def_id, seq, source_field, source_type_raw, target_column,
                 target_type, transform_type, required_yn, pk_yn, remark)
            VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
            """,
            view_def_id, *r,
        )


async def table_columns(db, table_name: str):
    """读 ods 目标表实际列（information_schema，校验映射合法性与生成 upsert）。

    一并返回 data_type：写值口径以真实列类型为准（DF-017），
    `df_field_map.target_type` 只作兜底——它是同名直通时从源类型推导的副产品。
    """
    return await db.fetch(
        """
        SELECT column_name AS column_name, data_type AS data_type
        FROM information_schema.columns
        WHERE table_schema = DATABASE() AND table_name = $1
        ORDER BY ordinal_position
        """,
        table_name,
    )


# ---------- df_watermark ----------

async def get_watermark(db, view_def_id: int):
    return await db.fetchrow(
        "SELECT watermark_value, watermark_pk, watermark_at, last_batch_id "
        "FROM datafront.df_watermark WHERE view_def_id=$1",
        view_def_id,
    )


async def set_watermark(db, *, view_def_id, value, batch_id, pk=None):
    """推进复合游标 (水位, 唯一键)（DF-002）。

    `watermark_pk` 是 tie-breaker：水位等值时靠它决定下一页起点，缺了它就只能
    用 `>` 严格大于，等值的剩余行永久漏拉。
    """
    return await db.execute(
        """
        INSERT INTO datafront.df_watermark (view_def_id, watermark_value, watermark_pk, watermark_at, last_batch_id)
        VALUES ($1, $2, $3, now(), $4)
        ON DUPLICATE KEY UPDATE
        watermark_value=VALUES(watermark_value), watermark_pk=VALUES(watermark_pk),
        watermark_at=now(), last_batch_id=VALUES(last_batch_id)
        """,
        view_def_id, value, pk, batch_id,
    )
