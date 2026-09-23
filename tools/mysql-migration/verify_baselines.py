#!/usr/bin/env python3
"""MySQL 基线落地自检（YWJG 迁移 Phase 2/4 深度测试）。

覆盖：结构完整性（主键/字符集/键上的大字段）、库表覆盖对账（PG 脚本清单 ↔ information_schema）、
视图可查询性、种子数据行数、审计触发器端到端（含 @app_* 上下文）、
编号函数与物化视图刷新过程、迁移历史幂等。

用法：
    python tools/mysql-migration/verify_baselines.py            # 全部检查
    python tools/mysql-migration/verify_baselines.py --only seeds,audit

口令来源同 apply_baselines.py：DB_DEFAULTS_FILE（默认 ~/.ywjg/mysql-client.cnf）。
"""
from __future__ import annotations

import argparse
import asyncio
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "shared-python"))

DOMAINS = ["public", "admin", "quota", "drg", "datafront"]
SERVICES = ["uaca-pre", "administration", "quota", "bern-drg", "data-front", "cooperation-main"]

# 基线脚本自带的种子（下限取 migration_pg 里实际写入的行数，回归时不得低于此值）
SEEDS = [
    ("public", "sys_permission", 6),        # uaca-pre V3 的 6 个 df:* 权限
    ("public", "sys_role", 1),              # uaca-pre V3 的 data_admin
    ("datafront", "df_view_def", 23),
    ("datafront", "df_sync_task", 23),
    ("datafront", "df_consume_task", 6),
    ("drg", "t_drg_hqms_single_disease", 10),
    ("drg", "t_drg_clinical_path_single_disease", 55),
]

# 库表覆盖对账：PG 脚本 CREATE TABLE 清单 ↔ MySQL information_schema
PG_TABLE_RE = re.compile(
    r"CREATE\s+(?:UNLOGGED\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([`\w\".]+)", re.I)
PG_PARTITION_RE = re.compile(r"^public\.audit_log_p\w+$")   # PG 声明式分区的子表
# MySQL 侧由工具/Runner 自建、PG 脚本里没有的表
MYSQL_ONLY = ({f"public.schema_migrations_{s.replace('-', '_')}" for s in SERVICES}
              | {"public.ywjg_sequence",           # PG SEQUENCE 的等价计数表
                 "public.mv_quality_trend_monthly"})  # 物化视图的等价真表


def setup_env() -> None:
    default_cnf = Path.home() / ".ywjg" / "mysql-client.cnf"
    os.environ.setdefault("DB_DEFAULTS_FILE",
                          str(default_cnf) if default_cnf.exists() else "")
    os.environ.setdefault("DB_NAME", "public")


class Checks:
    def __init__(self) -> None:
        self.failed: list[str] = []
        self.passed = 0

    def add(self, name: str, ok: bool, detail: str = "") -> None:
        if ok:
            self.passed += 1
            print(f"  PASS  {name}" + (f"：{detail}" if detail else ""))
        else:
            self.failed.append(name)
            print(f"  FAIL  {name}" + (f"：{detail}" if detail else ""))


async def fetch_all(cur, sql: str, args=None) -> list[tuple]:
    if args:
        await cur.execute(sql, args)
    else:
        await cur.execute(sql)        # 语句里有 LIKE '%...%'，无参时不能走 % 格式化
    return [tuple(r.values()) if isinstance(r, dict) else r for r in await cur.fetchall()]


async def check_structure(conn, ck: Checks) -> None:
    """表必须有主键（或唯一键）、必须是 utf8mb4、唯一键上不能出现无前缀的大字段。"""
    async with conn.cursor() as cur:
        dom = ",".join(f"'{d}'" for d in DOMAINS)
        rows = await fetch_all(cur,
            "SELECT t.table_schema, t.table_name FROM information_schema.tables t "
            f"WHERE t.table_schema IN ({dom}) AND t.table_type='BASE TABLE' "
            "AND NOT EXISTS (SELECT 1 FROM information_schema.table_constraints k "
            "  WHERE k.table_schema=t.table_schema AND k.table_name=t.table_name "
            "  AND k.constraint_type IN ('PRIMARY KEY','UNIQUE'))")
        ck.add("每表都有主键或唯一键", not rows,
               "缺键：" + ", ".join(f"{s}.{t}" for s, t in rows[:8]) if rows else "")

        rows = await fetch_all(cur,
            "SELECT table_schema, table_name, table_collation FROM information_schema.tables "
            f"WHERE table_schema IN ({dom}) AND table_type='BASE TABLE' "
            "AND table_collation NOT LIKE 'utf8mb4%'")
        ck.add("字符集统一 utf8mb4", not rows, f"异常：{rows[:5]}" if rows else "")

        rows = await fetch_all(cur,
            "SELECT s.table_schema, s.table_name, s.index_name, c.column_name, c.data_type "
            "FROM information_schema.statistics s "
            "JOIN information_schema.columns c ON c.table_schema=s.table_schema "
            "  AND c.table_name=s.table_name AND c.column_name=s.column_name "
            f"WHERE s.table_schema IN ({dom}) AND s.non_unique=0 AND s.index_name<>'PRIMARY' "
            "AND c.data_type IN ('text','tinytext','mediumtext','longtext','json',"
            "'blob','tinyblob','mediumblob','longblob') AND s.sub_part IS NULL")
        ck.add("唯一键上无整列大字段", not rows, f"违规：{rows[:5]}" if rows else "")

        n = (await fetch_all(cur,
            "SELECT COUNT(DISTINCT table_schema, table_name) FROM information_schema.tables "
            f"WHERE table_schema IN ({dom}) AND table_type='BASE TABLE'"))[0][0]
        ck.add("表数量符合预期", n >= 120, f"落地 {n} 张表")


async def check_coverage(conn, ck: Checks) -> None:
    """库表覆盖对账：PG 脚本里定义的每张表都必须在 MySQL 落地，且不得多出未登记的表。

    两个方向的差额都单独列出并各自白名单，避免"少建一张表"或"转换器多吐一张表"被
    总数掩盖（总数只能发现规模变化，发现不了具体是哪张）。
    """
    pg: set[str] = set()
    for f in sorted((ROOT / "tools" / "mysql-migration" / "archive" / "migration_pg").glob("*/*.sql")):
        for m in PG_TABLE_RE.finditer(f.read_text("utf-8", errors="ignore")):
            pg.add(m.group(1).replace("`", "").replace('"', "").lower())
    # PG 的 audit_log 是声明式分区表，分区子表在 MySQL 合成一张普通表（按月分区未启用）
    partitions = {t for t in pg if PG_PARTITION_RE.match(t)}
    expected = pg - partitions
    landed: set[str] = set()
    async with conn.cursor() as cur:
        dom = ",".join(f"'{d}'" for d in DOMAINS)
        for s, t in await fetch_all(cur,
                "SELECT table_schema, table_name FROM information_schema.tables "
                f"WHERE table_schema IN ({dom}) AND table_type='BASE TABLE'"):
            landed.add(f"{s}.{t}".lower())
    missing = sorted(expected - landed)
    # t_drg_cn_* 在 PG 时代由 quota 的 seed Python 自建、PG 脚本里没有定义，MySQL 侧收编进
    # quota 的 V3__mysql_cn_drg_catalog_tables.sql，因此仍以"PG 脚本无此表"参与对账
    extra = sorted(t for t in landed - expected - MYSQL_ONLY
                   if not t.startswith("drg.t_drg_cn_"))
    ck.add("PG 脚本表全部落地", not missing,
           f"PG 定义 {len(pg)}（含 {len(partitions)} 张分区子表）→ 应落 {len(expected)}"
           + (f"；缺失 {missing[:6]}" if missing else "，无缺失"))
    ck.add("MySQL 无未登记外表", not extra,
           f"工具/Runner 自建 {len(MYSQL_ONLY)} 张（迁移历史、序列表、MV 替身）"
           + (f"；多出 {extra[:6]}" if extra else "，无多余"))


async def check_views(conn, ck: Checks) -> None:
    """视图能 SELECT 才算结构正确（列引用错误只有查询时才暴露）。"""
    async with conn.cursor() as cur:
        dom = ",".join(f"'{d}'" for d in DOMAINS)
        views = await fetch_all(cur,
            "SELECT table_schema, table_name FROM information_schema.tables "
            f"WHERE table_schema IN ({dom}) AND table_type='VIEW' ORDER BY 1,2")
        bad: list[str] = []
        for schema, name in views:
            try:
                await cur.execute(f"SELECT * FROM `{schema}`.`{name}` LIMIT 1")
                await cur.fetchall()
            except Exception as exc:
                bad.append(f"{schema}.{name}: {str(exc)[:90]}")
        ck.add("视图可查询", not bad, f"{len(views)} 个视图" + ("；" + " | ".join(bad) if bad else ""))


async def check_seeds(conn, ck: Checks) -> None:
    async with conn.cursor() as cur:
        for schema, table, min_rows in SEEDS:
            try:
                n = (await fetch_all(cur, f"SELECT COUNT(*) FROM `{schema}`.`{table}`"))[0][0]
            except Exception as exc:
                ck.add(f"种子 {schema}.{table}", False, str(exc)[:80])
                continue
            ck.add(f"种子 {schema}.{table}", n >= min_rows, f"{n} 行（期望 ≥{min_rows}）")


async def check_routines(conn, ck: Checks) -> None:
    async with conn.cursor() as cur:
        rows = await fetch_all(cur,
            "SELECT routine_name, routine_type FROM information_schema.routines "
            "WHERE routine_schema='public' ORDER BY routine_name")
        names = {r[0] for r in rows}
        need = {"fn_nextval", "sp_audit_log", "fn_generate_mdt_no", "fn_generate_consult_no",
                "fn_generate_incident_no", "fn_generate_surgery_report_no",
                "fn_generate_credential_no", "fn_generate_survey_code",
                "fn_generate_physician_code", "fn_change_physician_status",
                "sp_refresh_mv_quality_trend_monthly"}
        ck.add("共享例程齐全", need <= names, f"缺失：{sorted(need - names)}" if need - names else "")

        seq_a = (await fetch_all(cur, "SELECT public.fn_nextval('public.seq_mdt_no')"))[0][0]
        seq_b = (await fetch_all(cur, "SELECT public.fn_nextval('public.seq_mdt_no')"))[0][0]
        ck.add("序列自增", int(seq_b) > int(seq_a), f"{seq_a} -> {seq_b}")

        code = (await fetch_all(cur, "SELECT public.fn_generate_mdt_no()"))[0][0]
        ck.add("编号函数格式", bool(code) and code.startswith("MDT-"), str(code))

        try:
            await fetch_all(cur, "SELECT public.fn_change_physician_status(999999, 1, 1, 'probe')")
            ck.add("fn_change_physician_status 报错路径", False, "缺行时应抛 SIGNAL，却正常返回")
        except Exception as exc:
            # SIGNAL SQLSTATE '45000' 在 PyMySQL 侧是 1644
            ck.add("fn_change_physician_status 报错路径", "1644" in str(exc) or "45000" in str(exc),
                   str(exc)[:80])

        await cur.callproc("public.sp_refresh_mv_quality_trend_monthly")
        while await cur.nextset():        # 不 await 会拿到协程对象，while 永真
            pass
        n = (await fetch_all(cur, "SELECT COUNT(*) FROM public.mv_quality_trend_monthly"))[0][0]
        ck.add("物化视图替代可刷新", n is not None, f"刷新后 {n} 行")
        await check_mv_values(conn, ck)


async def check_mv_values(conn, ck: Checks) -> None:
    """物化视图替代的值正确性：月截断必须是"当月 1 号"。

    PG 侧是 date_trunc('month', period_start)；MySQL 若无 DATE_FORMAT 而误用
    MAKEDATE(YEAR, MONTH)，会得到年第几天（9 月 -> 1 月 9 日），属于静默错值。
    """
    probe = f"VERIFY{int(time.time()) % 10**6}"
    async with conn.cursor() as cur:
        audit_from = (await fetch_all(cur, "SELECT COALESCE(MAX(id), 0) FROM public.audit_log"))[0][0]
        try:
            # 两条同月不同日的记录：均值 3、最大 4、最小 2，月份应落在 2026-03-01
            for day, val in (("12", "2"), ("27", "4")):
                await cur.execute(
                    "INSERT INTO quota.t_quota_qc_data "
                    "(indicator_code, dept_id, period_start, period_end, value, is_deleted) "
                    f"VALUES ('{probe}', NULL, '2026-03-{day}', '2026-03-{day}', {val}, 0)")
            await cur.callproc("public.sp_refresh_mv_quality_trend_monthly")
            while await cur.nextset():
                pass
            rows = await fetch_all(cur,
                "SELECT `month`, avg_value, max_value, min_value FROM public.mv_quality_trend_monthly "
                "WHERE indicator_code = %s", probe)
            got = rows[0] if rows else None
            ck.add("MV 月截断取值正确",
                   bool(got) and str(got[0]) == "2026-03-01"
                   and float(got[1]) == 3.0 and float(got[2]) == 4.0 and float(got[3]) == 2.0,
                   str(got))
        finally:
            await cur.execute("DELETE FROM quota.t_quota_qc_data WHERE indicator_code = %s", probe)
            await cur.callproc("public.sp_refresh_mv_quality_trend_monthly")
            while await cur.nextset():
                pass
            await cur.execute("DELETE FROM public.audit_log "
                              "WHERE id > %s AND target_type = 't_quota_qc_data'", audit_from)
            left = (await fetch_all(cur,
                     "SELECT COUNT(*) FROM public.mv_quality_trend_monthly WHERE indicator_code = %s",
                     probe))[0][0]
            ck.add("MV 自检数据已清理", int(left) == 0, f"残留 {left} 行")



async def check_audit(ck: Checks) -> None:
    """审计链路端到端：走服务侧同一套池化连接 + $n 绑定 + @app_* 上下文。"""
    from ywjg_common.database import create_database
    db = create_database("admin")
    await db.connect()
    probe = f"PROBE{int(time.time() * 1000) % 10**9}"
    try:
        async with db.transaction() as s:
            await db.set_user_context(s, user_id=None, user_name="verify-bot", module="verify")
            await s.execute(
                "INSERT INTO admin.t_admin_physician "
                "(physician_code, practitioner_no, name, gender, status, hire_date, created_by) "
                "VALUES ($1, $2, $3, 1, 1, '2026-01-01', 1)",
                probe, probe, "自检医师")
            pid = await s.fetchval("SELECT id FROM admin.t_admin_physician WHERE physician_code = $1", probe)
            await s.execute("UPDATE admin.t_admin_physician SET title_name = $1 WHERE id = $2",
                            "主任医师", pid)
            await s.execute("DELETE FROM admin.t_admin_physician WHERE id = $1", pid)
        rows = await db.fetch(
            "SELECT action, user_name, module, after_data, before_data FROM public.audit_log "
            "WHERE target_type = $1 ORDER BY id", "t_admin_physician")
        mine = [r for r in rows if r.get("user_name") == "verify-bot"]
        ck.add("审计触发器写入", len(mine) >= 3, f"INSERT/UPDATE/DELETE 共 {len(mine)} 条")
        kinds = [r["action"] for r in mine]
        ck.add("审计动作完整", all(k in kinds for k in ("CREATE", "UPDATE", "DELETE")), str(kinds))
        ins = next((r for r in mine if r["action"] == "CREATE"), None)
        ck.add("审计 after_data 为 JSON", bool(ins) and isinstance(ins.get("after_data"), dict),
               str(type((ins or {}).get("after_data"))))
        dele = next((r for r in mine if r["action"] == "DELETE"), None)
        ck.add("审计 before_data 有值", bool(dele) and bool(dele.get("before_data")), "")
        await db.execute("DELETE FROM public.audit_log WHERE user_name = $1", "verify-bot")
    finally:
        await db.disconnect()


async def check_history(conn, ck: Checks) -> None:
    """迁移历史：每个服务 2 个版本登记成功，且校验和与磁盘脚本一致（幂等前提）。"""
    from ywjg_common import migration
    async with conn.cursor() as cur:
        for svc in SERVICES:
            table = migration._history_table(svc)
            rows = await fetch_all(cur, f"SELECT version, checksum FROM {table} ORDER BY version")
            found = {int(v) for v, _ in rows}
            ok = {1, 2} <= found
            disk = migration.discover(ROOT / "services" / svc / "backend" / "db" / "migration")
            mism = []
            for ver, _desc, path in disk:
                stored = dict((int(v), c) for v, c in rows).get(ver)
                if stored is not None and stored != migration._checksum(path.read_text("utf-8")):
                    mism.append(ver)
            ck.add(f"迁移历史 {svc}", ok and not mism,
                   f"版本 {sorted(found)}" + (f"；校验和不符 {mism}" if mism else ""))


async def check_cross_db(ck: Checks) -> None:
    """服务默认库下跨库限定名可解析（替代 PG search_path 的关键假设）。"""
    from ywjg_common.database import create_database
    db = create_database("quota")
    await db.connect()
    try:
        n = await db.fetchval("SELECT COUNT(*) FROM public.sys_user")
        ck.add("跨库限定名可查", n is not None, f"public.sys_user {n} 行")
        tz = await db.fetchval("SELECT @@SESSION.sql_mode")
        ck.add("会话 sql_mode 固定", "PIPES_AS_CONCAT" in tz and "ONLY_FULL_GROUP_BY" not in tz, tz[:60])
        tz = await db.fetchval("SELECT @@SESSION.time_zone")
        ck.add("会话时区 +08:00", tz == "+08:00", tz)
        col = await db.fetchval("SELECT @@SESSION.collation_connection")
        ck.add("会话排序规则与库表一致", col == "utf8mb4_0900_ai_ci", col)
    finally:
        await db.disconnect()


async def go(only: list[str]) -> int:
    import aiomysql
    from ywjg_common.database import connect_kwargs
    ck = Checks()
    conn = await aiomysql.connect(**connect_kwargs("public"))
    try:
        groups = {"structure": lambda: check_structure(conn, ck),
                  "coverage": lambda: check_coverage(conn, ck),
                  "views": lambda: check_views(conn, ck),
                  "seeds": lambda: check_seeds(conn, ck),
                  "routines": lambda: check_routines(conn, ck),
                  "audit": lambda: check_audit(ck),
                  "history": lambda: check_history(conn, ck),
                  "crossdb": lambda: check_cross_db(ck)}
        for name in groups:
            if only and name not in only:
                continue
            print(f"== {name} ==")
            await groups[name]()
    finally:
        conn.close()
    print(f"\n通过 {ck.passed} 项，失败 {len(ck.failed)} 项")
    for f in ck.failed:
        print("  -", f)
    return 1 if ck.failed else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="",
                    help="逗号分隔检查组：structure,coverage,views,seeds,routines,audit,history,crossdb")
    a = ap.parse_args()
    setup_env()
    return asyncio.run(go([s.strip() for s in a.only.split(",") if s.strip()]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
