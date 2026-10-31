"""同步执行器动态 SQL builder（S7 收敛自 engine/sync_runner.py）。

builder 只做字符串拼接：表名/列名必须由调用侧过 `_pg_safe` 白名单校验后传入
（白名单校验与 SyncError 异常语义留在 engine 层，sql/ 不反向依赖 engine，避免循环导入）。
值全部走 $n 占位符，由 ywjg_common.sqlbind 渲染成字面量后发送。
"""
from __future__ import annotations


def bt(col: str) -> str:
    """反引号包裹目标列/表名（标识符过白名单后由调用侧拼接）。"""
    return f"`{col}`"


def multi_upsert_sql(table: str, cols: list[str], n_rows: int) -> str:
    """多值 INSERT ... ON DUPLICATE KEY UPDATE（DF-032：逐条往返 → 一条语句写一批）。

    冲突更新列不排除唯一键成员：命中 ON DUPLICATE 的行，其键列取值与既有行必然相等，
    `键=键` 是空操作；把"哪个列是键"从写入路径里彻底拿掉，就不再需要
    把配置里的**源端** uniq_field 当目标列用（DF-001 的大小写错配根因）。

    行值引用用 MySQL 8.0.19+ 的 `AS ywjg_new` 别名形态，不用已废弃的 `VALUES(col)`
    （后者每次跑批都刷一条 deprecation warning，且官方声明后续版本会移除）。
    """
    width = len(cols)
    groups = []
    for k in range(n_rows):
        groups.append("(" + ", ".join(f"${i}" for i in range(k * width + 1, (k + 1) * width + 1)) + ")")
    update_cols = [c for c in cols if c != "org_id"]
    return (
        f"INSERT INTO datafront.{table} ({', '.join(bt(c) for c in cols)}) "
        f"VALUES {', '.join(groups)} AS ywjg_new "
        "ON DUPLICATE KEY UPDATE "
        + ", ".join(f"{bt(c)}=ywjg_new.{bt(c)}" for c in update_cols)
    )


def insert_plain_sql(table: str, cols: list[str], n_rows: int) -> str:
    """多值纯 INSERT（整组刷新"先删后插"路径用，幂等由删除保证）。"""
    groups = []
    width = len(cols)
    for k in range(n_rows):
        groups.append("(" + ", ".join(f"${i}" for i in range(k * width + 1, (k + 1) * width + 1)) + ")")
    return (f"INSERT INTO datafront.{table} ({', '.join(bt(c) for c in cols)}) "
            f"VALUES {', '.join(groups)}")


def revoke_absent_sql(table: str) -> str:
    """DF-006：full 模式本轮未出现的行标记 is_revoked=1。

    只圈定同一 source_system 写入的行，别的视图写同一张表不受牵连；
    用影子标记而不是物理删除，历史批次仍可追溯，下游按 is_revoked=0 过滤。
    """
    return (f"UPDATE datafront.{bt(table)} SET is_revoked=1 "
            "WHERE org_id=1 AND source_system=$1 AND sync_batch_id<>$2 AND is_revoked=0")


def group_relations_sql(rel_col: str, chunk: int) -> str:
    """整组刷新圈组：当日已同步病案的 distinct 关联值清单（DF-026：带排序的 keyset 流式圈选）。

    rel_col 由调用侧经 bt() 包裹后传入。
    """
    return (f"SELECT DISTINCT {rel_col} AS rel FROM datafront.ods_ba "
            "WHERE DATE(synced_at) = CURDATE() "
            f"AND {rel_col} IS NOT NULL "
            f"AND ({rel_col} > $1 OR $1 IS NULL) "
            f"ORDER BY rel LIMIT {chunk}")


def delete_group_details_sql(table: str, rel_col: str, count: int) -> str:
    """整组替换删除：org_id=1 + 关系列 IN ($1..$n)。rel_col 为未包裹的裸列名。"""
    ph = ", ".join(f"${i}" for i in range(1, count + 1))
    return (f"DELETE FROM datafront.{bt(table)} "
            f"WHERE org_id=1 AND {bt(rel_col)} IN ({ph})")
