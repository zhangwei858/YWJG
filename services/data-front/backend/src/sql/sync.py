"""同步执行器动态 SQL builder（S7 收敛自 engine/sync_runner.py）。

builder 只做字符串拼接：表名/列名必须由调用侧过 _pg_safe 白名单校验后传入；
白名单校验与 SyncError 异常语义留在 engine 层（sql/ 不反向依赖 engine，避免循环导入）。
值全部走 $n 占位符，由 ywjg_common.sqlbind 渲染。
"""
from __future__ import annotations


def build_upsert_sql(table: str, cols: list[str], uniq: str) -> str:
    """ON DUPLICATE KEY 幂等 upsert。org_id 与 uniq 列不写冲突更新（等价原 PG 语义）。"""
    val_idx = [f"${i}" for i in range(1, len(cols) + 1)]
    return (
        f"INSERT INTO datafront.{table} ({', '.join(f'`{c}`' for c in cols)}) "
        f"VALUES ({', '.join(val_idx)}) "
        f"ON DUPLICATE KEY UPDATE "
        + ", ".join(f"`{c}`=VALUES(`{c}`)" for c in cols if c not in ("org_id", uniq))
    )


def build_distinct_relations_sql(rel: str) -> str:
    """整组刷新圈组：当日已同步病案的 distinct 关联值清单。"""
    return f"""
        SELECT DISTINCT `{rel}` FROM datafront.ods_ba
        WHERE DATE(synced_at) = CURDATE() AND `{rel}` IS NOT NULL
        LIMIT 5000
        """


def build_delete_by_relations_sql(table: str, rel: str, count: int) -> str:
    """整组替换删除：org_id=1 + rel IN ($1..$n)。"""
    ph = ", ".join(f"${j}" for j in range(1, count + 1))
    return f"DELETE FROM datafront.{table} WHERE org_id=1 AND `{rel}` IN ({ph})"


def build_insert_plain_sql(table: str, cols: list[str]) -> str:
    """整组刷新分批 executemany 的纯 INSERT（先删后插，幂等由删除保证）。"""
    return (
        f"INSERT INTO datafront.{table} "
        f"({', '.join(f'`{c}`' for c in cols)}) "
        f"VALUES ({', '.join(f'${j}' for j in range(1, len(cols) + 1))})"
    )
