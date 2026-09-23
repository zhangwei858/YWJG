#!/usr/bin/env python3
"""PG 视图 / 回填 DML -> MySQL 8.0 文本转换器（YWJG MySQL 迁移 Phase 2 辅助）。

与 ddl_convert.py 分工：ddl_convert 处理 DDL 骨架，本工具处理"表达式重"的对象
（视图、物化视图、含 unnest/LATERAL 的回填 SQL），产出可人工复核的 MySQL 草稿。

用法：
    python tools/mysql-migration/view_convert.py <pg.sql> [--out <file>]

转换规则（只认确定安全的改写，遇到无法处理的构造原样保留并在末尾报出来）：
    max(x) FILTER (WHERE seq=1)      -> MAX(CASE WHEN seq = 1 THEN x END)
    a ~ 'p' / a !~ 'p'               -> a REGEXP 'p' / a NOT REGEXP 'p'
    x::numeric                       -> CAST(x AS DECIMAL(20,6))
    to_date(a,'YYYY/MM/DD')          -> STR_TO_DATE(a, '%Y/%m/%d')
    to_char(a,'YYYY-MM')             -> DATE_FORMAT(a, '%Y-%m')
    a || b                           -> CONCAT(a, b)
    'x'::text / ::character varying  -> 剥掉强转（MySQL 侧按目标列类型隐式处理）
    "ident"                          -> `ident`
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ddl_convert as dc

# PG -> MySQL 日期格式串（按此顺序做最长匹配：YYYY 先于 YY，Month 先于 Mon，MI 先于 MS）
PG_TO_MY_FMT = [
    ("YYYY", "%Y"), ("MONTH", "%M"), ("Mon", "%b"), ("MM", "%m"), ("DY", "%a"), ("DD", "%d"),
    ("HH24", "%H"), ("HH12", "%h"), ("HH", "%H"), ("MI", "%i"), ("MS", "%f"), ("SS", "%s"),
    ("YY", "%y"),
]

FILTER_RE = re.compile(r"\b(?P<fn>max|min|sum|avg|count)\s*\(\s*(?P<arg>[^()]*?)\s*\)"
                       r"\s*FILTER\s*\(\s*WHERE\s+(?P<cond>[^()]*?)\s*\)", re.I)
# 操作数：可以是 v."中文列" / `中文列` / t.c / 常量
OPERAND = r"(?:`[^`]+`|\"[^\"]+\"|[\w$]+)(?:\s*\.\s*(?:`[^`]+`|\"[^\"]+\"|[\w$]+))*"
NUMERIC_CAST_RE = re.compile(r"(?P<e>" + OPERAND + r")\s*::\s*numeric"
                             r"(?:\s*\(\s*\d+(?:\s*,\s*\d+)?\s*\))?", re.I)
DQ_IDENT_RE = re.compile(r'"([^"]+)"')
CAST_RE = re.compile(r"::\s*(?:character\s+varying|double\s+precision|timestamp\s+with\s+time\s+zone"
                     r"|timestamp\s+without\s+time\s+zone|date|text|integer|bigint|smallint|boolean"
                     r"|jsonb|json|varchar\s*\(\s*\d+\s*\))(?:\s*\(\s*\d+(?:\s*,\s*\d+)?\s*\))?"
                     r"(?:\s*\[\])?", re.I)
LIKE_RE = re.compile(r"\bILIKE\b", re.I)
REGEXP_OPS = [(re.compile(r"!\s*~\s*\*?"), " NOT REGEXP "), (re.compile(r"~\s*\*?"), " REGEXP ")]
RESIDUAL = [r"\bunnest\s*\(", r"\blateral\b", r"\bgenerate_series\s*\(",
             r"\bon\s+conflict\b", r"\breturning\b", r"\bdistinct\s+on\b", r"\barray_agg\b",
             r"\bstring_agg\b", r"\bjsonb\b", r"\bto_jsonb\s*\(",
             r"\bat\s+time\s+zone\b", r"::", r"\$[1-9]"]


def fmt(pg: str) -> str:
    """PG 日期格式串 -> MySQL 格式串（按最长 token 扫描，'YYYYMMDDHH24MISS' 这类连写也能拆）。"""
    m = re.search(r"'([^']*)'", pg)
    s = m.group(1) if m else pg.strip().strip("'")
    out, i = [], 0
    while i < len(s):
        for a, b in PG_TO_MY_FMT:
            if s[i:i + len(a)].upper() == a.upper():
                out.append(b)
                i += len(a)
                break
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def _args(s: str, start: int) -> tuple[list[str], int]:
    """从 s[start] == '(' 起取实参列表，返回 (args, 右括号下标)。"""
    depth, q, buf = 0, None, []
    args: list[str] = []
    i = start
    for i in range(start, len(s)):
        ch = s[i]
        if q:
            buf.append(ch)
            if ch == q:
                q = None
            continue
        if ch in "'\"":
            q = ch
            buf.append(ch)
            continue
        if ch == "(":
            depth += 1
            if depth == 1:
                buf = []
                continue
        elif ch == ")":
            depth -= 1
            if depth == 0:
                args.append("".join(buf))
                return args, i
        elif ch == "," and depth == 1:
            args.append("".join(buf))
            buf = []
            continue
        if depth >= 1:
            buf.append(ch)
    raise ValueError("括号不配对")


def conv_call(text: str, name: str, repl) -> str:
    """把 name(...) 换成 repl(args)。repl 收到已转换参数的实参列表。"""
    out, i = [], 0
    pat = re.compile(r"\b" + name + r"\s*\(", re.I)
    while True:
        m = pat.search(text, i)
        if not m:
            out.append(text[i:])
            break
        try:
            args, close = _args(text, m.end() - 1)
        except ValueError:
            out.append(text[i:m.end()])
            i = m.end()
            continue
        out.append(text[i:m.start()])
        out.append(repl([a.strip() for a in args]))
        i = close + 1
    return "".join(out)


def date_trunc(unit: str, expr: str) -> str:
    u = unit.strip().strip("'\"").lower()
    if u == "month":
        # 注意：MAKEDATE(year, n) 的 n 是"一年中的第几天"，不是月份，不能用来做月截断
        return f"CAST(DATE_FORMAT({expr}, '%Y-%m-01') AS DATE)"
    if u == "day":
        return f"DATE({expr})"
    if u == "year":
        return f"MAKEDATE(YEAR({expr}), 1)"
    raise ValueError(f"未支持 date_trunc 粒度 {u}")


def _filter_step(s: str) -> str:
    return FILTER_RE.sub(lambda m: f"{m.group('fn').upper()}(CASE WHEN {m.group('cond').strip()}"
                                    f" THEN {m.group('arg').strip()} END)", s)


def _steps() -> list:
    """单步转换函数列表。整体反复迭代到不动点，嵌套函数调用（to_char(to_date(...))）自然收敛。"""
    return [
        _filter_step,
        lambda s: _repl_ops(s),
        lambda s: LIKE_RE.sub(" LIKE ", s),
        lambda s: NUMERIC_CAST_RE.sub(lambda m: f"CAST({m.group('e')} AS DECIMAL(20,6))", s),
        lambda s: CAST_RE.sub("", s),
        lambda s: conv_call(s, "date_trunc",
                            lambda a: date_trunc(a[0], a[1]) if len(a) >= 2 else a[0]),
        lambda s: conv_call(s, "to_date", lambda a: f"STR_TO_DATE({a[0]}, '{fmt(a[1])}')"
                            if len(a) >= 2 else f"STR_TO_DATE({', '.join(a)})"),
        lambda s: conv_call(s, "to_char", lambda a: f"DATE_FORMAT({a[0]}, '{fmt(a[1])}')"
                            if len(a) >= 2 else f"DATE_FORMAT({', '.join(a)})"),
        lambda s: DQ_IDENT_RE.sub(lambda m: "`" + m.group(1).replace("`", "``") + "`", s),
    ]


def _repl_ops(s: str) -> str:
    for pat, rep in REGEXP_OPS:
        s = pat.sub(rep, s)
    return s


def conv(s: str) -> str:
    """一段 SQL 的 PG -> MySQL 转换。

    `||` 保持原样：MySQL 侧靠会话 sql_mode 的 PIPES_AS_CONCAT 取得 PG 拼接语义
    （连接池与迁移 Runner 都已设置），比逐处改 CONCAT 更不容易漏；
    视图会记住创建时的 sql_mode，所以建视图的会话也必须带这条设置。
    """
    for _ in range(6):
        prev = s
        for step in _steps():
            s = step(s)
        if s == prev:
            break
    s = re.sub(r"[ \t]{2,}", " ", s)
    return dc.dbl_bs(s)                # 反斜杠加倍只在最后做，避免迭代里反复加倍


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--object", action="append", default=[],
                    help="只转换指定 schema.name 的视图（可重复）；缺省转换全部")
    a = ap.parse_args()

    buf: list[str] = []
    wanted = {o.lower() for o in a.object}
    for f in a.files:
        for stmt in dc.split_statements(f.read_text(encoding="utf-8")):
            m = re.match(r"CREATE (?:OR REPLACE )?(?P<mv>MATERIALIZED )?VIEW\s+" + dc.IDENT.format(tag="s")
                         + r"(?:\s*\.\s*" + dc.IDENT.format(tag="t") + r")?", stmt, re.I)
            if not m:
                continue
            if m.group("t") is None:
                schema, name = "public", m.group("sq") or m.group("s")
            else:
                schema, name = m.group("sq") or m.group("s"), m.group("tq") or m.group("t")
            fq = f"{schema}.{name}"
            if wanted and fq.lower() not in wanted:
                continue
            if m.group("mv"):
                # MySQL 无物化视图，需要落成真实表 + 刷新过程，无法逐字翻译，交人工设计
                print(f"  {fq} 是物化视图，需人工改造为真实表 + 刷新过程，已跳过")
                continue
            done = conv(stmt).rstrip().rstrip(";")
            leftovers = sorted({p for pat in RESIDUAL for p in re.findall(pat, done, re.I)})
            buf.append(f"-- @object: {fq}\n"
                       + ("-- 注意：以下构造未自动处理，需人工复核： " + ", ".join(leftovers) + "\n"
                          if leftovers else "")
                       + done + ";\n")
            if leftovers:
                print(f"  {fq} 残留：{leftovers}")
    body = ("-- 人工/半自动 MySQL DDL 覆写（view_convert.py 生成后人工复核）\n"
            "-- 来源：" + ", ".join(str(x).replace("\\", "/") for x in a.files) + "\n\n"
            + "\n".join(buf))
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(body, encoding="utf-8")
        print(f"输出 {a.out}（{len(buf)} 个视图，{len(body.splitlines())} 行）")
    else:
        sys.stdout.write(body)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
