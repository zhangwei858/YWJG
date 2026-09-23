#!/usr/bin/env python3
"""本地/CI 侧执行迁移基线（YWJG MySQL 迁移 Phase 2/4 验证工具）。

走的是服务启动时同一套 ywjg_common.migration Runner，因此这里跑通就等于服务跑通。

用法：
    python tools/mysql-migration/apply_baselines.py                     # 全部服务
    python tools/mysql-migration/apply_baselines.py --services quota,bern-drg
    python tools/mysql-migration/apply_baselines.py --reset --yes       # 清空 5 个域库后重建

口令不写进仓库：设 DB_DEFAULTS_FILE 指向 mysql 客户端选项文件（[client] user/password），
未设时若 ~/.ywjg/mysql-client.cnf 存在则自动使用。
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "shared-python"))

SERVICES = ["uaca-pre", "administration", "quota", "bern-drg", "data-front", "cooperation-main"]
DOMAINS = ["public", "admin", "quota", "drg", "datafront"]


def setup_env() -> None:
    default_cnf = Path.home() / ".ywjg" / "mysql-client.cnf"
    os.environ.setdefault("DB_DEFAULTS_FILE",
                          str(default_cnf) if default_cnf.exists() else "")
    os.environ.setdefault("DB_NAME", "public")
    if os.environ["DB_DEFAULTS_FILE"]:
        print(f"账号来源：{os.environ['DB_DEFAULTS_FILE']}")
    import aiomysql  # noqa: F401  （仅确认可用，真正连接由 Runner 负责）


async def reset_dbs() -> None:
    import aiomysql
    from ywjg_common.database import connect_kwargs
    conn = await aiomysql.connect(**connect_kwargs())
    try:
        async with conn.cursor() as cur:
            for db in DOMAINS:                      # 只碰本项目自己的域库
                await cur.execute(f"DROP DATABASE IF EXISTS `{db}`")
                print(f"  已删除 {db}")
    finally:
        conn.close()


async def enable_trust_functions() -> None:
    """MySQL 8 默认禁止创建 MODIFIES SQL DATA 的函数（错误 1418），编号函数需要它。"""
    import aiomysql
    from ywjg_common.database import connect_kwargs
    conn = await aiomysql.connect(**connect_kwargs())
    try:
        async with conn.cursor() as cur:
            await cur.execute("SELECT @@GLOBAL.log_bin_trust_function_creators")
            row = await cur.fetchone()
            if int(list(row.values())[0] if isinstance(row, dict) else row[0]) == 1:
                return
            await cur.execute("SET GLOBAL log_bin_trust_function_creators = 1")
            print("  已置 log_bin_trust_function_creators=1（重启 MySQL 后需再置）")
    except Exception as e:                                  # 权限不足时只提示，不阻断
        print(f"  WARN 无法设置 log_bin_trust_function_creators：{e}")
    finally:
        conn.close()


async def report() -> None:
    import aiomysql
    from ywjg_common.database import connect_kwargs
    conn = await aiomysql.connect(**connect_kwargs())
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT table_schema, SUM(table_type='BASE TABLE'), SUM(table_type='VIEW'), "
                "COUNT(DISTINCT table_name) FROM information_schema.tables "
                f"WHERE table_schema IN ({','.join(repr(d) for d in DOMAINS)}) "
                "GROUP BY table_schema ORDER BY table_schema")
            print("  库            表数  视图")
            for r in await cur.fetchall():
                v = list(r.values()) if isinstance(r, dict) else list(r)
                print(f"  {v[0]:<12} {v[1]:>5} {v[2]:>5}")
            await cur.execute(
                "SELECT (SELECT COUNT(*) FROM information_schema.statistics "
                f" WHERE table_schema IN ({','.join(repr(d) for d in DOMAINS)}) AND index_name<>'PRIMARY'), "
                "(SELECT COUNT(*) FROM information_schema.triggers"
                f" WHERE trigger_schema IN ({','.join(repr(d) for d in DOMAINS)})), "
                "(SELECT COUNT(*) FROM information_schema.routines"
                f" WHERE routine_schema IN ({','.join(repr(d) for d in DOMAINS)}))")
            r = await cur.fetchone()
            v = list(r.values()) if isinstance(r, dict) else list(r)
            print(f"  索引 {v[0]} | 触发器 {v[1]} | 例程 {v[2]}")
    finally:
        conn.close()


async def apply(services: list[str], baseline: int | None) -> None:
    from ywjg_common import migration
    for svc in services:
        d = ROOT / "services" / svc / "backend" / "db" / "migration"
        applied = await migration.run(svc, d, baseline_version=baseline)
        print(f"  {svc:<18} 应用版本 {applied or '（无待执行）'}")


async def ensure_audit_partitions() -> None:
    """V1 基线里的月分区边界是写死的，落地后按当前日期补到未来 2 个月。

    MySQL 的 RANGE COLUMNS 分区不会自动扩展，缺分区时数据静默落进 pmax（不报错，
    只是分区裁剪失效），所以必须在安装环节补一次，之后交给 cron 滚动（见
    tools/mysql-migration/audit_partitions.py）。
    """
    import aiomysql
    from ywjg_common.database import connect_kwargs
    from audit_partitions import ensure
    conn = await aiomysql.connect(**connect_kwargs("public"))
    try:
        async with conn.cursor() as cur:
            _, missing = await ensure(cur, 2, True)
            if missing:
                await conn.commit()
                print("  audit_log 补建分区：" + ", ".join(f"{b:%Y-%m}" for b in missing))
            else:
                print("  audit_log 分区充足")
    except Exception as e:
        print(f"  WARN audit_log 分区补建失败：{e}")
    finally:
        conn.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--services", default=",".join(SERVICES))
    ap.add_argument("--reset", action="store_true", help="先删除 5 个域库再重建")
    ap.add_argument("--yes", action="store_true", help="确认 --reset 的删库动作")
    ap.add_argument("--baseline", type=int, default=None,
                    help="<= 该版本只登记不执行（已有环境首次接入）")
    a = ap.parse_args()
    setup_env()
    services = [s.strip() for s in a.services.split(",") if s.strip()]

    async def go() -> None:
        if a.reset:
            if not a.yes:
                raise SystemExit("--reset 会删除 5 个域库，需同时给 --yes")
            print("== 清空域库 ==")
            await reset_dbs()
        print("== 服务器前置 ==")
        await enable_trust_functions()
        print("== 执行迁移 ==")
        await apply(services, a.baseline)
        print("== 审计分区 ==")
        await ensure_audit_partitions()
        print("== 结果统计 ==")
        await report()

    asyncio.run(go())
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
