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
import re
import uuid
from typing import Any, Sequence

from pymysql.converters import escape_string

__all__ = ["bind", "literal", "BindingError"]

_PARAM = re.compile(r"\$(\d+)")


class BindingError(ValueError):
    """占位符与实参不匹配。"""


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
        return f"'{value:%H:%M:%S}'"
    if isinstance(value, dt.timedelta):
        # MySQL 无 interval 绑定值，按秒给数值（调用处自己做 DATE_ADD）
        return str(int(value.total_seconds()))
    if isinstance(value, uuid.UUID):
        return f"'{escape_string(str(value))}'"
    if isinstance(value, (list, tuple, dict)):
        return f"'{escape_string(json.dumps(value, ensure_ascii=False, default=str))}'"
    raise BindingError(f"不支持的参数类型：{type(value).__name__}（{value!r}）")


def _split_outside_literals(query: str) -> list[tuple[str, bool]]:
    """把 SQL 切成 (片段, 是否字符串字面量) 列表，避免替换掉字面量里的 `$1`。"""
    out: list[tuple[str, bool]] = []
    buf: list[str] = []
    i, n = 0, len(query)
    while i < n:
        c = query[i]
        if c == "'":
            out.append(("".join(buf), False))
            buf = []
            j = i + 1
            while j < n:
                if query[j] == "\\":
                    j += 2
                    continue
                if query[j] == "'":
                    if j + 1 < n and query[j + 1] == "'":
                        j += 2
                        continue
                    break
                j += 1
            out.append((query[i:min(j + 1, n)], True))
            i = j + 1
            continue
        buf.append(c)
        i += 1
    out.append(("".join(buf), False))
    return out


def bind(query: str, args: Sequence[Any] = ()) -> str:
    """把 `$n` 替换为 `args[n-1]` 的字面量。无占位符时原样返回。"""
    params = tuple(args or ())
    if not params:
        if _PARAM.search(re.sub(r"'(?:\\.|[^'])*'", "", query)):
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

    rendered = "".join(p if is_str else sub(p) for p, is_str in _split_outside_literals(query))
    unused = set(range(1, len(params) + 1)) - used
    if unused:
        raise BindingError(f"实参未被使用：{sorted(unused)}（共 {len(params)} 个）：{query[:160]}")
    return rendered
