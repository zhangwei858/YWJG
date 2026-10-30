"""错误文本脱敏：驱动报错 → 可回显/可落库文本。

两处调用面共用同一套口径（DF-030 / DF-011）：
- `api/v1/connections.py`：连接测试结果落 `df_connection.last_test_msg`，任何
  df:monitor:read 都能读到；
- `core/exceptions.py`：AdapterError → 502 的响应体直接回给调用方。
院内 HIS 的主机/端口/库名/账号属于内网拓扑，错误码（ORA-/DPY-/errno）才是要用来定位的，
所以留码去址。
"""
from __future__ import annotations

import re

_KEYVAL_RE = re.compile(
    r"(\b(?:SERVICE_NAME|DBNAME|DATABASE|HOST|PORT|USER(?:NAME)?|UID|PASSWORD|PWD)\s*(?:=|:))\s*[^\s,;)]+",
    re.I)
_ADDR_RE = re.compile(r"\(\s*(?:ADDRESS|HOST)\s*=\s*[^)]*\)", re.I)
_URL_RE = re.compile(r"//[^\s'\"<>]+")


def mask_error(msg: object, conn: dict | None = None) -> str:
    """保留 ORA-/DPY-/errno 等错误码，抹掉主机/端口/库名/账号；空文本兜底为"连接失败"。"""
    text = re.sub(r"\s+", " ", str(msg or "")).strip()
    text = _KEYVAL_RE.sub(r"\1***", text)
    text = _ADDR_RE.sub("(ADDRESS=***)", text)
    text = _URL_RE.sub("***", text)
    for key in ("host", "service_name", "username"):
        value = (conn or {}).get(key)
        if value and str(value) in text:
            text = text.replace(str(value), "***")
    port = (conn or {}).get("port")
    if port:
        text = text.replace(f":{port}", ":***").replace(f"port {port}", "port ***")
    return text[:200] or "连接失败"
