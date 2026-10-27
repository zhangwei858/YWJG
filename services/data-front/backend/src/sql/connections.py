"""df_connection 表 SQL。"""
from __future__ import annotations


async def list_connections(db):
    return await db.fetch(
        """
        SELECT id, conn_name, db_type, host, port, service_name, username, status,
               last_test_at, last_test_ok, last_test_msg, created_at, updated_at
        FROM datafront.df_connection WHERE is_deleted = 0 ORDER BY id
        """
    )


async def get_connection(db, conn_id: int):
    return await db.fetchrow(
        """
        SELECT id, conn_name, db_type, host, port, service_name, username,
               password_enc, status, last_test_at, last_test_ok, last_test_msg
        FROM datafront.df_connection WHERE id = $1 AND is_deleted = 0
        """,
        conn_id,
    )


async def get_connection_by_name(db, conn_name: str):
    """同名预检：与 uk_conn_name_alive 同口径（只看活跃行，软删后同名可重建）。

    唯一键是绕过接口/并发写入的兜底，这里的预检负责给出可读的冲突提示。
    """
    return await db.fetchrow(
        """
        SELECT id, conn_name FROM datafront.df_connection
        WHERE conn_name = $1 AND is_deleted = 0
        """,
        conn_name,
    )


async def count_views_using(db, conn_id: int) -> int:
    """被多少视图引用：删除接口据此区分"不存在"与"不许删"（DF-030）。"""
    row = await db.fetchrow(
        "SELECT COUNT(*) AS n FROM datafront.df_view_def WHERE source_conn_id = $1",
        conn_id,
    )
    return int(row["n"]) if row else 0


async def create_connection(db, *, conn_name, db_type, host, port, service_name,
                            username, password_enc, created_by):
    new_id = await db.insert(
        """
        INSERT INTO datafront.df_connection
            (conn_name, db_type, host, port, service_name, username, password_enc, created_by)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
        """,
        conn_name, db_type, host, port, service_name, username, password_enc, created_by,
    )
    return {"id": new_id}


async def update_connection(db, *, conn_id, conn_name, db_type, host, port,
                            service_name, username, password_enc, status):
    return await db.execute(
        """
        UPDATE datafront.df_connection
        SET conn_name=$2, db_type=$3, host=$4, port=$5, service_name=$6,
            username=$7, password_enc=COALESCE($8, password_enc),
            status=$9, updated_at=now()
        WHERE id=$1 AND is_deleted = 0
        """,
        conn_id, conn_name, db_type, host, port, service_name, username, password_enc, status,
    )


async def delete_connection(db, conn_id: int):
    """软删（DF-030）：连接里存的是院内 HIS 地址与账号，物理删除后
    既无法追溯"当时连的是哪台库"，也让历史批次的 source_conn_id 悬空。
    仍拒绝删除被视图引用的连接（守卫条件保持原样）。
    """
    return await db.execute(
        "UPDATE datafront.df_connection "
        "SET is_deleted=1, deleted_at=UNIX_TIMESTAMP(NOW(3))*1000, updated_at=now() "
        "WHERE id=$1 AND is_deleted=0 "
        "AND NOT EXISTS (SELECT 1 FROM datafront.df_view_def v WHERE v.source_conn_id=$1)",
        conn_id,
    )


async def touch_test_result(db, conn_id: int, ok: bool, msg: str):
    return await db.execute(
        """
        UPDATE datafront.df_connection
        SET last_test_at=now(), last_test_ok=$2, last_test_msg=$3, updated_at=now()
        WHERE id=$1
        """,
        conn_id, 1 if ok else 0, msg[:500],
    )
