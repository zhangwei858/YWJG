#!/usr/bin/env python3
"""PG 触发器 / 共享函数 -> MySQL 8.0 例程再生器（YWJG MySQL 迁移 Phase 2）。

PG 侧用「一个通用 plpgsql 函数 + to_jsonb(NEW/OLD)」覆盖所有被审计表；MySQL 触发器
无法把行泛化成 JSON，因此拆成：

    通用存储过程 public.sp_audit_log(...)   <- 承载用户上下文解析 / target_name 取值 / 落库
    逐表逐事件触发器 trg_audit_<tbl>_<ev>   <- 只负责把本表所有列拼成 JSON_OBJECT 传进去

产出的 V2 脚本自包含（共享函数 + sp_audit_log + 本服务触发器），列清单直接复用
ddl_convert 对同一份 PG 基线的解析结果，不连库也能生成。

用法：
    python tools/mysql-migration/gen_triggers.py services/uaca-pre/backend/db/migration \
        --out services/uaca-pre/backend/db/migration/V2__mysql_routines.sql
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ddl_convert import (Job, Col, SEQ_TABLE_DDL, bt, qstr, split_statements)  # noqa: E402
from ddl_convert import classify  # noqa: E402

HERE = Path(__file__).resolve().parent
TRIG_RE = re.compile(
    r'CREATE TRIGGER\s+(?:"(?P<nq>[^"]+)"|(?P<n>[\w$]+))\s+(?P<timing>BEFORE|AFTER)\s+'
    r'(?P<events>[\w\s,OR]+?)\s+ON\s+(?:"(?P<sq>[^"]+)"|(?P<s>[\w$]+))?'
    r'(?:\s*\.\s*(?:"(?P<tq>[^"]+)"|(?P<t>[\w$]+)))?\s+[^;]*?'
    r'EXECUTE (?:PROCEDURE|FUNCTION)\s+(?:"(?P<fnq>[^"]+)"|(?P<fn>[\w$.]+))'
    r'\s*\((?P<args>[^)]*)\)', re.I | re.S)

# V2 基线里的存储过程体（历史版本，校验和不可改）。请求上下文列（user_role/request_url/
# request_method/request_ip/user_agent）由各服务的 V*__unify_audit_context.sql 尾巴迁移
# 重建覆盖，权威口径见 packages/shared-python/ywjg_common/audit_context.py。
AUDIT_PROC = """DROP PROCEDURE IF EXISTS `public`.`sp_audit_log` //
CREATE PROCEDURE `public`.`sp_audit_log`(
    IN p_module VARCHAR(32), IN p_action VARCHAR(16), IN p_target_type VARCHAR(64),
    IN p_target_id VARCHAR(64), IN p_before JSON, IN p_after JSON, IN p_system TINYINT)
BEGIN
    -- 审计上下文来自连接级用户变量（由 ywjg_common.database.set_user_context 设置）
    DECLARE v_uid BIGINT;
    DECLARE v_uname VARCHAR(64);
    DECLARE v_row JSON;
    DECLARE v_tname VARCHAR(128);
    SET v_uid = IF(p_system = 1, 0, CAST(IFNULL(NULLIF(@app_user_id, ''), '0') AS UNSIGNED));
    SET v_uname = IF(p_system = 1, 'system',
                     IFNULL(NULLIF(@app_user_name, ''), IF(v_uid = 0, 'system', NULL)));
    SET v_row = IFNULL(p_after, p_before);
    IF v_row IS NOT NULL THEN
        SET v_tname = COALESCE(
            JSON_UNQUOTE(JSON_EXTRACT(v_row, '$.name')),
            JSON_UNQUOTE(JSON_EXTRACT(v_row, '$.dept_name')),
            JSON_UNQUOTE(JSON_EXTRACT(v_row, '$.real_name')),
            JSON_UNQUOTE(JSON_EXTRACT(v_row, '$.role_name')),
            JSON_UNQUOTE(JSON_EXTRACT(v_row, '$.username')),
            JSON_UNQUOTE(JSON_EXTRACT(v_row, '$.physician_code')),
            JSON_UNQUOTE(JSON_EXTRACT(v_row, '$.code')),
            JSON_UNQUOTE(JSON_EXTRACT(v_row, '$.id')));
    END IF;
    INSERT INTO `public`.`audit_log`
        (user_id, user_name, user_role, module, action, target_type, target_id, target_name,
         before_data, after_data, result, created_at, is_deleted)
    VALUES (v_uid, v_uname, NULL,
            IFNULL(NULLIF(@app_module, ''), p_module), p_action, p_target_type, p_target_id,
            v_tname, p_before, p_after, 1, CURRENT_TIMESTAMP(3), 0);
END //"""


def parse_triggers(sql: str) -> list[dict]:
    out = []
    for stmt in split_statements(sql):
        m = TRIG_RE.search(stmt)
        if not m:
            continue
        events = [e.strip().upper() for e in re.split(r"\s+OR\s+", m.group("events"), flags=re.I)
                  if e.strip().upper() in ("INSERT", "UPDATE", "DELETE")]
        args = [a.strip().strip("'\"") for a in m.group("args").split(",") if a.strip()]
        schema = (m.group("sq") or m.group("s") or "public").lower()
        table = (m.group("tq") or m.group("t") or "").lower()
        out.append(dict(name=(m.group("nq") or m.group("n")).lower(),
                        timing=m.group("timing").upper(), events=events,
                        schema=schema, table=table,
                        fn=(m.group("fnq") or m.group("fn") or "").split(".")[-1].lower(),
                        args=args))
    return out


def parse_tables(pg_dir: Path) -> Job:
    """借用 ddl_convert 的完整解析，拿到 MySQL 侧的真实列清单。"""
    job = Job()
    for f in sorted(pg_dir.glob("*.sql")):
        for stmt in split_statements(f.read_text(encoding="utf-8")):
            classify(job, stmt)
    return job


def json_object(prefix: str, cols: list[Col], notes: list[str]) -> str:
    items = []
    for c in cols:
        if c.my_type.upper() in ("BLOB", "TINYBLOB", "MEDIUMBLOB", "LONGBLOB"):
            notes.append(f"BLOB 列 {c.name} 未纳入审计 JSON（二进制无法直接进 JSON_OBJECT）")
            continue
        if c.generated:
            notes.append(f"生成列 {c.name} 在 MySQL 触发器内不可引用，未纳入审计 JSON")
            continue
        items.append(f"{qstr(c.name)}, {prefix}.`{c.name}`")
    if not items:
        return "NULL"
    lines, buf = [], []
    for it in items:
        buf.append(it)
        if len(", ".join(buf)) > 96:
            lines.append(", ".join(buf))
            buf = []
    if buf:
        lines.append(", ".join(buf))
    return "JSON_OBJECT(\n            " + ",\n            ".join(lines) + ")"


def action_of(ev: str) -> str:
    return {"INSERT": "CREATE", "UPDATE": "UPDATE", "DELETE": "DELETE"}[ev]


class Out:
    """带 DELIMITER 区域的输出器：USE 是客户端可见语句，必须落在分号分隔区里。"""

    def __init__(self) -> None:
        self.buf: list[str] = []
        self.in_block = False

    def plain(self, text: str) -> None:
        self.close()
        self.buf.append(text)

    def block(self, text: str) -> None:
        if not self.in_block:
            self.buf.append("DELIMITER //")
            self.in_block = True
        self.buf.append(text)

    def close(self) -> None:
        if self.in_block:
            self.buf.append("DELIMITER ;")
            self.in_block = False


def gen(pg_dir: Path, shared_functions: Path) -> tuple[str, list[str]]:
    notes: list[str] = []
    job = parse_tables(pg_dir)
    tables = job.tables
    text = "\n".join(f.read_text(encoding="utf-8") for f in sorted(pg_dir.glob("*.sql")))
    triggers = parse_triggers(text)

    o = Out()
    o.plain("-- 由 tools/mysql-migration/gen_triggers.py 生成，来源 "
            + str(pg_dir).replace("\\", "/") + "/*.sql\n"
            "-- PG 的通用触发器函数已拆为：通用存储过程 sp_audit_log + 逐表逐事件触发器\n"
            "-- 前置条件：binlog 开启时须 SET GLOBAL log_bin_trust_function_creators = 1\n"
            "-- 共享函数随每个服务落一份（与 PG 侧「共享函数冗余分发」约定一致），全量 DROP+CREATE 可重放")

    funcs = shared_functions.read_text(encoding="utf-8").rstrip()
    o.plain("\nUSE `public`;\nSET time_zone = '+08:00';\n")
    # 编号函数依赖的序列在本脚本内自带登记，服务不必等别的批次先跑（幂等：INSERT IGNORE）
    seqs = sorted({s for s in re.findall(r"fn_nextval\`\('\s*([^']+)'", funcs)})
    rows = ";\n".join(
        f"INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`)"
        f" VALUES ({qstr(s)}, 0, 1)" for s in seqs)
    o.plain(SEQ_TABLE_DDL + ("\n\n" + rows + ";" if rows else ""))
    o.plain(funcs)
    o.block(AUDIT_PROC)

    cur_schema = "public"
    for tg in triggers:
        key = f"{tg['schema']}.{tg['table']}"
        tbl = tables.get(key)
        if not tbl:
            notes.append(f"触发器 {tg['name']} 的表 {key} 未在本服务定义，跳过")
            continue
        if tg["schema"] != cur_schema:
            o.plain(f"\nUSE {bt(tg['schema'])};")
            cur_schema = tg["schema"]
        if tg["fn"] == "fn_auto_updated_at":
            if not tbl.col("updated_at"):
                notes.append(f"{key}: 无 updated_at 列，跳过 updated_at 触发器")
                continue
            o.block(f"""DROP TRIGGER IF EXISTS {bt(tg['name'])} //
CREATE TRIGGER {bt(tg['name'])} BEFORE UPDATE ON {bt(tg['table'])} FOR EACH ROW
BEGIN
    SET NEW.`updated_at` = CURRENT_TIMESTAMP(3);
END //""")
            continue
        if tg["fn"] not in ("fn_audit_trigger", "fn_auto_audit_log"):
            notes.append(f"{key}: 触发器函数 {tg['fn']} 未支持，需人工处理")
            continue
        is_system = 1 if tg["fn"] == "fn_auto_audit_log" else 0
        module = tg["args"][0] if tg["args"] else tg["table"]
        if not tbl.col("id"):
            notes.append(f"{key}: 无 id 列，PG 侧 target_id 取 NEW.id 会失败，需人工定主键")
            continue
        if not any(c.name.lower() == "id" and not c.generated for c in tbl.cols):
            notes.append(f"{key}: id 列不可在触发器内引用，跳过审计触发器")
            continue
        for ev in tg["events"]:
            row = "NEW" if ev != "DELETE" else "OLD"
            before = json_object("OLD", tbl.cols, notes) if ev in ("UPDATE", "DELETE") else "NULL"
            after = json_object("NEW", tbl.cols, notes) if ev in ("INSERT", "UPDATE") else "NULL"
            suffix = {"INSERT": "ins", "UPDATE": "upd", "DELETE": "del"}[ev]
            tname = f"{tg['name']}_{suffix}"
            o.block(f"""DROP TRIGGER IF EXISTS {bt(tname)} //
CREATE TRIGGER {bt(tname)} AFTER {ev} ON {bt(tg['table'])} FOR EACH ROW
BEGIN
    CALL `public`.`sp_audit_log`({qstr(module)}, {qstr(action_of(ev))}, {qstr(tg['table'])},
        CAST(`{row}`.`id` AS CHAR),
        {before},
        {after},
        {is_system});
END //""")
    o.close()
    return "\n".join(o.buf) + "\n", notes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pg_dir", type=Path, help="服务的 PG 迁移目录（db/migration）")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--functions", type=Path,
                    default=HERE / "routines" / "mysql_functions.sql")
    a = ap.parse_args()
    text, notes = gen(a.pg_dir, a.functions)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(text, encoding="utf-8")
    print(f"输出 {a.out}（{len(text.splitlines())} 行）")
    for n in sorted(set(notes)):
        print("  NOTE:", n)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
