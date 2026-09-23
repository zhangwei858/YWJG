"""df_connection 表 SQL。"""
from __future__ import annotations


async def list_connections(db):
    return await db.fetch(
        """
        SELECT id, conn_name, db_type, host, port, service_name, username, status,
               last_test_at, last_test_ok, last_test_msg, created_at, updated_at
        FROM datafront.df_connection ORDER BY id
        """
    )


async def get_connection(db, conn_id: int):
    return await db.fetchrow(
        """
        SELECT id, conn_name, db_type, host, port, service_name, username,
               password_enc, status, last_test_at, last_test_ok, last_test_msg
        FROM datafront.df_connection WHERE id = $1
        """,
        conn_id,
    )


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
        WHERE id=$1
        """,
        conn_id, conn_name, db_type, host, port, service_name, username, password_enc, status,
    )


async def delete_connection(db, conn_id: int):
    return await db.execute(
        "DELETE FROM datafront.df_connection WHERE id=$1 "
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
