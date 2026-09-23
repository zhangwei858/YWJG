#!/usr/bin/env python3
"""服务层 SQL 静态校验（YWJG MySQL 迁移 Phase 3 深度测试工具）。

做法：AST 扫出各服务 src/ 里"看起来是一条完整语句"的字符串常量，`$n` 占位符换成 `?`，
交给 MySQL 服务端 PREPARE。PREPARE 只做语法与对象解析（表/列/函数名），不执行语句，
所以既能暴露漏改的 PG 语法、漏限定的跨库表、拼错的中文列名，又不会写任何数据。

f-string / 相加拼出来的 SQL 拿不到完整文本，只计数不校验（这些靠起服务打接口覆盖）。

用法：
    python tools/mysql-migration/check_service_sql.py                      # 全部服务
    python tools/mysql-migration/check_service_sql.py --services quota
    python tools/mysql-migration/check_service_sql.py --show 40            # 每服务多看几条

口令不写进仓库：设 DB_DEFAULTS_FILE 指向 mysql 客户端选项文件，未设时自动用 ~/.ywjg/mysql-client.cnf。
"""
from __future__ import annotations

import argparse
import ast
import asyncio
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "shared-python"))

SERVICES = {
    "uaca-pre": "public", "cooperation-main": "public", "administration": "admin",
    "quota": "quota", "bern-drg": "drg", "data-front": "datafront",
}

_STMT_HEAD = re.compile(r"^(SELECT|INSERT|UPDATE|DELETE|WITH|CALL)\b", re.I)
# 以 SELECT 开头的英文句子（日志模板、docstring）也多，要求出现 SQL 结构词才算语句
_SQL_HINT = re.compile(r"\b(FROM|INTO|SET|JOIN|CALL)\b", re.I)
_PARAM = re.compile(r"\$\d+")
_COMMENT_LINE = re.compile(r"^\s*--(?![^\s]).*$|^\s*--[^\n]*$", re.M)
_DUP_SPACE = re.compile(r"\s+")

# 静态无法判定的失败（运行期才建表/建库），不算漏改
SKIP_MSG = [
    re.compile(r"doesn't exist", re.I),            # data-front 运行期动态建 ODS 表
    re.compile(r"Unknown table '\$|Unknown column '\$", re.I),
]

# 这些文件里的 SQL 面向**外部源库**（Oracle / SQL Server / 第三方视图），
# 语法本就不是本项目 MySQL 方言，跳过。
NON_TARGET_SQL_FILES = {
    "services/data-front/backend/src/engine/source_adapter.py",
}
# 用 Python %-具名占位符（`%(where)s`）模板化的 SQL 要等运行期格式化后才完整，跳过。
_NAMED_TMPL = re.compile(r"%\([a-z_]+\)s")


def setup_env() -> None:
    cnf = Path.home() / ".ywjg" / "mysql-client.cnf"
    if not os.environ.get("DB_DEFAULTS_FILE") and cnf.exists():
        os.environ["DB_DEFAULTS_FILE"] = str(cnf)
    os.environ.setdefault("DB_NAME", "public")


# --------------------------------------------------------------------- AST 采集
def _is_sql(text: str) -> bool:
    t = _COMMENT_LINE.sub("", text).strip()
    return bool(_STMT_HEAD.match(t) and _SQL_HINT.search(t)
                and t.count("'") % 2 == 0 and t.count("`") % 2 == 0
                and t.count("(") == t.count(")"))


def _joined_sql(node: ast.AST) -> bool:
    """f-string / 拼接节点里能否认出 SQL 开头（能就算一条动态语句）。"""
    parts = [c.value for c in ast.walk(node)
             if isinstance(c, ast.Constant) and isinstance(c.value, str)]
    head = " ".join(parts).strip()
    return bool(_STMT_HEAD.match(head) and _SQL_HINT.search(head))


def collect(src_dir: Path) -> tuple[list[tuple[Path, int, str]], int]:
    static: list[tuple[Path, int, str]] = []
    dynamic = 0

    def walk(node: ast.AST, f: Path) -> None:
        nonlocal dynamic
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str) and _is_sql(node.value):
                static.append((f, node.lineno, _COMMENT_LINE.sub("", node.value).strip()))
            return
        if isinstance(node, ast.Attribute):      # f"a" "b" 之类相邻字符串，跳过
            walk(node.value, f)
            return
        if isinstance(node, (ast.JoinedStr, ast.BinOp)) and _joined_sql(node):
            dynamic += 1
            return                                # 拼接子树整体算动态，不再拆片段
        for child in ast.iter_child_nodes(node):
            walk(child, f)

    for f in sorted(src_dir.rglob("*.py")):
        try:
            walk(ast.parse(f.read_text(encoding="utf-8")), f)
        except SyntaxError as e:
            print(f"  !! 语法错误 {f}: {e}")
    return static, dynamic


# --------------------------------------------------------------------- 校验
def _prepare_stmt(sql: str) -> str:
    from pymysql.converters import escape_string
    body = _PARAM.sub("?", sql)
    return f"PREPARE _chk FROM '{escape_string(body)}'"


async def check(services: list[str], show: int) -> int:
    import aiomysql
    from ywjg_common.database import connect_kwargs

    total_fail = 0
    for svc in services:
        default_db = SERVICES[svc]
        src_dir = ROOT / "services" / svc / "backend" / "src"
        if not src_dir.is_dir():
            print(f"  !! {svc}: 没有 {src_dir}")
            continue
        stmts, dynamic = collect(src_dir)
        fails: list[str] = []
        conn = await aiomysql.connect(**connect_kwargs(default_db))
        try:
            async with conn.cursor() as cur:
                for f, line, sql in stmts:
                    if f.relative_to(ROOT).as_posix() in NON_TARGET_SQL_FILES or "%(" in sql:
                        continue
                    try:
                        await cur.execute(_prepare_stmt(sql))
                        await cur.execute("DEALLOCATE PREPARE _chk")
                    except Exception as e:
                        msg = str(e.args[1]) if len(e.args) > 1 else str(e)
                        if any(p.search(msg) for p in SKIP_MSG):
                            continue
                        fails.append(f"    {f.relative_to(ROOT)}:{line}: {msg[:200]}\n"
                                     f"      SQL: {_DUP_SPACE.sub(' ', sql)[:160]}")
        finally:
            conn.close()
        print(f"  {svc:<18} 默认库 {default_db:<10} 静态 {len(stmts):>4} 条 | "
              f"通过 {len(stmts) - len(fails):>4} | 失败 {len(fails):>3} | "
              f"动态 {dynamic:>3} 条（只能靠接口覆盖）")
        for s in fails[:show]:
            print(s)
        if len(fails) > show:
            print(f"    ... 另有 {len(fails) - show} 条，--show {len(fails)} 看全部")
        total_fail += len(fails)
    print("\n合计失败 " + str(total_fail) + " 条"
          + ("：全部静态 SQL 可被 MySQL 解析" if not total_fail else ""))
    return 0 if total_fail == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--services", default=",".join(SERVICES))
    ap.add_argument("--show", type=int, default=15, help="每个服务打印前 N 条失败")
    a = ap.parse_args()
    setup_env()
    svcs = [s.strip() for s in a.services.split(",") if s.strip()]
    return asyncio.run(check(svcs, a.show))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
