#!/usr/bin/env python3
"""重跑全部 MySQL 迁移脚本生成（ddl_convert + gen_triggers），一条命令看结果。

PG 原稿目录约定：archive/migration_pg（服务 db/migration 放生成出来的 MySQL 脚本；PG 稿已于 2026-09-23 从各服务目录归档至此）。
用法：
    python tools/mysql-migration/regen.py                 # 6 个服务全跑，产物落 db/migration
    python tools/mysql-migration/regen.py --services quota,bern-drg
    python tools/mysql-migration/regen.py --stage         # 只写到 tools/mysql-migration/out 供复核
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SERVICES = ["uaca-pre", "administration", "quota", "bern-drg", "data-front", "cooperation-main"]


def run(args: list[str]) -> int:
    p = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8")
    out = (p.stdout or "") + (p.stderr or "")
    for line in out.splitlines():
        if line.startswith(("输入语句", "输出", "note=", "  ERROR", "  NOTE")):
            print("   ", line)
    return p.returncode


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--services", default=",".join(SERVICES))
    ap.add_argument("--stage", action="store_true", help="只生成到 tools/mysql-migration/out，不落服务目录")
    a = ap.parse_args()
    bad = 0
    for svc in [s.strip() for s in a.services.split(",") if s.strip()]:
        pg_dir = HERE / "archive" / "migration_pg" / svc
        if not pg_dir.is_dir():
            print(f"== {svc}: 无 {pg_dir}，跳过")
            continue
        manual = HERE / "manual" / f"{svc}.manual.sql"
        out_dir = HERE / "out" / svc if a.stage \
            else ROOT / "services" / svc / "backend" / "db" / "migration"
        out_dir.mkdir(parents=True, exist_ok=True)
        print(f"== {svc}（{pg_dir.name} -> {out_dir}）")
        cmd = [str(HERE / "ddl_convert.py")] + [str(f) for f in sorted(pg_dir.glob("*.sql"))] \
            + ["--out", str(out_dir), "--strict"]
        if manual.exists():
            cmd += ["--manual", str(manual)]
        bad |= run(cmd) != 0
        bad |= run([str(HERE / "gen_triggers.py"), str(pg_dir),
                    "--out", str(out_dir / "V2__mysql_routines.sql")]) != 0
    print("全部通过" if not bad else "有批次失败，见上方 ERROR/NOTE")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
