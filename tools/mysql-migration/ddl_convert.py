#!/usr/bin/env python3
"""PostgreSQL dump 风格 DDL -> MySQL 8.0 DDL 转换器（YWJG MySQL 迁移 Phase 2）。

用法：
    python tools/mysql-migration/ddl_convert.py <pg.sql>... --out <dir>
        [--manual <human.sql>] [--name V1__mysql_baseline.sql] [--strict]

转换约定（与迁移定案一致）：
    - PG schema 映射为同名 MySQL database（public/admin/quota/drg/datafront）。
      PG 里已限定的 "public"."sys_user" 在 MySQL 侧写成 `public`.`sys_user` 仍然成立。
    - timestamptz -> DATETIME(3)，存 +08:00 本地时间，不做时区换算。
    - text -> TEXT（无损）；TEXT 上的索引加前缀长度；TEXT/JSON/BLOB 默认值转表达式默认 DEFAULT ('')。
    - 序列（nextval）/ SERIAL / GENERATED AS IDENTITY -> AUTO_INCREMENT。
    - PARTITION OF 子表折叠回主表的 PARTITION BY RANGE COLUMNS。
    - COMMENT ON -> 折进列内联 COMMENT / 表 COMMENT。
    - 所有 FOREIGN KEY 一律延后到文件末尾用 ALTER TABLE 追加（PG dump 的表顺序不保证被引用表先建）。
    - 索引与外键用 information_schema 探测 + PREPARE 执行，保证脚本可重复执行（DDL 隐式提交，
      半途失败后重跑不会因 "Duplicate key name" 再报错）。
    - 函数、触发器不自动翻译（MySQL 无法泛化 to_jsonb(NEW)），原样抽取到 _deferred_routines.sql，
      由 gen_triggers.py 逐表再生。
    - 视图 / 物化视图（列多、语义强）必须人工提供 MySQL DDL：在 --manual 文件里以
      `-- @object: schema.name` 分段；缺段即 ERROR。
    - 无法翻译的语句（GIN/GiST/BRIN 索引、unnest/LATERAL 回填 SQL）不产出，但完整写入
      _excluded_pg_statements.sql 并记 WARN，禁止静默丢弃。
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

DB_ORDER = ["public", "admin", "quota", "drg", "datafront"]
TEXT_PREFIX = 191  # utf8mb4 下 767/4 安全前缀
KEY_TEXT_VARCHAR = 255  # 键成员若是 text 列，收窄到此长度（MySQL 不允许整列 TEXT 建键）

TYPE_MAP = [
    (r"^timestamp(?:\(.*?\))?\s+with(out)?\s+time\s+zone$", "DATETIME(3)"),
    (r"^timestamptz$", "DATETIME(3)"),
    (r"^timestamp$", "DATETIME(3)"),
    (r"^time(?:\(.*?\))?\s+with\s+time\s+zone$", "TIME(3)"),
    (r"^bigint$", "BIGINT"),
    (r"^integer$", "INT"),
    (r"^int(?:eger)?$", "INT"),
    (r"^smallint$", "SMALLINT"),
    (r"^real$", "FLOAT"),
    (r"^double precision$", "DOUBLE"),
    (r"^boolean$", "TINYINT(1)"),
    (r"^jsonb$", "JSON"),
    (r"^json$", "JSON"),
    (r"^uuid$", "CHAR(36)"),
    (r"^bytea$", "BLOB"),
    (r"^text$", "TEXT"),
    (r"^date$", "DATE"),
    (r"^interval.*$", "TIME"),
]

# PG 自增语法：BIGSERIAL / SERIAL / SMALLSERIAL -> MySQL AUTO_INCREMENT
SERIAL_TYPES = {"bigserial": ("BIGINT", True), "serial": ("INT", True),
                "smallserial": ("SMALLINT", True)}
# PG 标识符可含中文与全角括号，不能只用 \w
IDENT = r'(?:"(?P<{tag}q>[^"]+)"|(?P<{tag}>[A-Za-z_][\w$]*))'
# ::type 强转（可带长度与数组后缀），整体剥掉
CAST_RE = re.compile(
    r"::\s*(?:character\s+varying|double\s+precision|timestamp\s+with\s+time\s+zone"
    r"|timestamp\s+without\s+time\s+zone|time\s+with\s+time\s+zone|[\w]+(?:\s*\([^)]*\))?(?:\s*\[\])*)",
    re.I)
DQ_IDENT_RE = re.compile(r'"([^"]+)"')
COL_TAIL = (r"\s+(?:NOT\s+NULL\b|NULL\b|DEFAULT\b|GENERATED\b|COLLATE\b|CONSTRAINT\b|"
            r"PRIMARY\b|UNIQUE\b|CHECK\b|REFERENCES\b|STORED\b|VIRTUAL\b)")
DEFAULT_RE = re.compile(r"\bDEFAULT\b\s+(?P<v>'(?:''|[^'])*'[^,]*?|[^,]*?)(?=" + COL_TAIL + r"|$)",
                        re.I | re.S)
PART_CHILD_RE = re.compile(r"^(?P<p>.+?)_p(?:\d{6}|max)$", re.I)


# --------------------------------------------------------------------------- 词法
def split_statements(sql: str) -> list[str]:
    """切分语句，识别 $$ 函数体、单双引号、-- 行注释、括号嵌套。"""
    out: list[str] = []
    buf: list[str] = []
    i, n = 0, len(sql)
    while i < n:
        c = sql[i]
        if sql[i:i + 2] == "--":
            nl = sql.find("\n", i)
            i = nl if nl != -1 else n
            continue
        m = re.match(r"\$([A-Za-z_]\w*)?\$", sql[i:])
        if m:
            tag = m.group(0)
            end = sql.find(tag, i + len(tag))
            end = end if end != -1 else n
            buf.append(sql[i:end + len(tag)])
            i = end + len(tag)
            continue
        if c in "'\"":
            j = i + 1
            while j < n:
                if sql[j] == "\\" and c == "'":
                    j += 2
                    continue
                if sql[j] == c:
                    if c == "'" and sql[j:j + 2] == "''":
                        j += 2
                        continue
                    break
                j += 1
            buf.append(sql[i:j + 1])
            i = j + 1
            continue
        if c == ";" and _depth("".join(buf)) == 0:
            if "".join(buf).strip():
                out.append("".join(buf).strip())
            buf = []
            i += 1
            continue
        buf.append(c)
        i += 1
    if "".join(buf).strip():
        out.append("".join(buf).strip())
    return out


def _depth(s: str) -> int:
    return s.count("(") - s.count(")")


def strip_quotes(s: str) -> str:
    return s.replace('"', "").strip()


def split_top(s: str) -> list[str]:
    """按顶层逗号切分（忽略括号内与字符串内的逗号）。"""
    parts: list[str] = []
    depth, buf, q = 0, [], None
    for ch in s:
        if q:
            buf.append(ch)
            if ch == q:
                q = None
            continue
        if ch in "'\"":
            q = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    if "".join(buf).strip():
        parts.append("".join(buf))
    return parts


def lit_value(s: str) -> str:
    """解开通字符串字面量：'abc''d' -> abc'd"""
    s = s.strip()
    if s.startswith("'"):
        return s[1:_match_str(s)].replace("''", "'")
    return s


def _match_str(s: str) -> int:
    i, n = 1, len(s)
    while i < n:
        if s[i] == "\\":
            i += 2
            continue
        if s[i] == "'":
            if s[i:i + 2] == "''":
                i += 2
                continue
            return i
        i += 1
    return n


def esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace("'", "''").replace("\n", " ")


def dbl_bs(s: str) -> str:
    """把单引号字面量里的反斜杠加倍。

    PG 标准字符串（standard_conforming_strings=on）里 `\.` 就是两个字符，而 MySQL 默认
    会把 `\.` 的反斜杠当转义吃掉，正则 `'^[0-9]+(\.[0-9]+)?$'` 因此变形。加倍后两边等价。
    """
    out, i, n = [], 0, len(s)
    while i < n:
        ch = s[i]
        if ch != "'":
            out.append(ch)
            i += 1
            continue
        j = i + 1
        while j < n:
            if s[j] == "'":
                if s[j:j + 2] == "''":
                    j += 2
                    continue
                break
            j += 1
        out.append(s[i:j + 1].replace("\\", "\\\\"))
        i = j + 1
    return "".join(out)


def qstr(s: str) -> str:
    """SQL 字符串字面量（供 PREPARE 用）。"""
    return "'" + s.replace("'", "''") + "'"


def bt(name: str) -> str:
    """MySQL 标识符加反引号（列名可为中文/全角括号）。"""
    return "`" + name.replace("`", "``") + "`"


def unbt(name: str) -> str:
    return name.strip().strip("`").strip()


def match_fq(s: str, default_schema: str = "public") -> tuple[str, str, int] | None:
    """从串首读 `[schema.]table`，返回 (schema, table, 消耗长度)。"""
    pat = r"\s*(?:" + IDENT.format(tag="s") + r"\s*\.\s*)?" + IDENT.format(tag="t")
    m = re.match(pat, s, re.I)
    if not m:
        return None
    return (m.group("sq") or m.group("s") or default_schema,
            m.group("tq") or m.group("t"), m.end())


def _scan_balanced(s: str, open_at: int) -> tuple[str, int]:
    """从 open_at 处的 '(' 扫到配对 ')'，返回括号内文本与右括号下标。"""
    depth, q = 0, None
    for i in range(open_at, len(s)):
        ch = s[i]
        if q:
            if ch == q:
                q = None
            continue
        if ch in "'\"":
            q = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return s[open_at + 1:i], i
    return s[open_at + 1:], len(s) - 1


# --------------------------------------------------------------------------- 模型
@dataclass
class Col:
    name: str
    pg_type: str = ""
    my_type: str = ""
    notnull: bool = False
    default: str | None = None
    auto_inc: bool = False
    comment: str = ""
    generated: str = ""


@dataclass
class Table:
    schema: str
    name: str
    cols: list[Col] = field(default_factory=list)
    constraints: list[str] = field(default_factory=list)
    partition_col: str | None = None
    partitions: list[tuple[str, str | None]] = field(default_factory=list)  # (child, upper|None=DEFAULT)
    comment: str = ""
    auto_inc_cols: list[str] = field(default_factory=list)
    manual: str = ""          # 人工覆写 DDL（视图/物化视图/需人手的表），非空时原样输出
    needs_manual: bool = False  # 视图/物化视图：PG 侧有对象，MySQL DDL 必须人工给

    @property
    def fq(self) -> str:
        return f"{self.schema}.{self.name}"

    def col(self, name: str) -> Col | None:
        """列名大小写不敏感匹配（MySQL 列名不区分大小写，PG dump 里偶有 RELATION_FIELD 这类写法）。"""
        low = name.lower()
        return next((c for c in self.cols if c.name.lower() == low), None)


@dataclass
class Idx:
    name: str
    schema: str
    table: str
    cols_raw: str
    unique: bool


class Report:
    def __init__(self) -> None:
        self.notes: list[str] = []
        self.warns: list[str] = []
        self.errors: list[str] = []

    def note(self, m: str) -> None:
        self.notes.append(m)

    def warn(self, m: str) -> None:
        self.warns.append(m)

    def error(self, m: str) -> None:
        self.errors.append(m)


class Job:
    """一次转换的全部状态。"""

    def __init__(self) -> None:
        self.tables: dict[str, Table] = {}
        self.order: list[str] = []           # 声明顺序，渲染时沿用
        self.indexes: list[Idx] = []
        self.fks: list[tuple[str, str]] = []  # (表 fq, ADD CONSTRAINT 子句)
        self.alters: list[tuple[str, str]] = []  # (database, 延后执行的 ALTER)
        self.dml: list[tuple[str, str]] = []     # (database, 语句)
        self.manual: dict[str, str] = {}
        self.dropped_cols: set[str] = set()  # 被后续脚本 DROP 的列名（小写），DML 引用它们说明是 PG 升级期搬运
        self.deferred: list[str] = []        # 函数/触发器原文，交再生器
        self.seqs: dict[str, tuple[int, int]] = {}  # schema.seq -> (start, increment)
        self.excluded: list[tuple[str, str]] = []  # (原因, PG 原文)
        self.rep = Report()
        self.srcs: list[str] = []
        self.stmt_count = 0

    def register(self, tbl: Table) -> Table:
        """登记表；同名重复时保留已有列注释，只覆盖结构。"""
        if tbl.fq not in self.tables:
            self.order.append(tbl.fq)
            self.tables[tbl.fq] = tbl
        return self.tables[tbl.fq]

    def ensure(self, schema: str, name: str) -> Table:
        fq = f"{schema}.{name}"
        if fq not in self.tables:
            self.register(Table(schema=schema, name=name))
        return self.tables[fq]

    def db_of(self, fq: str) -> str:
        tbl = self.tables.get(fq)
        return tbl.schema if tbl else "public"


# --------------------------------------------------------------------------- 类型转换
def conv_type(pg: str, where: str, rep: Report) -> str:
    t = re.sub(r"\s+", " ", pg.strip().lower())
    if t.endswith("[]"):
        rep.warn(f"{where}: 数组类型 {t} -> JSON，读写处需改 JSON 函数")
        return "JSON"
    m = re.match(r"numeric\s*(?:\((\d+)\s*(?:,\s*(\d+))?\))?$", t)
    if m:
        if m.group(1):
            return f"DECIMAL({m.group(1)},{m.group(2) or 0})"
        rep.warn(f"{where}: 无限精度 numeric -> DECIMAL(20,6)，需确认精度是否够用")
        return "DECIMAL(20,6)"
    m = re.match(r"(?:character varying|varchar)\s*(?:\((\d+)\))?$", t)
    if m:
        if m.group(1):
            return f"VARCHAR({m.group(1)})"
        rep.warn(f"{where}: 无长度 character varying -> TEXT（无损，索引将加前缀）")
        return "TEXT"
    m = re.match(r"(?:character|char)\s*\((\d+)\)$", t)
    if m:
        return f"CHAR({m.group(1)})"
    for pat, my in TYPE_MAP:
        if re.match(pat, t):
            if my == "TINYINT(1)":
                rep.warn(f"{where}: boolean -> TINYINT(1)，aiomysql 返回 int，读取处需转 bool")
            return my
    rep.error(f"{where}: 未识别类型 {pg!r}")
    return pg


def conv_default(pg_def: str, my_type: str, where: str, rep: Report) -> str | None:
    """返回 MySQL DEFAULT 子句值；None 表示不输出默认值。"""
    d = re.sub(r"\s+", " ", pg_def.strip())
    dl = d.lower()
    if "nextval(" in dl:
        return None
    if dl.startswith(("now()", "current_timestamp", "clock_timestamp", "transaction_timestamp",
                      "localtimestamp")):
        return "CURRENT_TIMESTAMP(3)" if my_type.startswith("DATETIME") else None
    if dl == "current_date":
        return "CURRENT_DATE"
    if dl in ("true", "false"):
        return "1" if dl == "true" else "0"
    if dl == "null":
        return "NULL"
    base = re.sub(r"::[\w \[\]\(\)]+$", "", d).strip()
    if base.lower().startswith("b'"):        # PG bit 字面量 b'1'
        return "1" if "1" in base else "0"
    if my_type in ("TEXT", "JSON", "BLOB"):
        # MySQL 的 LOB 默认值必须是括号表达式（8.0.13+）
        if base.startswith(("'", "(")):
            return f"({base})"
        return f"({qstr(base)})"
    if base.lower() != d.lower() and not re.match(r"^(?:'|\(|-?\d)", base) and "(" not in base:
        rep.warn(f"{where}: 默认值强转 {d} -> {base}，请确认目标类型")
    return base


# --------------------------------------------------------------------------- 表达式 / DML
def conv_expr(s: str) -> str:
    """剥 :: 强转，双引号标识符 -> 反引号。"""
    prev = None
    while prev != s:
        prev = s
        s = CAST_RE.sub("", s)
    return DQ_IDENT_RE.sub(lambda m: bt(m.group(1)), s)


# PG 专有构造：MySQL 无对应，整条语句不产出（写入 _excluded_pg_statements.sql）
# 一律按单词边界匹配，避免 `\nON CONFLICT`、`_interval` 这类漏判/误判。
UNSUPPORTED = [
    (r"\bunnest\b", "数组展开函数无对应"),
    (r"\bgenerate_series\b", "集合返回函数无对应"),
    (r"\blateral\b", "LATERAL 连接无对应"),
    (r"\breturning\b", "MySQL 无 RETURNING"),
    (r"\bdistinct\s+on\b", "需改为 ROW_NUMBER() 窗口或 GROUP BY"),
    (r"\barray_agg\b", "需改为 JSON_ARRAYAGG"),
    (r"\bstring_agg\b", "需改为 GROUP_CONCAT"),
    (r"\bjsonb_", "JSONB 函数族需改 JSON_*"),
    (r"\bto_jsonb\b", "需改为逐列 JSON_OBJECT"),
    (r"\bdate_trunc\b", "需改为 DATE_FORMAT / 手工截断"),
    (r"\binterval\s+'", "PG 间隔字面量需改 DATE_ADD/INTERVAL 语法"),
    (r"\bto_timestamp\(", "需改为 STR_TO_DATE / UNIX_TIMESTAMP"),
    (r"\bat\s+time\s+zone\b", "MySQL DATETIME 无时区语义"),
]


VALUES_CTOR_RE = re.compile(r"\(\s*VALUES\b", re.I)


def rewrite_values_ctor(s: str, rep: Report, where: str) -> str:
    """PG 的 FROM (VALUES (...),(...)) AS v(c1,c2) 表构造器 -> UNION ALL 派生表。

    MySQL 8.0.28 的 FROM 子句不接受 VALUES 表构造器（8.0.19 才有派生表列清单，
    但 VALUES 构造器至今未支持），只能拆成 SELECT ... UNION ALL SELECT ...。
    """
    while True:
        m = VALUES_CTOR_RE.search(s)
        if not m:
            return s
        inner, close = _scan_balanced(s, m.start())
        # PG 语法是 (VALUES row, row)，关键字在括号内
        inner = re.sub(r"^\s*VALUES\b\s*", "", inner, count=1, flags=re.I)
        am = re.match(r"\s*AS\s+([`\w$]+)\s*\(([^)]*)\)", s[close + 1:], re.I)
        if not am:
            rep.error(f"{where}: VALUES 表构造器缺 `AS 别名(列清单)`，无法自动改写")
            return s
        cols = [bt(unbt(c.strip())) for c in split_top(am.group(2))]
        rows: list[list[str]] = []
        for row in split_top(inner):
            row = row.strip()
            if not (row.startswith("(") and row.endswith(")")):
                rep.error(f"{where}: VALUES 行不是括号元组：{row[:40]}")
                return s
            vals = [v.strip() for v in split_top(row[1:-1])]
            if len(vals) != len(cols):
                rep.error(f"{where}: VALUES 行数与列清单不符（{len(vals)} vs {len(cols)}）")
                return s
            rows.append(vals)
        if not rows:
            rep.error(f"{where}: VALUES 表构造器无数据行")
            return s
        for i, c in enumerate(cols):
            if re.fullmatch(r"NULL", rows[0][i], re.I) and any(
                    not re.fullmatch(r"NULL", r[i], re.I) for r in rows[1:]):
                rep.warn(f"{where}: 列 {c} 首行为 NULL，UNION ALL 派生列类型可能过窄，需人工加 CAST")
        parts = ["SELECT " + ", ".join(f"{v} AS {c}" for v, c in zip(rows[0], cols))]
        parts += ["SELECT " + ", ".join(r) for r in rows[1:]]
        s = s[:m.start()] + "(" + " UNION ALL ".join(parts) + f") AS {bt(unbt(am.group(1)))}" + s[close + 1 + am.end():]


UPSERT_RE = re.compile(r"\bON\s+CONFLICT\b", re.I)


def conv_upsert(s: str, rep: Report, where: str) -> str:
    """PG 的 ON CONFLICT 改写为 MySQL 等价的 INSERT IGNORE / ON DUPLICATE KEY UPDATE。

    种子数据全靠它保持幂等，不能整条丢弃。DO NOTHING 丢掉冲突目标后按任意唯一键忽略，
    对唯一键很少的种子表语义等价（宽松方向：不会报错，只会少覆盖）。
    """
    m = UPSERT_RE.search(s)
    if not m:
        return s
    tail = s[m.start():]
    dn = re.match(r".*?\bDO\s+NOTHING\b", tail, re.I | re.S)
    if dn:
        rep.note(f"{where}: ON CONFLICT DO NOTHING -> INSERT IGNORE（冲突判定放宽到任意唯一键）")
        head = re.sub(r"^INSERT\s+INTO", "INSERT IGNORE INTO", s[:m.start()], count=1, flags=re.I)
        return head + tail[dn.end():]
    mu = re.match(r"(?P<head>.*?)\bDO\s+UPDATE\s+SET\b(?P<set>.*)$", tail, re.I | re.S)
    if not mu:
        rep.error(f"{where}: ON CONFLICT 子句形态未识别，需人工改写")
        return s
    if re.search(r"\bWHERE\b", mu.group("set"), re.I):
        rep.error(f"{where}: DO UPDATE SET ... WHERE（部分更新）MySQL 无对应，需人工加条件")
        return s
    if re.search(r"\bEXCLUDED\s*\.\s*\*|\bON\s+CONFLICT\b", mu.group("set"), re.I):
        rep.error(f"{where}: DO UPDATE SET 含 EXCLUDED.* 或嵌套 ON CONFLICT，需人工改写")
        return s
    new_set = re.sub(r"\bEXCLUDED\s*\.\s*([`\"\w]+)", lambda x: f"VALUES({x.group(1)})",
                     mu.group("set"), flags=re.I)
    rep.note(f"{where}: ON CONFLICT DO UPDATE SET -> ON DUPLICATE KEY UPDATE")
    return s[:m.start()] + "ON DUPLICATE KEY UPDATE" + new_set


def conv_dml(stmt: str, rep: Report, where: str) -> str | None:
    s = conv_upsert(stmt, rep, where)
    low = s.lower()
    for pat, why in UNSUPPORTED:
        m = re.search(pat, low)
        if m:
            rep.warn(f"{where}: 含 PG 构造 `{m.group(0).strip()}`（{why}），本条不产出")
            return None
    s = conv_expr(s)
    s = rewrite_values_ctor(s, rep, where)
    s = dbl_bs(s)
    s = re.sub(r"(?<![\w'])\btrue\b(?![\w'])", "1", s, flags=re.I)
    s = re.sub(r"(?<![\w'])\bfalse\b(?![\w'])", "0", s, flags=re.I)
    s = re.sub(r"\bto_char\s*\(", "DATE_FORMAT(", s, flags=re.I)
    if "||" in s:
        rep.warn(f"{where}: 仍含 `||`，MySQL 默认当逻辑或，需人工确认改 CONCAT")
    return s.rstrip(";").rstrip() + ";"


def dml_db(stmt: str, job: Job) -> str:
    """DML 归属 database：按目标表（含分区子表归并）查已登记对象。"""
    m = re.match(r"(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM|REPLACE\s+INTO)\s+", stmt, re.I)
    if not m:
        return "public"
    rest = stmt[m.end():]
    qualified = bool(re.match(r"\s*" + IDENT.format(tag="a") + r"\s*\.", rest, re.I))
    fq = match_fq(rest)
    if not fq:
        job.rep.error(f"DML 目标表无法解析：{rest[:60]}")
        return "public"
    schema, name = (fq[0], fq[1]) if qualified else ("public", fq[1])
    cand = f"{schema}.{name}"
    if cand in job.tables:
        return schema
    mc = PART_CHILD_RE.match(name)
    if mc and f"{schema}.{mc.group('p')}" in job.tables:
        return schema
    job.rep.error(f"DML 目标表 {cand} 未在本批次建表，无法归入 database")
    return schema


# --------------------------------------------------------------------------- 解析：表
def parse_col_def(p: str, tbl: Table, job: Job) -> Col | None:
    """解析一条列定义（不含表级约束），返回 Col 并把内联 FK 挂到 job.fks。"""
    rep = job.rep
    m = re.match(IDENT.format(tag="col") + r"\s+(?P<rest>.*)$", p, re.S | re.I)
    if not m:
        rep.error(f"{tbl.fq}: 无法解析列定义 {p[:110]}")
        return None
    col = Col(name=m.group("colq") or m.group("col"))
    rest = m.group("rest").strip()
    tm = re.match(r"^(?P<type>.*?)(?=" + COL_TAIL + r"|\s*$)", rest, re.S | re.I)
    col.pg_type = tm.group("type").strip() if tm else rest
    serial = SERIAL_TYPES.get(col.pg_type.lower())
    if serial:
        col.my_type, col.auto_inc = serial
    else:
        col.my_type = conv_type(col.pg_type, f"{tbl.fq}.{col.name}", rep)
    col.notnull = bool(re.search(r"\bNOT\s+NULL\b", rest, re.I))
    if re.search(r"\bPRIMARY\s+KEY\b", rest, re.I):
        tbl.constraints.append("PRIMARY KEY (" + col.name + ")")
    if re.search(r"\bUNIQUE\b", rest, re.I) and not re.search(r"\bPRIMARY\s+KEY\b", rest, re.I):
        tbl.constraints.append("UNIQUE (" + col.name + ")")
    if re.search(r"\bGENERATED\s+(?:ALWAYS|BY\s+DEFAULT)\s+AS\s+IDENTITY\b", rest, re.I):
        col.auto_inc = True
    if col.auto_inc:
        tbl.auto_inc_cols.append(col.name)
    dm = DEFAULT_RE.search(rest)
    if dm and not col.auto_inc:
        val = dm.group("v").strip()
        if "nextval(" in val.lower():
            col.auto_inc = True
            tbl.auto_inc_cols.append(col.name)
        else:
            col.default = conv_default(val, col.my_type, f"{tbl.fq}.{col.name}", rep)
    gm = re.search(r"GENERATED\s+ALWAYS\s+AS\s*\((?P<e>.*?)\)\s*(?P<mode>STORED|VIRTUAL)", rest, re.I | re.S)
    if gm:
        mode = "STORED" if gm.group("mode").upper() == "STORED" else "VIRTUAL"
        col.generated = f"GENERATED ALWAYS AS ({conv_expr(gm.group('e')).strip()}) {mode}"
    _take_inline_fk(rest, tbl, col, job)
    return col


def _fk_target(spec: str) -> tuple[str, str] | None:
    """'"s"."t"' / s.t / `t` -> (s, t)；无前缀沿用调用方 schema（由参数传入）。"""
    r = match_fq(spec, default_schema="")
    if not r:
        return None
    return r[0], r[1]


def fk_clause(name: str, cols: str, spec: str, own_schema: str, rep: Report) -> str | None:
    """由 PG 的 REFERENCES 片段生成 MySQL ADD CONSTRAINT 子句。"""
    fm = re.match(r"(?P<target>.*?)\s*\((?P<rc>[^)]*)\)(?P<on>.*)$", spec, re.S | re.I)
    if not fm:
        rep.error(f"REFERENCES 片段无法解析：{spec[:80]}")
        return None
    tgt = _fk_target(fm.group("target"))
    if not tgt:
        rep.error(f"REFERENCES 目标无法解析：{fm.group('target')[:60]}")
        return None
    ref_schema, ref_table = tgt
    if not ref_schema:
        ref_schema = own_schema
    on = re.sub(r"\s+", " ", fm.group("on") or "").strip()
    on = re.sub(r"\bMATCH\s+(FULL|PARTIAL|SIMPLE)\b", "", on, flags=re.I).strip()
    on = re.sub(r"\bNOT\s+VALID\b", "", on, flags=re.I).strip()
    return (f"ADD CONSTRAINT {bt(name)} FOREIGN KEY ({_fk_cols(cols)}) "
            f"REFERENCES {bt(ref_schema)}.{bt(ref_table)} ({_fk_cols(fm.group('rc'))})"
            + (f" {on}" if on else ""))


def _fk_cols(s: str) -> str:
    return ", ".join(bt(unbt(strip_quotes(x))) for x in split_top(s) if x.strip())


def _take_inline_fk(rest: str, tbl: Table, col: Col, job: Job) -> None:
    """剥出列内联 REFERENCES：MySQL 需写成表级约束，且延后 ALTER 阶段创建（避免建表顺序死锁）。"""
    m = re.search(r"\bREFERENCES\b\s*(?P<spec>.*)$", rest, re.I | re.S)
    if not m:
        return
    name = f"{tbl.name}_{col.name}_fkey"
    clause = fk_clause(name, col.name, m.group("spec").strip(), tbl.schema, job.rep)
    if clause:
        job.fks.append((tbl.fq, clause))


def parse_table(stmt: str, job: Job) -> None:
    rep = job.rep
    m = re.match(r"CREATE (?:GLOBAL TEMPORARY |LOCAL TEMPORARY |UNLOGGED )?TABLE (?:IF NOT EXISTS )?"
                 + IDENT.format(tag="schema") + r"\s*\.\s*" + IDENT.format(tag="name") + r"\s*\(",
                 stmt, re.S | re.I)
    if not m:
        rep.error(f"无法解析 CREATE TABLE：{stmt[:140]}")
        return
    tbl = Table(schema=m.group("schemaq") or m.group("schema") or "public",
                name=m.group("nameq") or m.group("name"))
    body, close = _scan_balanced(stmt, m.end() - 1)
    tail = stmt[close + 1:].strip()
    prev = job.tables.get(tbl.fq)

    pm = re.search(r"PARTITION BY RANGE\s*\(\s*" + IDENT.format(tag="pc") + r"\s*\)", tail, re.I)
    if pm:
        tbl.partition_col = pm.group("pcq") or pm.group("pc")
    elif tail:
        rep.error(f"{tbl.fq}: 未识别的表尾子句 {tail[:100]}")

    for piece in split_top(body):
        p = piece.strip()
        if not p:
            continue
        if re.match(r"(?:CONSTRAINT\s|PRIMARY KEY|UNIQUE\s*\(|FOREIGN KEY|CHECK\s*\()", p, re.I):
            tbl.constraints.append(p)
            continue
        col = parse_col_def(p, tbl, job)
        if col:
            tbl.cols.append(col)

    if len(tbl.auto_inc_cols) > 1:
        rep.error(f"{tbl.fq}: {tbl.auto_inc_cols} 多列自增，MySQL 每表只允许一个 AUTO_INCREMENT，"
                  f"且必须是索引首列——需人工改主键")
    if prev:
        # 同名表重复 CREATE（后续版本重建）：保留先前拿到的注释与分区定义
        for c in tbl.cols:
            pc = prev.col(c.name)
            if pc and pc.comment and not c.comment:
                c.comment = pc.comment
        tbl.comment = tbl.comment or prev.comment
        tbl.partition_col = tbl.partition_col or prev.partition_col
        tbl.partitions = tbl.partitions or prev.partitions
        tbl.needs_manual = tbl.needs_manual or prev.needs_manual
        tbl.constraints = prev.constraints + tbl.constraints
    target = job.ensure(tbl.schema, tbl.name)
    target.cols = tbl.cols
    target.constraints = tbl.constraints
    target.partition_col = tbl.partition_col
    target.auto_inc_cols = tbl.auto_inc_cols


def parse_partition_child(stmt: str, job: Job) -> None:
    rep = job.rep
    m = re.match(r"CREATE (?:UNLOGGED )?TABLE (?:IF NOT EXISTS )?" + IDENT.format(tag="cs")
                 + r"(?:\s*\.\s*" + IDENT.format(tag="cn") + r")?"
                 + r"\s+PARTITION OF\s+" + IDENT.format(tag="ps") + r"(?:\s*\.\s*" + IDENT.format(tag="pn") + r")?"
                 + r"\s*(?P<spec>.*)$", stmt, re.S | re.I)
    if not m:
        rep.error(f"无法解析 PARTITION OF：{stmt[:140]}")
        return
    # `PARTITION OF "t"` / `CREATE TABLE "t"` 只命中第一个标识符组
    child = m.group("cnq") or m.group("cn") or m.group("csq") or m.group("cs")
    ps = m.group("psq") or m.group("ps")
    pn = m.group("pnq") or m.group("pn")
    # `PARTITION OF "public"."t"` 命中 ps/pn；裸 `PARTITION OF "t"` 只命中 ps
    if pn is None:
        parent_schema, parent_name = "public", ps
    else:
        parent_schema, parent_name = ps, pn
    parent = job.tables.get(f"{parent_schema}.{parent_name}")
    if not parent:
        rep.error(f"分区子表 {child} 的主表 {parent_schema}.{parent_name} 未找到（分区定义丢失）")
        return
    spec = m.group("spec").strip()
    upper: str | None = None
    if not re.search(r"\bDEFAULT\b", spec, re.I):
        um = re.search(r"TO\s*\(\s*('(?:[^']|'')*'|MINVALUE|MAXVALUE)\s*\)", spec, re.I)
        if not um:
            rep.error(f"分区 {child} 边界无法解析：{spec[:100]}")
            return
        if um.group(1).upper() not in ("MINVALUE", "MAXVALUE"):
            upper = partition_bound(lit_value(um.group(1)))
            if not re.match(r"^\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2}:\d{2})?$", upper):
                rep.error(f"分区 {child} 上界 `{upper}` 不是日期/时间字面量，"
                          f"MySQL RANGE COLUMNS 无法承接——需人工确认分区列类型")
                return
    if child not in [c for c, _ in parent.partitions]:
        parent.partitions.append((child, upper))
        rep.note(f"分区 {parent.fq} <- {child} 折叠进主表")


def partition_bound(v: str) -> str:
    """PG 分区上界（'2026-09-01 00:00:00+08'）-> MySQL RANGE COLUMNS 可用的字面量。"""
    v = re.sub(r"\s*[+-]\d{2}(?::?\d{2})?$", "", v.strip())     # 去掉时区后缀
    return v[:10] if v.endswith("00:00:00") else v


# --------------------------------------------------------------------------- 解析：索引
def parse_index(stmt: str, job: Job) -> Idx | None:
    """CREATE [UNIQUE] INDEX n ON [ONLY] [schema.]t [USING m] (cols) [WITH (...)] [TABLESPACE] [WHERE ...]"""
    rep = job.rep
    head = re.sub(r"\bON\s+ONLY\b", "ON", stmt, flags=re.I)
    m = re.match(r"CREATE (?P<u>UNIQUE )?INDEX (?:CONCURRENTLY )?(?:IF NOT EXISTS )?"
                 + IDENT.format(tag="n") + r"\s+ON\s+(?:ONLY\s+)?" + IDENT.format(tag="s")
                 + r"(?:\s*\.\s*" + IDENT.format(tag="t") + r")?(?P<tail>.*)$", head, re.S | re.I)
    if not m:
        rep.error(f"无法解析索引：{stmt[:140]}")
        return None
    name = m.group("nq") or m.group("n")
    if m.group("t") is None:                      # 只有裸表名：整段标识符在 s 组里
        schema, table = "public", m.group("sq") or m.group("s")
    else:
        schema, table = m.group("sq") or m.group("s"), m.group("tq") or m.group("t")
    tail = m.group("tail")
    pos = m.start("tail")
    using = re.match(r"\s*USING\s+(\w+)", tail, re.I)
    ops = using.group(1).lower() if using else "btree"
    open_at = head.index("(", pos + (using.end() if using else 0))
    cols, close = _scan_balanced(head, open_at)
    rest = head[close + 1:].strip()
    if ops in ("gin", "gist", "brin"):
        job.excluded.append((f"{ops.upper()} 索引 MySQL 无对应实现", stmt))
        rep.warn(f"索引 {name} ({schema}.{table}): {ops.upper()} 索引已丢弃——"
                 f"如确有查询依赖需改生成列 + 普通索引或 FULLTEXT")
        return None
    if ops == "hash":
        rep.note(f"索引 {name}: hash 索引在 InnoDB 上等价 B-Tree，按普通索引产出")
    if rest and not re.match(r"^(WHERE|WITH|TABLESPACE)\b", rest, re.I):
        rep.error(f"索引 {name}: 尾部子句未识别 {rest[:60]}")
    wm = re.search(r"\bWHERE\b", rest, re.I)
    if wm:
        rep.note(f"索引 {name}: 丢弃部分索引条件 `{rest[wm.start():][:60].strip()}`"
                 "（MySQL 不支持部分索引，仅增大索引体积，不影响查询正确性）")
    return Idx(name=name, schema=schema, table=table,
               cols_raw=re.sub(r"\s+", " ", cols), unique=bool(m.group("u")))


def normalize_idx_col(part: str, idx: Idx, rep: Report) -> str | None:
    """把 PG 索引项转成裸列名；表达式索引返回 None。"""
    p = part.strip()
    p = re.sub(r"\s+(?:ASC|DESC)\b", "", p, flags=re.I)
    p = re.sub(r"\s+NULLS\s+(?:FIRST|LAST)\b", "", p, flags=re.I)
    p = re.sub(r"\s+(?:text|varchar|bpchar)_pattern_ops\b", "", p, flags=re.I)
    p = re.sub(r"\s+COLLATE\s+\"[^\"]+\"", "", p, flags=re.I)
    p = p.strip()
    if p.startswith("("):
        inner = p[1:p.rindex(")")] if p.endswith(")") else p[1:]
        m = re.match(r"\s*" + IDENT.format(tag="c") + r"\s*$", CAST_RE.sub("", inner), re.I)
        if m:
            rep.note(f"索引 {idx.name}: 表达式 `{inner.strip()[:40]}` 取其列部分")
            return m.group("cq") or m.group("c")
        rep.error(f"索引 {idx.name}: 表达式列 `{p[:60]}` MySQL 无对应——"
                  f"需人工加 GENERATED 生成列后改索引列为该列")
        return None
    m = re.match(r"\s*" + IDENT.format(tag="c") + r"\s*$", p, re.I)
    if not m:
        rep.error(f"索引 {idx.name}: 无法解析索引列 `{p[:60]}`")
        return None
    return m.group("cq") or m.group("c")


def idx_cols(idx: Idx, tbl: Table, job: Job) -> str:
    rep = job.rep
    out: list[str] = []
    for part in split_top(idx.cols_raw):
        if not part.strip():
            continue
        name = normalize_idx_col(part, idx, rep)
        if name is None:
            continue
        c = tbl.col(name)
        if c is None:
            if tbl.manual or tbl.needs_manual:
                rep.warn(f"索引 {idx.name} 挂在人工 DDL 对象 {tbl.fq} 上，"
                         f"若 `{name}` 是 TEXT 需在前缀长度上手工确认")
            elif tbl.cols:
                rep.error(f"索引 {idx.name}: 列 {tbl.fq}.{name} 不存在（列名拼写或被 DROP）")
            out.append(bt(name))
            continue
        name = c.name                       # 用建表时的实际大小写（MySQL 列名不敏感，但保持整齐）
        if c.my_type.startswith(("TEXT", "BLOB", "JSON")):
            if idx.unique:
                rep.error(f"索引 {idx.name}: UNIQUE 落在 {tbl.fq}.{name}({c.my_type}) 上，"
                          f"MySQL 前缀索引只按前 {TEXT_PREFIX} 字符判重，唯一语义会变——必须人工定长度")
            out.append(f"{bt(name)}({TEXT_PREFIX})")
            rep.warn(f"索引 {idx.name}: {tbl.fq}.{name} 为 {c.my_type}，已加前缀 {TEXT_PREFIX}")
        else:
            out.append(bt(name))
    return ", ".join(out)


def attach_index(job: Job, idx: Idx) -> None:
    """分区子表上的索引（PG dump 会逐个分区导出）归并回主表，并按列去重。"""
    fq = f"{idx.schema}.{idx.table}"
    if fq not in job.tables:
        m = PART_CHILD_RE.match(idx.table)
        if m and f"{idx.schema}.{m.group('p')}" in job.tables:
            job.rep.note(f"索引 {idx.name}: 分区子表 {idx.table} 归并到主表 {m.group('p')}")
            idx.table = m.group("p")
        else:
            job.rep.error(f"索引 {idx.name} 的表 {fq} 未在本批次建表，无法定位")
            return
    norm = re.sub(r"[`\"\s]", "", idx.cols_raw).lower()
    for ex in job.indexes:
        if (ex.schema, ex.table, ex.unique, re.sub(r"[`\"\s]", "", ex.cols_raw).lower()) == \
           (idx.schema, idx.table, idx.unique, norm):
            job.rep.note(f"索引 {idx.name} 与已登记的 {ex.name} 列相同（分区级重复），跳过")
            return
    job.indexes.append(idx)


# --------------------------------------------------------------------------- 解析：注释 / ALTER
def resolve_tbl(job: Job, schema: str, name: str) -> Table | None:
    """按名取表；分区子表（PG dump 会逐分区导出 COMMENT/INDEX）归并回主表。"""
    tbl = job.tables.get(f"{schema}.{name}")
    if tbl:
        return tbl
    m = PART_CHILD_RE.match(name)
    if m:
        base = job.tables.get(f"{schema}.{m.group('p')}")
        if base:
            return base
    return None


def parse_comment(stmt: str, job: Job) -> None:
    rep = job.rep
    m = re.match(r"COMMENT ON COLUMN\s+" + IDENT.format(tag="s") + r"\s*\.\s*" + IDENT.format(tag="t")
                 + r"\s*\.\s*" + IDENT.format(tag="c") + r"\s+IS\s+(?P<v>'(?:''|[^'])*'|NULL)",
                 stmt, re.S | re.I)
    if m:
        schema = m.group("sq") or m.group("s")
        key = f"{schema}.{m.group('tq') or m.group('t')}"
        col_name = m.group("cq") or m.group("c")
        tbl = resolve_tbl(job, schema, m.group("tq") or m.group("t"))
        if not tbl:
            rep.error(f"COMMENT ON {key}.{col_name} 目标表不存在，注释无处可挂")
            return
        col = tbl.col(col_name)
        if col:
            col.comment = lit_value(m.group("v"))
        else:
            rep.error(f"COMMENT ON {key}.{col_name} 列未找到")
        return
    m = re.match(r"COMMENT ON TABLE\s+" + IDENT.format(tag="s") + r"\s*\.\s*" + IDENT.format(tag="t")
                 + r"\s+IS\s+(?P<v>'(?:''|[^'])*'|NULL)", stmt, re.S | re.I)
    if m:
        schema = m.group("sq") or m.group("s")
        name = m.group("tq") or m.group("t")
        tbl = resolve_tbl(job, schema, name)
        if tbl:
            tbl.comment = tbl.comment or lit_value(m.group("v"))
        else:
            rep.note(f"COMMENT ON TABLE {schema}.{name} 目标不存在，已忽略")
        return
    rep.note(f"忽略 COMMENT ON（其他对象）：{stmt[:70]}")


def parse_alter_table(stmt: str, job: Job) -> None:
    rep = job.rep
    m = re.match(r"ALTER TABLE\s+(?:IF\s+EXISTS\s+)?(?:ONLY\s+)?" + IDENT.format(tag="s")
                 + r"(?:\s*\.\s*" + IDENT.format(tag="t") + r")?\s*(?P<act>.*)$", stmt, re.S | re.I)
    if not m:
        rep.error(f"无法解析 ALTER TABLE：{stmt[:140]}")
        return
    schema = m.group("s") or m.group("sq") or "public"
    if m.group("t") is None:                      # 只有裸表名：整段标识符在 s 组里
        schema, name = "public", m.group("sq") or m.group("s")
    else:
        name = m.group("tq") or m.group("t")
    fq = f"{schema}.{name}"
    tbl = job.tables.get(fq)
    if tbl is None:
        mc = PART_CHILD_RE.match(name)
        if mc and f"{schema}.{mc.group('p')}" in job.tables:
            rep.note(f"{fq}: 分区子表 ALTER 折叠到主表 {mc.group('p')}")
            tbl = job.tables[f"{schema}.{mc.group('p')}"]
    if tbl is None:
        rep.note(f"ALTER TABLE {fq} 的目标表不在本批次，改动延后为独立 ALTER 语句")
    for act in split_top(m.group("act")):
        apply_alter(job, tbl, schema, name, act.strip())


def apply_alter(job: Job, tbl: Table | None, schema: str, name: str, act: str) -> None:
    rep = job.rep
    where = f"{schema}.{name}"
    if not act:
        return
    low = act.lower()
    if low.startswith(("owner to", "set with", "set (", "set tablespace", "reset", "attach partition",
                       "detach partition", "set schema")):
        rep.note(f"ALTER {where}: 跳过 PG 专有子句 `{act[:50]}`")
        return
    tm = re.match(r"enable\s+(?:always\s+|replica\s+|origin\s+)?trigger\b", act, re.I)
    if tm or re.match(r"disable\s+trigger", act, re.I):
        rep.note(f"ALTER {where}: 跳过触发器启停（MySQL 触发器由再生器统一创建）")
        return
    if re.match(r"(?:not\s+)?valid\s+constraint|validate\s+constraint", low):
        rep.note(f"ALTER {where}: 跳过约束校验状态 `{act[:50]}`")
        return

    m = re.match(r"ADD\s+CONSTRAINT\s+" + IDENT.format(tag="n") + r"\s+(?P<body>.*)$", act, re.S | re.I)
    if m:
        cname = unbt(strip_quotes(m.group("n")))
        add = emit_constraint("CONSTRAINT " + m.group("n") + " " + m.group("body"), tbl, schema, name, job)
        if not add:
            return
        if "foreign key" in add.lower():
            if tbl:
                job.fks.append((tbl.fq, add))
            else:
                job.alters.append((schema, idempotent_ddl(
                    "fk", name, cname, f"ALTER TABLE {bt(schema)}.{bt(name)} {add}")))
            return
        if tbl:
            tbl.constraints.append(add)
        else:
            job.alters.append((schema, f"ALTER TABLE {bt(schema)}.{bt(name)} ADD {add};"))
        return
    m = re.match(r"DROP\s+CONSTRAINT\s+" + IDENT.format(tag="n"), act, re.I)
    if m:
        cname = m.group("nq") or m.group("n")
        job.alters.append((schema, f"ALTER TABLE {bt(schema)}.{bt(name)} DROP CONSTRAINT {bt(cname)};"))
        return

    m = re.match(r"DROP\s+COLUMN\s+(?:IF\s+EXISTS\s+)?" + IDENT.format(tag="c"), act, re.I | re.S)
    if m:
        col_name = m.group("cq") or m.group("c")
        if tbl and tbl.col(col_name):
            tbl.cols = [c for c in tbl.cols if c.name != col_name]
            job.dropped_cols.add(col_name.lower())
        else:
            job.alters.append((schema, f"ALTER TABLE {bt(schema)}.{bt(name)} DROP COLUMN {bt(col_name)};"))
        return
    m = re.match(r"ADD\s+COLUMN\s+(?:IF\s+NOT\s+EXISTS\s+)?" + IDENT.format(tag="c")
                 + r"\s+(?P<def>.*)$", act, re.S | re.I)
    if m:
        col_name = m.group("cq") or m.group("c")
        decl = m.group("def").strip()
        target = tbl or Table(schema=schema, name=name, manual="-")
        col = parse_col_def(bt(col_name) + " " + decl, target, job)
        if not col:
            return
        if tbl and not tbl.col(col_name):
            tbl.cols.append(col)
        else:
            frag = col_frag(col, rep, alter=True)
            job.alters.append((schema, f"ALTER TABLE {bt(schema)}.{bt(name)} ADD COLUMN {frag};"))
        return

    m = re.match(r"ALTER\s+COLUMN\s+" + IDENT.format(tag="c") + r"\s+(?P<rest>.*)$", act, re.S | re.I)
    if m:
        col_name = m.group("cq") or m.group("c")
        rest = m.group("rest").strip()
        col = tbl.col(col_name) if tbl else None
        rl = rest.lower()
        if rl.startswith("drop default"):
            if col:
                col.default = None
            else:
                job.alters.append((schema, f"ALTER TABLE {bt(schema)}.{bt(name)} "
                                           f"ALTER COLUMN {bt(col_name)} DROP DEFAULT;"))
            return
        if rl.startswith("set default"):
            val = rest[len("set default"):].strip()
            if "nextval(" in val.lower():
                if col:
                    col.auto_inc = True
                    if col_name not in tbl.auto_inc_cols:
                        tbl.auto_inc_cols.append(col_name)
                    col.default = None
                rep.note(f"{where}.{col_name}: nextval 默认值 -> AUTO_INCREMENT（建表语句内产出）")
                return
            if col:
                col.default = conv_default(val, col.my_type, f"{where}.{col_name}", rep)
                return
            job.alters.append((schema, f"ALTER TABLE {bt(schema)}.{bt(name)} "
                                       f"ALTER COLUMN {bt(col_name)} SET DEFAULT {val};"))
            return
        if rl.startswith(("set not null", "drop not null")):
            want = rl.startswith("set not null")
            if col:
                col.notnull = want
            else:
                job.alters.append((schema, f"ALTER TABLE {bt(schema)}.{bt(name)} "
                                           f"ALTER COLUMN {bt(col_name)} "
                                           f"{'SET NOT NULL' if want else 'DROP NOT NULL'};"))
            return
        if rl.startswith("add generated"):
            if col:
                col.auto_inc = True
                if col_name not in tbl.auto_inc_cols:
                    tbl.auto_inc_cols.append(col_name)
            return
        if rl.startswith(("set data type", "type ")):
            t = re.sub(r"^(?:set\s+data\s+type|type)\s+", "", rest, flags=re.I)
            t = re.split(r"\s+USING\b", t, flags=re.I)[0].strip()
            my = conv_type(t, f"{where}.{col_name}", rep)
            if col:
                col.my_type = my
            else:
                job.alters.append((schema, f"ALTER TABLE {bt(schema)}.{bt(name)} "
                                           f"MODIFY COLUMN {bt(col_name)} {my};"))
            return
        rep.error(f"ALTER {where}.{col_name}: 未识别的列改动 `{rest[:80]}`")
        return
    rep.error(f"ALTER {where}: 未识别的子命令 `{act[:110]}`")


# --------------------------------------------------------------------------- 生成
def col_frag(c: Col, rep: Report, alter: bool = False) -> str:
    frag = [bt(c.name), c.my_type or "TEXT"]
    if c.generated:
        frag.append(c.generated)
    elif c.auto_inc:
        frag += ["NOT NULL", "AUTO_INCREMENT"]
    else:
        frag += ["NOT NULL"] if c.notnull else ["NULL"]
        if c.default is not None:
            frag += [f"DEFAULT {c.default}"]
    if c.comment:
        frag += [f"COMMENT '{esc(c.comment)}'"]
    return " ".join(frag)


def emit_constraint(con: str, tbl: Table | None, schema: str, name: str, job: Job) -> str:
    """把一条 PG 表级约束转成 MySQL 片段。

    FOREIGN KEY 返回 `ADD CONSTRAINT ...`（延后执行）；其余返回 CREATE TABLE 内联片段。
    出错时记 ERROR 并返回 ""。
    """
    rep = job.rep
    s = re.sub(r"\s+", " ", con.strip().rstrip(","))
    own = tbl.schema if tbl else schema
    if m := re.match(r"PRIMARY KEY\s*\((?P<c>.*)\)$", s, re.I | re.S):
        cols = [unbt(strip_quotes(x)) for x in split_top(m.group("c")) if x.strip()]
        if tbl and tbl.partition_col and tbl.partition_col not in cols:
            rep.error(f"{tbl.fq}: 分区键 {tbl.partition_col} 不在主键内，MySQL 要求分区列必须进"
                      f"每个唯一键——需人工确认主键组合")
        return "PRIMARY KEY (" + ", ".join(bt(x) for x in cols) + ")"
    if m := re.match(r"CONSTRAINT\s+(?P<n>\S+)\s+UNIQUE(?:\s+NULLS\s+\w+)?\s*\((?P<c>.*)\)$", s, re.I | re.S):
        cols = [unbt(strip_quotes(x)) for x in split_top(m.group("c")) if x.strip()]
        return (f"UNIQUE KEY {bt(m.group('n').strip(chr(34)))} ("
                + ", ".join(bt(x) for x in cols) + ")")
    if m := re.match(r"UNIQUE\s*\((?P<c>.*)\)$", s, re.I | re.S):
        cols = ", ".join(bt(unbt(strip_quotes(x))) for x in split_top(m.group("c")) if x.strip())
        return f"UNIQUE KEY ({cols})"
    if m := re.match(r"(?:CONSTRAINT\s+(?P<n>\S+)\s+)?FOREIGN KEY\s*\((?P<c>.*?)\)\s+REFERENCES\s+(?P<spec>.*)$",
                     s, re.I | re.S):
        cname = unbt(strip_quotes(m.group("n") or "")) or f"{name}_{unbt(strip_quotes(m.group('c')))}_fkey"
        return fk_clause(cname, m.group("c"), m.group("spec"), own, rep) or ""
    if m := re.match(r"(?:CONSTRAINT\s+(?P<n>\S+)\s+)?CHECK\s*\((?P<c>.*)\)$", s, re.I | re.S):
        cname = unbt(strip_quotes(m.group("n") or "")) or f"{name}_chk"
        return f"CONSTRAINT {bt(cname)} CHECK ({conv_expr(m.group('c')).strip()})"
    rep.error(f"{own}.{name}: 未识别约束 {s[:110]}")
    return ""


def pk_cols(tbl: Table) -> set[str]:
    """表上主键涉及的列名（小写）。MySQL 要求主键列全部 NOT NULL。"""
    out: set[str] = set()
    for con in tbl.constraints:
        m = re.match(r"(?:CONSTRAINT\s+\S+\s+)?PRIMARY KEY\s*\((?P<c>.*)\)$",
                     re.sub(r"\s+", " ", con.strip()), re.I | re.S)
        if m:
            out |= {unbt(strip_quotes(x)).lower() for x in split_top(m.group("c")) if x.strip()}
    return out


def emit_table(tbl: Table, job: Job) -> str:
    rep = job.rep
    if tbl.manual:
        body = tbl.manual.rstrip()
        return body if body.endswith(";") else body + ";"
    pks = pk_cols(tbl)
    for c in tbl.cols:
        if c.name.lower() in pks and not c.notnull:
            rep.note(f"{tbl.fq}.{c.name}: 主键列自动补 NOT NULL（MySQL 主键不允许 NULL）")
            c.notnull = True
    lines = [f"CREATE TABLE IF NOT EXISTS {bt(tbl.name)} ("]
    items = [col_frag(c, rep) for c in tbl.cols]
    for con in tbl.constraints:
        if re.match(r"(?:CONSTRAINT\s+\S+\s+)?FOREIGN KEY", con, re.I):
            m = re.match(r"(?:CONSTRAINT\s+(?P<n>\S+)\s+)?FOREIGN KEY\s*\((?P<c>.*?)\)\s+REFERENCES\s+(?P<spec>.*)$",
                         re.sub(r"\s+", " ", con.strip()), re.I | re.S)
            if not m:
                rep.error(f"{tbl.fq}: 外键约束无法解析 {con[:90]}")
                continue
            cname = unbt(strip_quotes(m.group("n") or "")) or f"{tbl.name}_fkey"
            clause = fk_clause(cname, m.group("c"), m.group("spec"), tbl.schema, rep)
            if clause:
                job.fks.append((tbl.fq, clause))
            continue
        if tbl.partition_col and re.match(r"(?:CONSTRAINT\s+\S+\s+)?CHECK", con, re.I):
            rep.warn(f"{tbl.fq}: 分区表上的 CHECK 保留，MySQL 分区表支持 CHECK（8.0.16+）")
        frag = emit_constraint(con, tbl, tbl.schema, tbl.name, job)
        if frag:
            items.append(frag)
    if not items:
        rep.error(f"{tbl.fq}: 没有任何列/约束产出")
        items.append("`_ywjg_empty_` TINYINT NOT NULL DEFAULT 0")
    lines.append("  " + ",\n  ".join(items))
    # MySQL 语法顺序：表选项 -> PARTITION 子句 -> 分号
    opts = ["ENGINE=InnoDB", "DEFAULT CHARSET=utf8mb4", "COLLATE=utf8mb4_0900_ai_ci", "ROW_FORMAT=DYNAMIC"]
    if tbl.comment:
        opts.append(f"COMMENT '{esc(tbl.comment)}'")
    close = ") " + " ".join(opts)
    if tbl.partition_col:
        if job.fks and any(fk_tbl == tbl.fq for fk_tbl, _ in job.fks):
            rep.error(f"{tbl.fq}: 分区表上存在外键，MySQL 分区表不支持 FK——需人工去 FK 或去分区")
        if not any(u is None for _, u in tbl.partitions):
            rep.warn(f"{tbl.fq}: 分区无 DEFAULT 兜底分区，超界插入会报错——已补 _pmax")
            tbl.partitions.append((f"{tbl.name}_pmax", None))
        parts = []
        for child, upper in sorted(tbl.partitions, key=lambda x: (x[1] is None, x[1] or "")):
            if upper is None:
                parts.append(f"    PARTITION {bt(child)} VALUES LESS THAN (MAXVALUE)")
            else:
                parts.append(f"    PARTITION {bt(child)} VALUES LESS THAN ('{upper}')")
        close += (f" PARTITION BY RANGE COLUMNS ({bt(tbl.partition_col)}) (\n"
                  + ",\n".join(parts) + "\n)")
    lines.append(close + ";")
    return "\n".join(lines)


def idempotent_ddl(kind: str, table: str, name: str, ddl: str) -> str:
    """用 information_schema 探测后再执行，使 DDL 可重复跑（MySQL 无 CREATE INDEX IF NOT EXISTS）。"""
    if kind == "index":
        q = ("SELECT COUNT(*) FROM information_schema.statistics WHERE table_schema=DATABASE()"
             f" AND table_name={qstr(table)} AND index_name={qstr(name)}")
    else:
        q = ("SELECT COUNT(*) FROM information_schema.table_constraints WHERE constraint_schema=DATABASE()"
             f" AND table_name={qstr(table)} AND constraint_name={qstr(name)}")
    return (f"SET @ywjg_ddl = IF(({q}) > 0, 'SELECT 1', {qstr(ddl)});\n"
            "PREPARE ywjg_s FROM @ywjg_ddl;\nEXECUTE ywjg_s;\nDEALLOCATE PREPARE ywjg_s;")


def manual_order(job: Job) -> list[str]:
    """人工对象（视图/物化视图）排在普通表之后，并按互相引用做稳定拓扑排序。

    PG dump 里视图可以引用后面才建的视图（CREATE OR REPLACE 允许），MySQL 视图必须
    先有依赖对象，所以这里按 DDL 文本里出现的其它人工对象名重排；遇到环保持原序并告警。
    """
    mans = [fq for fq in job.order if job.tables[fq].manual]
    texts = {fq: job.tables[fq].manual for fq in mans}
    deps = {fq: [o for o in mans if o != fq and re.search(r"\b" + re.escape(o) + r"\b", texts[fq])]
            for fq in mans}
    out: list[str] = []
    state: dict[str, int] = {}
    cyclic: set[str] = set()

    def visit(fq: str) -> None:
        if state.get(fq) == 1:
            cyclic.add(fq)
            return
        if state.get(fq) == 2:
            return
        state[fq] = 1
        for d in deps[fq]:
            visit(d)
        state[fq] = 2
        out.append(fq)

    for fq in mans:
        visit(fq)
    for fq in cyclic:
        job.rep.warn(f"人工对象 {fq} 与其他视图互相引用，创建顺序可能失败，需人工拆分")
    return out


SEQ_TABLE_DDL = """-- ==================== public.ywjg_sequence（PG SEQUENCE 等价物） ====================
-- MySQL 没有序列对象。列默认值用的那些已并入 AUTO_INCREMENT，只有被函数/DML 用
-- NEXTVAL() 显式取值的序列需要落成计数表，由 fn_nextval() 递增取值。
CREATE TABLE IF NOT EXISTS `public`.`ywjg_sequence` (
  `name` VARCHAR(128) NOT NULL COMMENT '原 PG 序列全名（schema.seq）',
  `current_value` BIGINT NOT NULL COMMENT '最近一次发出的值',
  `increment_by` INT NOT NULL DEFAULT 1 COMMENT '步长',
  PRIMARY KEY (`name`)
) ENGINE=InnoDB COMMENT='PG SEQUENCE 在 MySQL 的等价物，配合 fn_nextval() 使用';"""


def used_sequences(job: Job) -> list[tuple[str, int, int]]:
    """挑出真正被 NEXTVAL() 引用的序列（其余随列默认值转成 AUTO_INCREMENT）。"""
    text = "\n".join(job.deferred) + "\n" + "\n".join(s for _, s in job.dml)
    names = sorted({re.split(r"::", n)[0].strip().lower()
                    for n in re.findall(r"nextval\s*\(\s*'([^']+)'", text, re.I)})
    out: dict[str, tuple[str, int, int]] = {}
    for n in names:
        fq = n if "." in n else next((s for s in job.seqs if s.endswith("." + n)), f"public.{n}")
        if fq not in job.seqs:
            # PG 基线按「共享函数冗余分发」引用其它服务声明的序列；该行由引用它的函数脚本自行登记
            job.rep.note(f"NEXTVAL('{n}') 的序列不在本批次，交由共享函数脚本登记")
            continue
        if fq in out:      # 同一序列可能被多处 NEXTVAL 以不同写法引用，只登记一次
            continue
        start, inc = job.seqs[fq]
        out[fq] = (fq, start - inc, inc)
    return sorted(out.values())


def emit_sequences(job: Job) -> str:
    seqs = used_sequences(job)
    if not seqs:
        return ""
    rows = ";\n".join(
        f"INSERT IGNORE INTO `public`.`ywjg_sequence` (`name`, `current_value`, `increment_by`)"
        f" VALUES ({qstr(n)}, {v}, {i})" for n, v, i in seqs)
    return SEQ_TABLE_DDL + "\n\n" + rows + ";\n"


def key_members(job: Job) -> dict[str, set[str]]:
    """fq -> 该表所有主键/唯一键涉及的列名（小写）。"""
    out: dict[str, set[str]] = {}
    for fq, tbl in job.tables.items():
        cols = pk_cols(tbl)
        for con in tbl.constraints:
            s = re.sub(r"\s+", " ", con.strip())
            m = re.match(r"(?:CONSTRAINT\s+\S+\s+)?UNIQUE(?:\s+\w+)?\s*\((?P<c>.*)\)$", s, re.I)
            if m:
                cols |= {unbt(strip_quotes(x)).lower()
                         for x in split_top(m.group("c")) if x.strip()}
        out[fq] = cols
    for idx in job.indexes:
        if idx.unique:
            fq = f"{idx.schema}.{idx.table}"
            cols = out.setdefault(fq, set())
            probe = Report()          # 解析失败由 idx_cols 产出时统一报告，此处不重复计数
            for part in split_top(idx.cols_raw):
                name = normalize_idx_col(part, idx, probe)
                if name:
                    cols.add(unbt(strip_quotes(name)).lower())
    return out


def enforce_key_types(job: Job) -> None:
    """主键/唯一键成员若是 TEXT/BLOB/JSON，收窄为 VARCHAR(KEY_TEXT_VARCHAR)。

    MySQL 既不允许 TEXT 进主键（1170），也不允许整列 TEXT 建唯一键（1170 需要前缀）；
    而前缀唯一键只按前 191 字符判重，会静默改变唯一语义。收窄列宽让 MySQL 在写入超长值时
    明确报错（严格模式），唯一性仍是整值判定——比前缀判重更接近 PG 原语义。
    """
    for fq, names in key_members(job).items():
        tbl = job.tables.get(fq)
        if not tbl or tbl.manual:
            continue
        for c in tbl.cols:
            if c.name.lower() in names and c.my_type.startswith(("TEXT", "BLOB", "JSON")):
                job.rep.warn(f"{fq}.{c.name}: 键成员为 {c.my_type}，收窄为 VARCHAR({KEY_TEXT_VARCHAR})"
                             f"（超长值写入将被拒绝，需确认业务值长度）")
                c.my_type = f"VARCHAR({KEY_TEXT_VARCHAR})"


ROW_BUDGET = 60000        # MySQL 单行非 BLOB 硬上限 65535，留余量
_FIXED_BYTES = {"BIGINT": 8, "INT": 4, "SMALLINT": 2, "TINYINT": 1, "MEDIUMINT": 3,
                "DATE": 3, "DATETIME": 8, "TIMESTAMP": 8, "TIME": 8, "DECIMAL": 12,
                "DOUBLE": 8, "FLOAT": 4}


def col_row_bytes(c: Col) -> int:
    t = c.my_type.upper()
    m = re.match(r"VARCHAR\((\d+)\)", t)
    if m:
        return 4 * int(m.group(1)) + 2          # utf8mb4 + 2 字节长度前缀
    m = re.match(r"CHAR\((\d+)\)", t)
    if m:
        return 4 * int(m.group(1))
    if t.startswith(("TEXT", "BLOB", "JSON")):
        return 12                                # 溢出页指针
    for k, v in _FIXED_BYTES.items():
        if t.startswith(k):
            return v
    return 8


def fit_row_width(job: Job) -> None:
    """行宽超 MySQL 上限的表：把最长的普通 VARCHAR 列改成 TEXT，直到装得下。

    ODS 落地区（几百列 VARCHAR）必然撞 65535 上限。键成员不参与——改键会动唯一语义，
    统一交给 enforce_key_types。TEXT 化后默认值要写成括号表达式（MySQL LOB 规则）。
    """
    keyed = key_members(job)
    for fq, tbl in job.tables.items():
        if tbl.manual or len(tbl.cols) < 2:
            continue
        while sum(col_row_bytes(c) for c in tbl.cols) > ROW_BUDGET:
            keys = keyed.get(fq, set())
            cands = [c for c in tbl.cols
                     if c.my_type.upper().startswith("VARCHAR") and not c.generated
                     and c.name.lower() not in keys]
            if not cands:
                job.rep.error(f"{fq}: 行宽 {sum(col_row_bytes(c) for c in tbl.cols)} 字节仍超 MySQL 上限，"
                              f"可转 TEXT 的列已用尽——需人工减列/缩宽度")
                return
            worst = max(cands, key=lambda c: int(re.search(r"\((\d+)\)", c.my_type).group(1)))
            job.rep.warn(f"{fq}.{worst.name}: 行宽超限，{worst.my_type} -> TEXT（ODS 宽表落地列）")
            worst.my_type = "TEXT"
            if worst.default and not worst.default.startswith(("(", "NULL", "CURRENT", "NOW")):
                worst.default = f"({worst.default})"


def render(job: Job) -> dict[str, str]:
    """按 database 分组输出（同一份 PG 迁移可能跨多个域）。"""
    fit_row_width(job)
    enforce_key_types(job)
    out: dict[str, list[str]] = {}
    seq = [fq for fq in job.order if not job.tables[fq].manual] + manual_order(job)
    dbs = [t.schema for t in job.tables.values()] + [s for s, _ in job.alters] \
        + [s for s, _ in job.dml] + [job.db_of(fq) for fq, _ in job.fks]
    for db in DB_ORDER + [d for d in dict.fromkeys(dbs) if d not in DB_ORDER]:
        buf: list[str] = []
        for fq in seq:
            tbl = job.tables[fq]
            if tbl.schema != db or (tbl.needs_manual and not tbl.manual):
                continue
            title = f"{fq}" + (f" -- {tbl.comment}" if tbl.comment else "")
            buf.append(f"-- ==================== {title} ====================\n" + emit_table(tbl, job))
        for idx in job.indexes:
            if idx.schema != db:
                continue
            tbl = job.tables.get(f"{idx.schema}.{idx.table}")
            if not tbl:
                job.rep.error(f"索引 {idx.name} 的表 {idx.schema}.{idx.table} 未在本批次建表，跳过")
                continue
            cols = idx_cols(idx, tbl, job)
            if not cols:
                job.rep.error(f"索引 {idx.name}: 列全部转换失败，跳过")
                continue
            ddl = (f"CREATE {'UNIQUE ' if idx.unique else ''}INDEX {bt(idx.name)} "
                   f"ON {bt(idx.schema)}.{bt(idx.table)} ({cols})")
            buf.append(idempotent_ddl("index", idx.table, idx.name, ddl))
        seen_fk: set[str] = set()
        for fk_tbl, clause in job.fks:
            if job.db_of(fk_tbl) != db:
                continue
            tname = fk_tbl.split(".", 1)[1]
            ddl = f"ALTER TABLE {bt(fk_tbl.split('.')[0])}.{bt(tname)} {clause}".rstrip(";")
            cname = re.search(r"ADD CONSTRAINT (`[^`]*`)", ddl)
            key = f"{tname}.{unbt(cname.group(1)) if cname else ddl}"
            if key in seen_fk:
                continue
            seen_fk.add(key)
            buf.append(idempotent_ddl("fk", tname, unbt(cname.group(1)) if cname else tname, ddl))
        for s, sql in job.alters:
            if s == db:
                buf.append(sql)
        for s, sql in job.dml:
            if s == db:
                buf.append(sql)
        if buf:
            out[db] = f"\nUSE `{db}`;\nSET time_zone = '+08:00';\n\n" + "\n\n".join(buf) + "\n"
    seq = emit_sequences(job)
    if seq:
        hdr = "\nUSE `public`;\nSET time_zone = '+08:00';\n\n"
        body = out.get("public", "")
        out["public"] = hdr + seq + "\n" + (body[len(hdr):] if body.startswith(hdr) else body.lstrip("\n"))
    return {k: out[k] for k in DB_ORDER + [k for k in out if k not in DB_ORDER] if k in out}


def load_manual(path: Path) -> dict[str, str]:
    """解析人工覆写文件：`-- @object: schema.name` 分段，段内为该对象的完整 MySQL DDL。"""
    text = path.read_text(encoding="utf-8")
    marks = list(re.finditer(r"^--\s*@object:\s*(\S+)\s*$", text, re.M))
    out: dict[str, str] = {}
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        body = text[m.end():end].strip()
        if not body:
            continue
        fq = m.group(1)
        out[fq if "." in fq else "public." + fq] = body
    return out


def apply_manual(job: Job) -> None:
    for fq, ddl in list(job.manual.items()):
        schema, _, name = fq.partition(".")
        tbl = job.tables.get(fq)
        if tbl is None:
            tbl = job.ensure(schema, name)
            job.rep.note(f"人工对象 {fq} 在 PG 批次中不存在，作为新增对象输出")
        tbl.manual = ddl
        job.manual.pop(fq)
    # 剩余的表级 manual 需求：external 对象（视图/MV）缺段时报错
    for fq in job.order:
        tbl = job.tables[fq]
        if tbl.needs_manual and not tbl.manual:
            job.rep.error(f"{fq}: 视图/物化视图必须由人工提供 MySQL DDL——"
                          f"请在 --manual 文件里补 `-- @object: {fq}` 段")


# --------------------------------------------------------------------------- 驱动
SEQ_RE = re.compile(r"CREATE (?:UNLOGGED )?SEQUENCE(?: IF NOT EXISTS)?\s+"
                    + IDENT.format(tag="s") + r"(?:\s*\.\s*" + IDENT.format(tag="t") + r")?", re.I)


def parse_sequence(stmt: str, job: Job) -> None:
    """登记 PG 序列。MySQL 没有 SEQUENCE，只有被函数/DML 用 NEXTVAL 显式取值的才需要落成计数表。"""
    m = SEQ_RE.search(stmt)
    if not m:
        job.rep.error(f"CREATE SEQUENCE 无法解析：{stmt[:80]}")
        return
    schema = (m.group("sq") or m.group("s") or "public").lower()
    name = (m.group("tq") or m.group("t") or "").lower()
    if not name:
        return
    start = re.search(r"START\s+WITH\s+(-?\d+)", stmt, re.I)
    inc = re.search(r"INCREMENT(?:\s+BY)?\s+(-?\d+)", stmt, re.I)
    job.seqs.setdefault(f"{schema}.{name}",
                        (int(start.group(1)) if start else 1, int(inc.group(1)) if inc else 1))


def classify(job: Job, stmt: str) -> None:
    rep = job.rep
    head = stmt.strip()
    if re.match(r"CREATE (?:OR REPLACE )?(?:CONSTRAINT )?TRIGGER", head, re.I) or \
       re.match(r"CREATE (?:OR REPLACE )?FUNCTION", head, re.I):
        job.deferred.append(head)
        return
    if re.match(r"CREATE (?:OR REPLACE )?MATERIALIZED VIEW|CREATE (?:OR REPLACE )?(?:TEMP )?VIEW",
                head, re.I):
        m = re.match(r"CREATE (?:OR REPLACE )?(?:MATERIALIZED )?VIEW\s+" + IDENT.format(tag="s")
                     + r"(?:\s*\.\s*" + IDENT.format(tag="t") + r")?", head, re.I)
        if not m:
            rep.error(f"无法解析视图名：{head[:120]}")
            return
        schema = m.group("sq") or m.group("s") or "public"
        name = m.group("tq") or m.group("t") or schema
        if m.group("t") is None:
            schema, name = "public", m.group("s")
        tbl = job.ensure(schema, name)
        tbl.needs_manual = True
        rep.note(f"视图 {schema}.{name} 需人工 DDL")
        return
    if re.match(r"CREATE SCHEMA|CREATE EXTENSION", head, re.I) or \
       re.match(r"^SET |^SELECT |^ALTER (?:SCHEMA|DATABASE|SYSTEM|VIEW|MATERIALIZED|INDEX|TYPE|FUNCTION)",
                head, re.I):
        return
    if re.match(r"CREATE (?:UNLOGGED )?SEQUENCE", head, re.I):
        parse_sequence(head, job)
        return
    if re.match(r"^ALTER SEQUENCE", head, re.I):
        return
    if re.match(r"^DROP ", head, re.I):
        rep.note(f"忽略 DROP（MySQL 侧靠 IF EXISTS / 幂等执行器）：{head[:60]}")
        return
    if re.match(r"CREATE (?:GLOBAL TEMPORARY |LOCAL TEMPORARY |UNLOGGED )?TABLE", head, re.I):
        if re.search(r"\bPARTITION OF\b", head, re.I):
            parse_partition_child(head, job)
        else:
            parse_table(head, job)
        return
    if re.match(r"CREATE (?:UNIQUE )?INDEX", head, re.I):
        idx = parse_index(head, job)
        if idx:
            attach_index(job, idx)
        return
    if re.match(r"COMMENT ON", head, re.I):
        parse_comment(head, job)
        return
    if re.match(r"(?:INSERT INTO|UPDATE|DELETE FROM|REPLACE INTO)\b", head, re.I):
        db = dml_db(head, job)
        done = conv_dml(head, rep, f"{db} DML")
        if done is None:
            job.excluded.append(("DML 含 PG 专有构造", head))
        else:
            job.dml.append((db, done))
        return
    if re.match(r"ALTER TABLE", head, re.I):
        parse_alter_table(head, job)
        return
    rep.error(f"未处理语句：{head[:120]}")


def check_dml_columns(job: Job) -> None:
    """DML 里的反引号标识符必须命中终态表结构。

    命中不了且该列被后续脚本 DROP 过 -> 判为 PG 升级期的数据搬运（宽表拆子表：先回填再拆列），
    全新建库不存在这些列，剔除并留痕；命中不了也解释不了的 -> ERROR，交人工判断。
    """
    known = {unbt(t.name).lower() for t in job.tables.values()}
    known |= {unbt(c.name).lower() for t in job.tables.values() for c in t.cols}
    kept: list[tuple[str, str]] = []
    for db, sql in job.dml:
        tokens = sorted({m for m in re.findall(r"`([^`]+)`", sql)})
        # 派生表/列别名不是对象名（VALUES 改写会产出 AS `v` 这类）
        aliases = {unbt(a).lower() for a in re.findall(r"\bAS\s+(`[^`]+`)", sql)}
        unknown = [t for t in tokens if t.lower() not in known and t.lower() not in aliases]
        stale = [t for t in unknown if t.lower() in job.dropped_cols]
        other = [t for t in unknown if t.lower() not in job.dropped_cols]
        if stale:
            job.excluded.append(("引用已被后续脚本 DROP 的列（PG 跨版本搬运）："
                                 + ", ".join(stale[:5]), sql))
            job.rep.warn(f"{db} DML: 引用已 DROP 的列 `{stale[0]}` 等 {len(stale)} 个，"
                         f"属 PG 升级期数据搬运，全新建库无此列，本条不产出")
            continue
        if other:
            job.rep.error(f"{db} DML: 引用了从未声明过的标识符 {', '.join(other[:5])}")
        kept.append((db, sql))
    job.dml = kept


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--manual", type=Path, help="人工 DDL 覆写文件（-- @object: schema.name 分段）")
    ap.add_argument("--name", default="V1__mysql_baseline.sql")
    ap.add_argument("--strict", action="store_true", help="有 ERROR 时退出码非 0")
    a = ap.parse_args()

    job = Job()
    if a.manual:
        job.manual = load_manual(a.manual)
    for f in a.files:
        job.srcs.append(str(f).replace("\\", "/"))
        stmts = split_statements(f.read_text(encoding="utf-8"))
        job.stmt_count += len(stmts)
        for stmt in stmts:
            classify(job, stmt)
    apply_manual(job)
    check_dml_columns(job)

    a.out.mkdir(parents=True, exist_ok=True)
    rendered = render(job)
    target = a.out / a.name
    header = ("-- 由 tools/mysql-migration/ddl_convert.py 自动转换自 PostgreSQL DDL，源：\n"
              + "".join(f"--   {s}\n" for s in job.srcs)
              + ("-- 人工覆写：" + str(a.manual).replace("\\", "/") + "\n" if a.manual else "")
              + "-- 生成命令：" + " ".join(sys.argv).replace("\\", "/") + "\n"
              + "-- 时区约定：DATETIME(3) 存 +08:00 本地时间，会话固定 time_zone='+08:00'\n"
              + "-- 外键一律在文件末尾以幂等 ALTER 追加；索引同理，可重复执行\n")
    target.write_text(header + "\n".join(rendered.values()), encoding="utf-8")

    if job.deferred:
        (a.out / "_deferred_routines.sql").write_text(
            "-- 以下 PG 对象无法自动翻译（MySQL 触发器不能泛化 to_jsonb(NEW)），\n"
            "-- 由 tools/mysql-migration/gen_triggers.py 逐表再生为 MySQL 存储过程 + 触发器：\n\n"
            + ";\n\n".join(x.rstrip(";") for x in job.deferred) + ";\n", encoding="utf-8")
    if job.excluded:
        (a.out / "_excluded_pg_statements.sql").write_text(
            "-- 以下 PG 语句 MySQL 无对应写法，未进入基线（迁移定案：不产出但必须留痕）。\n"
            "-- 若线上确有依赖，需人工改写为 MySQL 等价实现。\n\n"
            + "\n\n".join(f"-- 原因：{why}\n" + "\n".join("-- " + l for l in sql.splitlines())
                          for why, sql in job.excluded) + "\n", encoding="utf-8")

    rep = job.rep
    print(f"输入语句 {job.stmt_count} | 表 {len(job.tables)} | 索引 {len(job.indexes)}"
          f" | 外键 {len(job.fks)} | DML {len(job.dml)} | 延后 ALTER {len(job.alters)}"
          f" | 函数/触发器 {len(job.deferred)} | 排除 {len(job.excluded)}")
    print(f"输出 {target}（跨 {len(rendered)} 个 database）")
    print(f"note={len(rep.notes)} warn={len(rep.warns)} error={len(rep.errors)}")
    for e in sorted(set(rep.errors)):
        print("  ERROR:", e)
    for w in sorted(set(rep.warns))[:25]:
        print("  WARN :", w)
    return 1 if (a.strict and rep.errors) else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
