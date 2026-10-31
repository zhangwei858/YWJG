"""文件导入 SQL：df_import_file 登记行复用/新建/回执（S7 收敛自 engine/file_importer.py）。

幂等口径（DF-015）：只把 `status='imported'` 当既成事实拒绝，被拒的同哈希文件
复用原记录重跑；并发撞 `UNIQUE(view_def_id,file_hash)` 由调用方转 409。
"""
from __future__ import annotations


async def get_import_file_by_hash(db, view_def_id, file_hash):
    return await db.fetchrow(
        "SELECT id, status, batch_id FROM datafront.df_import_file"
        " WHERE view_def_id=$1 AND file_hash=$2",
        view_def_id, file_hash,
    )


async def reset_import_file(db, import_id: int, filename: str):
    """被拒/中断记录重跑：复用原行，状态打回 parsing（DF-015）。"""
    return await db.execute(
        "UPDATE datafront.df_import_file "
        "SET file_name=$2, status='parsing', error_msg=NULL, batch_id=NULL WHERE id=$1",
        import_id, filename,
    )


async def insert_import_file(db, view_def_id, file_name, file_hash, uploader_id):
    return await db.insert(
        """
            INSERT INTO datafront.df_import_file (view_def_id, file_name, file_hash, uploader_id, status)
            VALUES ($1,$2,$3,$4,'parsing')
            """,
        view_def_id, file_name, file_hash, uploader_id,
    )


async def finish_import_file(db, import_id: int, batch_id: int):
    return await db.execute(
        "UPDATE datafront.df_import_file SET status='imported', batch_id=$2, error_msg=NULL WHERE id=$1",
        import_id, batch_id,
    )


async def reject_import_file(db, import_id: int, batch_id: int, error_msg: str):
    """整批拒绝回执：失败路径同样回填 batch_id（DF-022）。"""
    return await db.execute(
        "UPDATE datafront.df_import_file SET status='rejected', batch_id=$2, error_msg=$3 WHERE id=$1",
        import_id, batch_id, error_msg,
    )
