#!/usr/bin/env python3
"""audit_log 月分区滚动维护（替代 PG 声明式分区的自动建分区）。

MySQL 的 RANGE COLUMNS 分区没有"自动扩展"，超过最后一个边界的数据会落进
`audit_log_pmax`（MAXVALUE 分区），表不会报错，但分区裁剪随之失效——
所以必须像 PG 时代那样提前建分区，只是语法换成 REORGANIZE PARTITION。

覆盖判定按**逐月边界集合**做：本月起连续 N 个月，每个月都必须有一个
`VALUES LESS THAN ('YYYY-MM-01')` 分区。只看"最大边界"会漏掉中间洞
（例如已有 09-01 / 10-01 / 12-01 / 2027-01-01 时，11-01 缺失但最大边界够用）。
中间洞同样用 REORGANIZE 处理——切"边界大于缺失月份的第一个现有分区"，
不能只切 pmax。

分区命名约定：`audit_log_p<边界年月>`（边界写 2026-11-01 → 名字 p202611）。
V1 基线里的 p202608(→'2026-09-01') / p202609(→'2026-10-01') 是旧的手写命名，
脚本会对名字与边界不一致的分区打 WARNING，但只按边界集合判定覆盖。

只补分区，从不删分区（保留策略由 DBA 单独决定）。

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
    """本月起连续 months 个月所需的 LESS THAN 边界（每月 1 号）。

    例：今天 2026-10-24、months=2 → ['2026-11-01', '2026-12-01']，
    即本月(10 月)与下月(11 月)各有一个专属分区。
    """
    out: list[date] = []
    b = month_first(date.today())
    for _ in range(max(months, 1)):
        b = next_month(b)
        out.append(b)
    return out


def partition_name(bound: date) -> str:
    return f"audit_log_p{bound:%Y%m}"


async def existing(cur) -> tuple[list[tuple[str, date]], bool]:
    """按序号返回 [(分区名, LESS THAN 边界), ...] 与是否含 pmax。"""
    await cur.execute(
        "SELECT partition_name, partition_description FROM information_schema.partitions "
        "WHERE table_schema=%s AND table_name=%s AND partition_name IS NOT NULL "
        "ORDER BY partition_ordinal_position", (DB, TABLE))
    parts: list[tuple[str, date]] = []
    has_pmax = False
    for name, desc in await cur.fetchall():
        name = str(name)
        desc = str(desc or "").strip("'\"")
        if name == PMAX:
            has_pmax = True
            continue
        if not desc or desc == "MAXVALUE":
            continue
        parts.append((name, date.fromisoformat(desc)))
    parts.sort(key=lambda p: p[1])
    bounds = [b for _, b in parts]
    if len(set(bounds)) != len(bounds):
        raise RuntimeError(f"{DB}.{TABLE} 存在重复 LESS THAN 边界：{bounds}")
    return parts, has_pmax


def name_warnings(parts: list[tuple[str, date]]) -> list[str]:
    """分区名与边界月份不一致时给出提示（旧命名不影响覆盖判定）。"""
    return [f"{name} 的边界是 {bound}（按约定应命名 {partition_name(bound)}）"
            for name, bound in parts if name != partition_name(bound)]


def plan_splits(parts: list[tuple[str, date]], missing: list[date]) -> list[str]:
    """为每个缺失边界切"边界大于它的第一个现有分区"，返回 ALTER 语句列表。

    一次 REORGANIZE 只能切一个分区；同一宿主分区的多个缺失边界合并成一条。
    """
    if not missing:
        return []
    groups: list[tuple[str, list[date]]] = []
    for b in sorted(missing):
        host = next((name for name, hb in parts if hb > b), PMAX)
        if groups and groups[-1][0] == host:
            groups[-1][1].append(b)
        else:
            groups.append((host, [b]))

    stmts: list[str] = []
    for host, bounds in groups:
        host_bound = next((hb for name, hb in parts if name == host), None)
        parts_sql = [f"PARTITION `{partition_name(b)}` VALUES LESS THAN ('{b:%Y-%m-%d}')"
                     for b in bounds]
        if host == PMAX:
            parts_sql.append(f"PARTITION `{PMAX}` VALUES LESS THAN (MAXVALUE)")
        else:
            parts_sql.append(
                f"PARTITION `{host}` VALUES LESS THAN ('{host_bound:%Y-%m-%d}')")
        stmts.append(f"ALTER TABLE `{DB}`.`{TABLE}` REORGANIZE PARTITION `{host}` "
                     f"INTO ({', '.join(parts_sql)})")
    return stmts


async def pmax_rows(cur) -> int:
    await cur.execute(f"SELECT COUNT(*) FROM `{DB}`.`{TABLE}` PARTITION (`{PMAX}`)")
    return int((await cur.fetchone())[0])


async def ensure(cur, months: int, apply: bool) -> tuple[list[tuple[str, date]], list[date]]:
    """返回 (现有分区, 本次补建/待补的边界)；apply=False 只算不建。"""
    parts, has_pmax = await existing(cur)
    if not has_pmax:
        raise RuntimeError(f"{DB}.{TABLE} 没有 {PMAX} 分区，REORGANIZE 无处可切，需人工核对分区定义")
    need = required_bounds(months)
    have = {b for _, b in parts}
    missing = [b for b in need if b not in have]
    if missing and apply:
        for stmt in plan_splits(parts, missing):
            await cur.execute(stmt)
    return parts, missing


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--months", type=int, default=2,
                    help="需覆盖的月份数（含本月，默认 2 = 本月 + 下月）")
    ap.add_argument("--apply", action="store_true", help="执行 REORGANIZE，默认只干跑")
    args = ap.parse_args()
    if args.months < 1:
        print("[ERROR] --months 必须 ≥ 1")
        return 2

    setup_env()
    conn = await aiomysql.connect(**connect_kwargs(DB))
    try:
        async with conn.cursor() as cur:
            try:
                parts, missing = await ensure(cur, args.months, args.apply)
                in_pmax = await pmax_rows(cur)
            except RuntimeError as exc:
                print(f"[ERROR] {exc}")
                return 1
            need = required_bounds(args.months)
            print(f"现有边界 : {[str(b) for _, b in parts]} + {PMAX}（pmax 内 {in_pmax} 行）")
            print(f"要求覆盖 : {[str(b) for b in need]}（每月一个 LESS THAN 边界，缺月即补）")
            for warn in name_warnings(parts):
                print(f"[WARN] {warn}")
            if not missing:
                print("分区充足，无需变更")
                return 0
            stmts = plan_splits(parts, missing)
            if not args.apply:
                print(f"缺失边界 : {[str(b) for b in missing]}")
                for stmt in stmts:
                    print(f"[干跑] 将执行：{stmt}")
                print("       加 --apply 真正执行（REORGANIZE 会重分布被切分区内已有数据，审计量大时挑低峰）")
                return 1
            await conn.commit()
            print(f"已补建分区 : {[partition_name(b) for b in missing]}")
            parts2, _ = await existing(cur)
            in_pmax2 = await pmax_rows(cur)
            await cur.execute(f"SELECT COUNT(*) FROM `{DB}`.`{TABLE}`")
            rows = int((await cur.fetchone())[0])
            print(f"复核边界 : {[str(b) for _, b in parts2]}，pmax 内 {in_pmax2} 行，表内共 {rows} 行")
            bounds2 = [b for _, b in parts2]
            still = [b for b in need if b not in set(bounds2)]
            if still:
                print(f"[ERROR] 补建后仍缺边界：{[str(b) for b in still]}")
                return 1
            return 0
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
