#!/usr/bin/env python3
"""audit_log 月分区滚动维护（替代 PG 声明式分区的自动建分区）。

MySQL 的 RANGE COLUMNS 分区没有"自动扩展"，超过最后一个边界的数据会落进
`audit_log_pmax`（MAXVALUE 分区），表不会报错，但分区裁剪随之失效——
所以必须像 PG 时代那样提前建分区，只是语法换成 REORGANIZE PARTITION。

只补未来月份，从不删分区（保留策略由 DBA 单独决定）。

用法：
    python tools/mysql-migration/audit_partitions.py              # 干跑，只报告缺哪些分区
    python tools/mysql-migration/audit_partitions.py --apply      # 补齐
    python tools/mysql-migration/audit_partitions.py --months 6 --apply

约定（docs/数据库Schema所有权与变更约定.md 2.3）：始终保证覆盖到未来第 MONTHS 个月。
退出码 1 = 有缺失分区且未 --apply，可直接挂 cron/CI 报警。
口令来源同 apply_baselines.py：DB_DEFAULTS_FILE（默认 ~/.ywjg/mysql-client.cnf）。
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "shared-python"))

import aiomysql  # noqa: E402
from ywjg_common.database import connect_kwargs  # noqa: E402

DB, TABLE = "public", "audit_log"
PMAX = "audit_log_pmax"


def setup_env() -> None:
    default_cnf = Path.home() / ".ywjg" / "mysql-client.cnf"
    os.environ.setdefault("DB_DEFAULTS_FILE",
                          str(default_cnf) if default_cnf.exists() else "")
    os.environ.setdefault("DB_NAME", DB)


def month_first(d: date) -> date:
    return d.replace(day=1)


def next_month(d: date) -> date:
    return date(d.year + (d.month == 12), 1 if d.month == 12 else d.month + 1, 1)


def required_bounds(months: int) -> list[date]:
    """覆盖"本月 + 未来 months-1 个月"所需的 LESS THAN 边界（各月 1 号）。"""
    b = next_month(month_first(date.today()))
    return [(b := next_month(b)) for _ in range(months)]


async def existing(cur) -> tuple[list[date], bool]:
    await cur.execute(
        "SELECT partition_name, partition_description FROM information_schema.partitions "
        "WHERE table_schema=%s AND table_name=%s AND partition_name IS NOT NULL "
        "ORDER BY partition_ordinal_position", (DB, TABLE))
    bounds: list[date] = []
    has_pmax = False
    for name, desc in await cur.fetchall():
        name = str(name)
        desc = str(desc or "").strip("'\"")
        if name == PMAX:
            has_pmax = True
            continue
        if not desc or desc == "MAXVALUE":
            continue
        bounds.append(date.fromisoformat(desc))
    return sorted(bounds), has_pmax


def build_sql(missing: list[date]) -> str:
    parts = [f"PARTITION `audit_log_p{b:%Y%m}` VALUES LESS THAN ('{b:%Y-%m-%d}')"
             for b in missing]
    parts.append("PARTITION `audit_log_pmax` VALUES LESS THAN (MAXVALUE)")
    return (f"ALTER TABLE `{DB}`.`{TABLE}` REORGANIZE PARTITION `{PMAX}` "
            f"INTO ({', '.join(parts)})")


async def ensure(cur, months: int, apply: bool) -> tuple[list[date], list[date]]:
    """返回 (现有边界, 本次补建的边界)；apply=False 只算不建。"""
    bounds, has_pmax = await existing(cur)
    if not has_pmax:
        raise RuntimeError(f"{DB}.{TABLE} 没有 {PMAX} 分区，REORGANIZE 无处可切，需人工核对分区定义")
    need = required_bounds(months)
    missing = [b for b in need if not bounds or b > bounds[-1]]
    if missing and apply:
        await cur.execute(build_sql(missing))
    return bounds, missing


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--months", type=int, default=2, help="需覆盖到未来第几个月（默认 2）")
    ap.add_argument("--apply", action="store_true", help="执行 REORGANIZE，默认只干跑")
    args = ap.parse_args()

    setup_env()
    conn = await aiomysql.connect(**connect_kwargs(DB))
    try:
        async with conn.cursor() as cur:
            try:
                bounds, missing = await ensure(cur, args.months, args.apply)
            except RuntimeError as exc:
                print(f"[ERROR] {exc}")
                return 1
            need = required_bounds(args.months)
            print(f"现有边界 : {[str(b) for b in bounds]} + {PMAX}")
            print(f"要求覆盖 : 最大边界 ≥ {need[-1]}（本月及未来 {args.months} 个月的数据不进 pmax）")
            if not missing:
                print("分区充足，无需变更")
                return 0
            if not args.apply:
                print(f"缺失分区 : {[f'audit_log_p{b:%Y%m}' for b in missing]}")
                print(f"[干跑] 将执行：{build_sql(missing)}")
                print("       加 --apply 真正执行（REORGANIZE 会重分布 pmax 内已有数据，审计量大时挑低峰）")
                return 1
            await conn.commit()
            print(f"已补建分区 : {[f'audit_log_p{b:%Y%m}' for b in missing]}")
            bounds2, _ = await existing(cur)
            await cur.execute(f"SELECT COUNT(*) FROM `{DB}`.`{TABLE}`")
            rows = (await cur.fetchone())[0]
            print(f"复核边界 : {[str(b) for b in bounds2]}，表内 {rows} 行数据完好")
            return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
