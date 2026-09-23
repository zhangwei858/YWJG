#!/usr/bin/env python3
"""从 MySQL information_schema 生成 docs/数据库结构说明.md 的库表清单片段。

用途：结构说明文档不再手改——每次结构变更后重新生成，粘贴回文档的
"## 一、库总览" 到 "## 附件" 之间（表头与全局约定两节保持人工维护）。

用法：
    python tools/mysql-migration/gen_schema_doc.py > /tmp/schema_doc.md
    # 或直接改写文档：
    python tools/mysql-migration/gen_schema_doc.py --inplace docs/数据库结构说明.md

口令来源同 apply_baselines.py：DB_DEFAULTS_FILE（默认 ~/.ywjg/mysql-client.cnf）。
"""
from __future__ import annotations

import argparse
import asyncio
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "shared-python"))

import aiomysql  # noqa: E402
from ywjg_common.database import connect_kwargs  # noqa: E402

# 与 ywjg_common.config.Settings.db_domains 默认值一致
DOMAINS = [
    ("public", "uaca-pre（公共表按对象归属，见约定文档 2.2）", "用户/角色/权限/字典/科室/机构/审计日志"),
    ("admin", "administration", "医政管理：医师、资质、会议、投诉、培训、排班、督查"),
    ("quota", "quota", "质控/国考：质量指标、绩效评估、等级评审、病案质控"),
    ("drg", "bern-drg", "DRG 分析：病案首页、分组、绩效指标、目录字典"),
    ("datafront", "data-front", "数据集成：df_* 元数据 + ods_* 贴源表"),
]
# 第二节"全局约定"是人工维护的散文，随文档一起重排，故内置在这里
CONVENTIONS = """## 二、全局约定

| 约定 | 说明 |
|------|------|
| **主键** | 统一 `id BIGINT AUTO_INCREMENT PRIMARY KEY`；`audit_log` 例外，主键为 `(id, created_at)`（分区表的分区列必须进主键） |
| **软删除** | 除 `audit_log` 外均有 `is_deleted SMALLINT DEFAULT 0` |
| **时间字段** | `created_at` / `updated_at` 为 `DATETIME(3)`，默认 `CURRENT_TIMESTAMP(3)`（`updated_at` 带 `ON UPDATE`）；会话时区固定 `+08:00`，存的就是北京时间，不做时区换算 |
| **字符集** | 全库 `utf8mb4` + `utf8mb4_0900_ai_ci`，会话 `collation_connection` 在 `SESSION_INIT_SQL` 里定死（避免与 PyMySQL 默认的 `general_ci` 混用报 Illegal mix of collations） |
| **大字段** | 长文本统一 `TEXT`；出现在索引上的按前缀（191）建索引，唯一键同理 |
| **审计触发器** | 每张业务表挂 AFTER INSERT/UPDATE/DELETE 触发器，调用 `public.sp_audit_log(...)` 写 `audit_log`；用户身份来自连接级变量 `@app_user_id` / `@app_user_name`（由 `ywjg_common.database.set_user_context` 设置） |
| **编号生成** | PG 的 SEQUENCE 由 `public.ywjg_sequence` 计数表 + `public.fn_nextval()` 承担；业务单号（`fn_generate_*`）是 `public` 库的共享函数 |
| **敏感加密** | sys_user、t_admin_physician 的身份证号/手机号以 AES-256-GCM 加密后存 `VARCHAR` |
| **权限模型** | RBAC：sys_user → sys_role → sys_role_permission → sys_permission |
| **机构隔离** | 大部分业务表有 `org_id` 字段，支持多机构数据隔离 |
| **命名规范** | `{库}.t_{域}_{名}`，如 `admin.t_admin_physician`；跨库引用必须显式加库名（MySQL 无 search_path） |
"""


def setup_env() -> None:
    default_cnf = Path.home() / ".ywjg" / "mysql-client.cnf"
    os.environ.setdefault("DB_DEFAULTS_FILE",
                          str(default_cnf) if default_cnf.exists() else "")
    os.environ.setdefault("DB_NAME", "public")


def show_type(data_type: str, char_len, num_prec, num_scale) -> str:
    if data_type in ("varchar", "char", "varbinary") and char_len:
        return f"{data_type}({char_len})"
    if data_type in ("decimal", "numeric", "float", "double") and num_prec:
        return (f"{data_type}({num_prec},{num_scale or 0})"
                if data_type in ("decimal", "numeric") else data_type)
    if data_type == "datetime" and num_scale:
        return f"datetime({num_scale})"
    if data_type == "timestamp":
        return "timestamp(3)"
    return data_type


async def collect(conn) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    async with conn.cursor(aiomysql.DictCursor) as cur:
        for db, _, _ in DOMAINS:
            await cur.execute(
                "SELECT table_name, table_type, table_comment FROM information_schema.tables "
                "WHERE table_schema=%s ORDER BY table_name", (db,))
            tabs = await cur.fetchall()
            tables = []
            for t in tabs:
                name = key(t, "table_name")
                await cur.execute(
                    "SELECT column_name, data_type, character_maximum_length, "
                    "       numeric_precision, numeric_scale, is_nullable, column_default, "
                    "       column_comment, extra, ordinal_position "
                    "FROM information_schema.columns "
                    "WHERE table_schema=%s AND table_name=%s ORDER BY ordinal_position", (db, name))
                tables.append({
                    "name": name,
                    "type": key(t, "table_type"),
                    "comment": key(t, "table_comment"),
                    "cols": await cur.fetchall(),
                })
            out[db] = tables
    return out


def key(row: dict, k: str):
    """information_schema 的列名大小写随版本/视图而异，两种都试。"""
    for cand in (k, k.upper()):
        if cand in row:
            return row[cand]
    raise KeyError(f"{k} 不在 {sorted(row)[:6]}…")


def render(data: dict[str, list[dict]]) -> str:
    lines: list[str] = []
    total_t = sum(len([x for x in v if x["type"] == "BASE TABLE"]) for v in data.values())
    total_v = sum(len([x for x in v if x["type"] != "BASE TABLE"]) for v in data.values())
    lines.append("## 一、库总览")
    lines.append("")
    lines.append("| 库 | 归属服务（owner） | 表 | 视图 | 业务域 |")
    lines.append("|----|------------------|----|------|--------|")
    for db, owner, desc in DOMAINS:
        tabs = data[db]
        nt = len([x for x in tabs if x["type"] == "BASE TABLE"])
        nv = len(tabs) - nt
        lines.append(f"| `{db}` | {owner} | {nt} | {nv} | {desc} |")
    lines.append("")
    lines.append(f"合计 {total_t} 张表 + {total_v} 个视图。")
    lines.append("")
    lines.append(CONVENTIONS)
    for n, (db, owner, desc) in enumerate(DOMAINS, start=3):   # 二 是人工维护的"全局约定"
        lines.append(f"## {'三四五六七'[n - 3]}、`{db}` 库 — {desc}")
        lines.append("")
        for t in data[db]:
            tag = "" if t["type"] == "BASE TABLE" else "（视图）"
            lines.append(f"### `{t['name']}`{tag}")
            lines.append("")
            if t["comment"]:
                lines.append(f"> {t['comment']}")
                lines.append("")
            lines.append("| 序号 | 字段名 | 类型 | 可空 | 默认值 | 附加 | 说明 |")
            lines.append("|------|--------|------|------|--------|------|------|")
            for c in t["cols"]:
                default = key(c, "column_default")
                default = "-" if default in (None, "") else str(default)
                extra = key(c, "extra") or "-"
                lines.append("| {} | `{}` | {} | {} | {} | {} | {} |".format(
                    key(c, "ordinal_position"), key(c, "column_name"),
                    show_type(key(c, "data_type"), key(c, "character_maximum_length"),
                              key(c, "numeric_precision"), key(c, "numeric_scale")),
                    "是" if key(c, "is_nullable") == "YES" else "否",
                    default.replace("|", "\\|"), extra,
                    (key(c, "column_comment") or "").replace("|", "\\|")))
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


HEAD = re.compile(r"^## 一、", re.M)
STOP = re.compile(r"^## 附件", re.M)


def inplace(path: Path, fragment: str) -> None:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines) if HEAD.match(ln))
    stop = next(i for i, ln in enumerate(lines) if STOP.match(ln))
    merged = lines[:start] + fragment.splitlines() + [""] + lines[stop:]
    path.write_text("\n".join(merged) + "\n", encoding="utf-8")
    print(f"已改写 {path}：替换第 {start + 1}~{stop} 行")


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inplace", metavar="DOC", help="直接替换文档中 ## 一、 到 ## 附件 之间的内容")
    args = ap.parse_args()
    setup_env()
    conn = await aiomysql.connect(**connect_kwargs("public"))
    try:
        fragment = render(await collect(conn))
    finally:
        conn.close()
    if args.inplace:
        inplace(Path(args.inplace), fragment)
    else:
        sys.stdout.write(fragment)
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
