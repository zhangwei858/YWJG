"""共享审计上下文单测：会话变量清单、XFF 信任、截断、写满八项与复位。

对应审计批次 A0（CM-010 回归 + _CTX_VARS 复位缺口）——两条都是"少写/少复位一个
变量"型缺陷，用清单断言比逐处代码审查更可靠。
"""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from ywjg_common import audit_context as ac
from ywjg_common.config import get_settings
from ywjg_common.database import Database, _CTX_VARS

_ROOT = Path(__file__).resolve().parents[2]
_KEY_DIR = _ROOT / ".secrets.local"


class _Req:
    """最小 Request 替身：只用到 client.host / headers / url / method。"""

    def __init__(self, ip="10.1.2.3", headers=None, url="http://svc/api/v1/x", method="POST"):
        self.client = type("C", (), {"host": ip})()
        self.headers = {k.lower(): v for k, v in (headers or {}).items()}
        self.url = url
        self.method = method


class _Conn:
    """记录 set_user_context 下发的 SET 语句。"""

    def __init__(self, username=None):
        self.username = username
        self.calls: list[tuple[str, tuple]] = []

    async def fetchval(self, sql, *args):
        return self.username

    async def execute(self, sql, *args):
        self.calls.append((sql, args))


@pytest.fixture(autouse=True)
def _isolate_context():
    ac.set_request_context({})
    get_settings().trusted_proxy_cidrs = ""
    yield
    get_settings().trusted_proxy_cidrs = ""


def test_context_var_list_is_the_authoritative_eight():
    assert ac.AUDIT_CONTEXT_VARS == (
        "@app_user_id", "@app_user_name", "@app_module", "@app_role",
        "@app_ip", "@app_user_agent", "@app_url", "@app_method",
    )


def test_transaction_reset_covers_every_context_var():
    """复位清单与写入清单同源：漏一项就会让连接回池后串号。"""
    assert set(_CTX_VARS) == set(ac.AUDIT_CONTEXT_VARS)


def test_xff_ignored_unless_peer_is_trusted_proxy():
    headers = {"x-forwarded-for": "203.0.113.9, 10.0.0.1"}
    assert ac.client_ip_of(_Req(ip="10.1.2.3", headers=headers)) == "10.1.2.3"

    get_settings().trusted_proxy_cidrs = "10.1.2.0/24"
    assert ac.client_ip_of(_Req(ip="10.1.2.3", headers=headers)) == "203.0.113.9"

    get_settings().trusted_proxy_cidrs = "192.0.2.0/24"
    assert ac.client_ip_of(_Req(ip="10.1.2.3", headers=headers)) == "10.1.2.3"


def test_xff_non_ip_first_segment_falls_back_to_peer():
    get_settings().trusted_proxy_cidrs = "10.1.2.3/32"
    req = _Req(ip="10.1.2.3", headers={"x-forwarded-for": "unknown, 10.1.2.3"})
    assert ac.client_ip_of(req) == "10.1.2.3"


def test_capture_clips_to_column_widths():
    get_settings().trusted_proxy_cidrs = "10.1.2.3/32"
    req = _Req(
        ip="10.1.2.3",
        headers={"user-agent": "U" * 400, "x-forwarded-for": "203.0.113.9"},
        url="http://svc/" + "p" * 400,
        method="PATCH",
    )
    ctx = ac.capture(req)
    assert len(ctx[ac.USER_AGENT_VAR]) == 256
    assert len(ctx[ac.URL_VAR]) == 256
    assert ctx[ac.IP_VAR] == "203.0.113.9"
    assert ctx[ac.METHOD_VAR] == "PATCH"
    assert set(ctx) == set(ac.REQUEST_VARS)


def test_role_requires_signature_valid_bearer():
    assert ac.role_of(_Req(headers={})) is None
    assert ac.role_of(_Req(headers={"authorization": "Bearer not-a-jwt"})) is None
    if not (_KEY_DIR / "jwt-private.pem").exists():
        pytest.skip("本地 JWT 密钥不存在（.secrets.local/）")

    from ywjg_common.security import create_access_token

    get_settings().jwt_private_key_path = str(_KEY_DIR / "jwt-private.pem")
    get_settings().jwt_public_key_path = str(_KEY_DIR / "jwt-public.pem")
    token, _, _ = create_access_token(user_id=7, username="qa", role_code="auditor")
    assert ac.role_of(_Req(headers={"authorization": f"Bearer {token}"})) == "auditor"


def test_set_user_context_writes_all_eight_variables():
    conn = _Conn(username="zhang")
    ac.set_request_context({
        ac.IP_VAR: "1.1.1.1", ac.USER_AGENT_VAR: "UA", ac.URL_VAR: "/x",
        ac.METHOD_VAR: "PUT", ac.ROLE_VAR: "admin",
    })
    asyncio.run(Database().set_user_context(conn, 42, "zhang", "institution"))

    sql, args = conn.calls[-1]
    names = [seg.strip().split("=")[0].strip() for seg in sql.split("SET", 1)[1].split(",")]
    assert names == list(ac.AUDIT_CONTEXT_VARS)
    assert args == ("42", "zhang", "institution", "admin", "1.1.1.1", "UA", "/x", "PUT")


def test_set_user_context_nulls_request_vars_outside_request():
    """后台任务/迁移写库时不得继承上一个请求的 IP/UA/URL/方法/角色。"""
    conn = _Conn()
    ac.set_request_context({})
    asyncio.run(Database().set_user_context(conn, 9, "svc", "job"))
    assert conn.calls[-1][1] == ("9", "svc", "job", None, None, None, None, None)


def test_set_user_context_role_override_for_login_without_token():
    conn = _Conn(username="op")
    ac.set_request_context({ac.ROLE_VAR: None})
    asyncio.run(
        Database().set_user_context(conn, 1, "op", "auth", role="user_admin")
    )
    assert conn.calls[-1][1][3] == "user_admin"
