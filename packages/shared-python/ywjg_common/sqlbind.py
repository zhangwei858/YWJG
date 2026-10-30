"""编号占位符绑定层：`$n` -> MySQL 字面量。

为什么保留 `$n` 而不改写成 `%s`：
- 服务里有大量动态拼接 SQL（字段数随入参变化、`WHERE id = $1 ... SET ... = $2`），
  编号占位符允许**乱序引用**与**重复引用**，改成位置占位符要求所有调用点同时保证
  "文本顺序 == 参数顺序"，1300+ 处改造的任何一处弄错都是静默的数据错乱。
- MySQL 侧由本层把编号映射为字面量，语义与 JDBC 的 PreparedStatement 一致。

安全：所有值经 `literal()` 转义后拼接，字符串走 pymysql 的 escape_string（反斜杠 + 引号
+ 控制字符），不存在字符串拼接注入路径；未识别类型直接抛错而不是 `str()` 兜底。
"""
from __future__ import annotations

import datetime as dt
import decimal
import json
import logging
import re
import uuid
from typing import Any, Sequence

from pymysql.converters import escape_string

__all__ = ["bind", "literal", "escape_like", "like_contains", "like_prefix", "BindingError"]

logger = logging.getLogger(__name__)

_PARAM = re.compile(r"\$(\d+)")

# LIKE 的通配符转义字符（MySQL 默认亦为反斜杠，显式写 ESCAPE 子句以免疫
# NO_BACKSLASH_ESCAPES 之类的会话 sql_mode 变化）
LIKE_ESCAPE = "\\"
LIKE_ESCAPE_SQL = " ESCAPE '\\\\'"


class BindingError(ValueError):
    """占位符与实参不匹配。"""


def escape_like(text: str) -> str:
    r"""转义用户输入中的 LIKE 通配符（CM-023）。

    未转义时用户提交的 `%`/`_` 会被当作通配符解释：`user_name=%` 直接匹配全表，
    把"按名过滤"放大成"无条件全量返回"（信息超读 + 慢查询）。反斜杠必须先替换，
    否则会把后续替换结果再转义一遍。
    """
    return (
        text.replace(LIKE_ESCAPE, LIKE_ESCAPE + LIKE_ESCAPE)
        .replace("%", LIKE_ESCAPE + "%")
        .replace("_", LIKE_ESCAPE + "_")
    )


def like_contains(text: str) -> str:
    """子串匹配的 LIKE 模式（搭配 `LIKE $n{LIKE_ESCAPE_SQL}`）。"""
    return f"%{escape_like(text)}%"


def like_prefix(text: str) -> str:
    """前缀匹配的 LIKE 模式（搭配 `LIKE $n{LIKE_ESCAPE_SQL}`，可用索引）。"""
    return f"{escape_like(text)}%"


def literal(value: Any) -> str:
    """Python 值 -> MySQL 字面量（含引号）。"""
    if value is None:
        return "NULL"
    if value is True:
        return "1"
    if value is False:
        return "0"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, decimal.Decimal):
        # SHR-030：NaN/Infinity 会渲染成裸 NaN 造成 1054 语法错误
        if not value.is_finite():
            raise BindingError(f"不支持的十进制值：{value!r}")
        return str(value)
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise BindingError(f"不支持的浮点值：{value!r}")
        return repr(value)
    if isinstance(value, str):
        return f"'{escape_string(value)}'"
    if isinstance(value, (bytes, bytearray)):
        return "x'" + bytes(value).hex() + "'"
    if isinstance(value, dt.datetime):
        if value.tzinfo is not None:
            # 约定：库内存 +08:00 本地时间（DATETIME(3)），带时区的入参先折算再去掉时区
            value = value.astimezone(dt.timezone(dt.timedelta(hours=8))).replace(tzinfo=None)
        base = f"{value:%Y-%m-%d %H:%M:%S}"
        return f"'{base}.{value.microsecond // 1000:03d}'" if value.microsecond else f"'{base}'"
    if isinstance(value, dt.date):
        return f"'{value:%Y-%m-%d}'"
    if isinstance(value, dt.time):
        # SHR-031：与 datetime 分支一致保留微秒（TIME(6) 精度不丢）
        return f"'{value:%H:%M:%S}.{value.microsecond:06d}'" if value.microsecond else f"'{value:%H:%M:%S}'"
    if isinstance(value, dt.timedelta):
        # MySQL 无 interval 绑定值，按秒给数值（调用处自己做 DATE_ADD）
        return str(int(value.total_seconds()))
    if isinstance(value, uuid.UUID):
        return f"'{escape_string(str(value))}'"
    if isinstance(value, (list, tuple, dict)):
        return f"'{escape_string(json.dumps(value, ensure_ascii=False, default=str))}'"
    raise BindingError(f"不支持的参数类型：{type(value).__name__}（{value!r}）")


def _split_outside_literals(query: str) -> list[tuple[str, str]]:
    """把 SQL 切成 (片段, kind) 列表，kind ∈ {'sql', 'literal', 'comment'}。

    SHR-008：MySQL 未启用 ANSI_QUOTES 时 `"..."` 是字符串字面量，反引号是标识符；
    `--`/`#`/`/* */` 是注释——这些片段与 `'...'` 字符串一样不可进行 `$n` 替换/
    占位符识别（原实现只识别单引号，字面量、注释、标识符里的 $1 会被写坏或误报）。
    """
    out: list[tuple[str, str]] = []
    buf: list[str] = []
    i, n = 0, len(query)
    while i < n:
        c = query[i]
        if c in "'\"`":
            out.append(("".join(buf), "sql"))
            buf = []
            j = i + 1
            while j < n:
                if query[j] == "\\":
                    j += 2
                    continue
                if query[j] == c:
                    if c == "'" and j + 1 < n and query[j + 1] == "'":
                        j += 2
                        continue
                    break
                j += 1
            out.append((query[i:min(j + 1, n)], "literal"))
            i = j + 1
            continue
        if c == "-" and query[i:i + 2] == "--" and (i + 2 >= n or query[i + 2] in " \t\r\n"):
            j = query.find("\n", i)
            j = n if j == -1 else j + 1
            out.append(("".join(buf), "sql"))
            out.append((query[i:j], "comment"))
            buf = []
            i = j
            continue
        if c == "#":
            j = query.find("\n", i)
            j = n if j == -1 else j + 1
            out.append(("".join(buf), "sql"))
            out.append((query[i:j], "comment"))
            buf = []
            i = j
            continue
        if c == "/" and query[i:i + 2] == "/*":
            j = query.find("*/", i + 2)
            j = n if j == -1 else j + 2
            out.append(("".join(buf), "sql"))
            out.append((query[i:j], "comment"))
            buf = []
            i = j
            continue
        buf.append(c)
        i += 1
    out.append(("".join(buf), "sql"))
    return out


def bind(query: str, args: Sequence[Any] = ()) -> str:
    """把 `$n` 替换为 `args[n-1]` 的字面量。无占位符时原样返回。"""
    params = tuple(args or ())
    parts = _split_outside_literals(query)
    if not params:
        if any(_PARAM.search(text) for text, kind in parts if kind == "sql"):
            raise BindingError(f"SQL 含占位符但未传参：{query[:160]}")
        return query
    used: set[int] = set()

    def sub(part: str) -> str:
        def repl(m: re.Match[str]) -> str:
            n = int(m.group(1))
            if n < 1 or n > len(params):
                raise BindingError(
                    f"占位符 ${n} 越界（实参共 {len(params)} 个）：{query[:160]}")
            used.add(n)
            return literal(params[n - 1])
        return _PARAM.sub(repl, part)

    rendered = "".join(sub(text) if kind == "sql" else text for text, kind in parts)
    unused = set(range(1, len(params) + 1)) - used
    if unused:
        # SHR-032：实参引用计数只统计 SQL 片段里的 $n；改警告而非异常，
        # 避免"参数只出现在注释/字面量里"这类合法/低危场景直接 500
        logger.warning("SQL 实参未被使用（忽略并继续）： %s（共 %d 个）",
                       sorted(unused), len(params))
    return rendered
