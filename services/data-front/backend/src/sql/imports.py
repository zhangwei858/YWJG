"""文件导入 SQL：df_import_file 登记与动态 upsert builder（S7 收敛自 api/v1/imports.py、engine/file_importer.py）。"""
from __future__ import annotations


async def list_import_files(db, view_def_id):
    return await db.fetch(
        """
        SELECT f.id, f.view_def_id, v.view_code, v.view_name, f.file_name,
               f.status, f.error_msg, f.batch_id, f.created_at
        FROM datafront.df_import_file f
        JOIN datafront.df_view_def v ON v.id = f.view_def_id
        WHERE ($1 IS NULL OR f.view_def_id = $1)
        ORDER BY f.id DESC LIMIT 200
        """,
        view_def_id,
    )


async def get_view_for_import(db, view_code):
    return await db.fetchrow(
        "SELECT id, view_code, view_name, sync_mode, uniq_field, target_table "
        "FROM datafront.df_view_def WHERE view_code=$1",
        view_code,
    )


async def get_import_file_by_hash(db, view_def_id, file_hash):
    return await db.fetchrow(
        "SELECT id, status FROM datafront.df_import_file WHERE view_def_id=$1 AND file_hash=$2",
        view_def_id, file_hash,
    )


async def insert_import_file(db, *, view_def_id, file_name, file_hash, uploader_id):
    return await db.insert(
        """
        INSERT INTO datafront.df_import_file (view_def_id, file_name, file_hash, uploader_id, status)
        VALUES ($1,$2,$3,$4,'parsing')
        """,
        view_def_id, file_name, file_hash, uploader_id,
    )


def build_upsert_sql(table: str, cols: list[str], uniq: str) -> str:
    """构造单行 upsert SQL（列名/表名/uniq 须由调用侧过 _safe 白名单后传入）。

    ods 表只有 (org_id, uniq_field) 一个唯一键，故不写冲突目标列的 ON DUPLICATE KEY 等价原行为。
    """
    ph = ", ".join(f"${i}" for i in range(1, len(cols) + 1))
    return (
        f"INSERT INTO datafront.{table} "
        f"({', '.join(f'`{c}`' for c in cols)}) VALUES ({ph}) "
        f"ON DUPLICATE KEY UPDATE "
        + ", ".join(f"`{c}`=VALUES(`{c}`)" for c in cols if c not in ("org_id", uniq))
    )


async def finish_import_file(db, *, import_id, status, batch_id, error_msg):
    return await db.execute(
        "UPDATE datafront.df_import_file SET status=$2, batch_id=$3, error_msg=$4 WHERE id=$1",
        import_id, status, batch_id, error_msg,
    )


async def reject_import_file(db, *, import_id, error_msg):
    return await db.execute(
        "UPDATE datafront.df_import_file SET status='rejected', error_msg=$2 WHERE id=$1",
        import_id, error_msg,
    )
