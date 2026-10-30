"""df_view_def / df_field_map / df_watermark 表 SQL。"""
from __future__ import annotations


async def list_views(db, status=None, *, offset=0, limit=500):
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
        LIMIT $2 OFFSET $3
        """,
        status, limit, offset,
    )


async def count_views(db, status=None):
    """列表总数（DF-025 同款契约：前端要能知道还有多少没看到）。"""
    row = await db.fetchrow(
        """
        SELECT COUNT(*) AS total
        FROM datafront.df_view_def v
        WHERE ($1 IS NULL OR v.status = $1)
        """,
        status,
    )
    return int(row["total"]) if row else 0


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


# PUT 局部更新允许的列（P2-1：白名单决定可 SET 集合，列名不进用户输入）
_VIEW_SET_COLUMNS = ("source_conn_id", "source_object", "sync_mode", "uniq_field",
                     "relation_field", "watermark_field", "status", "remark")


async def update_view_fields(db, *, view_id: int, fields: dict) -> str:
    """按传入字段局部更新 df_view_def（P2-1：修复 PUT 全量覆盖——漏传即清库）。

    fields 仅包含请求显式传入的字段（pydantic model_fields_set 过滤）：
    - 未传 → 不更新（保留库中原值）
    - 显式传 null → 清空（仅 uniq/relation/watermark/remark/source_conn_id 等可空列）
    列名走固定白名单拼接，值全部 $n 绑定。
    """
    keys = [k for k in _VIEW_SET_COLUMNS if k in fields]
    if not keys:
        return "UPDATE 0"
    sets = ", ".join(f"{k}=${i + 2}" for i, k in enumerate(keys))
    return await db.execute(
        f"UPDATE datafront.df_view_def SET {sets}, updated_at=now() WHERE id=$1",
        view_id, *(fields[k] for k in keys),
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


async def table_unique_key(db, table_name: str):
    """读目标表真实唯一键列（DF-033）。

    生成 DDL 时改前只按单一 uniq_field 拼 `UNIQUE KEY (org_id, x)`，而种子 ods 表
    的真实唯一键是复合的（如 ods_dip_case 为 org_id,bah,jzh）——草稿与库内口径不一致，
    照着改的迁移脚本会撞 1062 或建出更宽的唯一约束。表不存在时返回空列表。
    """
    return await db.fetch(
        """
        SELECT index_name AS index_name, column_name AS column_name,
               seq_in_index AS seq
        FROM information_schema.statistics
        WHERE table_schema = DATABASE() AND table_name = $1
          AND non_unique = 0 AND index_name <> 'PRIMARY'
        ORDER BY index_name, seq_in_index
        """,
        table_name,
    )


async def first_unique_key(db, table_name: str) -> list[str]:
    """目标表第一个唯一索引的列（按 seq_in_index 排序）；无唯一索引返回空列表。"""
    rows = await table_unique_key(db, table_name)
    if not rows:
        return []
    names = [r["index_name"] for r in rows]
    first = min(set(names), key=names.index)
    return [r["column_name"] for r in rows if r["index_name"] == first]


# ---------- df_ddl_history ----------

async def add_ddl_history(db, *, view_def_id, target_table, ddl_content, ddl_hash):
    """同内容重复生成不再登记（DF-033：改前点一次 generate-ddl 就多一行审计噪音）。

    唯一键 (view_def_id, ddl_hash) 由 V5 建立。返回 True=新登记，False=已存在。
    """
    status = await db.execute(
        """
        INSERT IGNORE INTO datafront.df_ddl_history
            (view_def_id, target_table, ddl_content, status, ddl_hash)
        VALUES ($1, $2, $3, 'generated', $4)
        """,
        view_def_id, target_table, ddl_content, ddl_hash,
    )
    tail = status.rsplit(" ", 1)[-1]
    return tail.isdigit() and int(tail) > 0


async def list_ddl_history(db, view_def_id: int, *, offset=0, limit=50):
    return await db.fetch(
        """
        SELECT id, view_def_id, target_table, ddl_hash, status, migration_file,
               applied_at, created_at, ddl_content
        FROM datafront.df_ddl_history WHERE view_def_id=$1
        ORDER BY id DESC LIMIT $2 OFFSET $3
        """,
        view_def_id, limit, offset,
    )


async def count_ddl_history(db, view_def_id: int) -> int:
    row = await db.fetchrow(
        "SELECT COUNT(*) AS n FROM datafront.df_ddl_history WHERE view_def_id=$1",
        view_def_id,
    )
    return int(row["n"]) if row else 0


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


# ---------- S7 收敛自 api/v1/views.py ----------

async def insert_ddl_history(db, *, view_id, target_table, ddl):
    return await db.execute(
        """
        INSERT INTO datafront.df_ddl_history (view_def_id, target_table, ddl_content, status)
        VALUES ($1, $2, $3, 'generated')
        """,
        view_id, target_table, ddl,
    )
