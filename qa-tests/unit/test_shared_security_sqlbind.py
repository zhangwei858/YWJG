"""共享包安全/SQL 层单测：LIKE 通配符转义、bcrypt 预哈希、JWT 核心声明保护。

对应审计批次 B1a（CM-023 / SHR-029 / SHR-033）。这三条都属于"边界输入改变语义"
型缺陷，用断言固定语义比逐处审查可靠：转义函数一处漏用会在查询里留下全表匹配，
预哈希漏兼容会让存量账号登录不上，extra 覆盖核心声明则等于自行签发提权令牌。
"""
from __future__ import annotations

from pathlib import Path

import bcrypt
import pytest

from ywjg_common import security
from ywjg_common.config import Settings
from ywjg_common.security import (
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)
from ywjg_common.sqlbind import LIKE_ESCAPE_SQL, bind, like_contains, like_prefix

_ROOT = Path(__file__).resolve().parents[2]
_KEY_DIR = _ROOT / ".secrets.local"


# =====================================================
# CM-023：LIKE 通配符转义
# =====================================================
def test_escape_like_neutralises_wildcards():
    # 首尾的 % 是我们自己加的通配符，用户输入的 %/_ 必须带反斜杠
    assert like_contains("%") == "%\\%%"
    assert like_contains("_") == "%\\_%"
    # 反斜杠必须先转义，否则 "a\b" 会连带把后续替换结果再转义一遍
    assert like_contains("a\\b") == "%a\\\\b%"
    assert like_prefix("100%_") == "100\\%\\_%"


def test_like_pattern_reaches_sql_as_escaped_literal():
    sql = bind(
        "SELECT id FROM audit_log WHERE user_name LIKE $1" + LIKE_ESCAPE_SQL,
        [like_contains("50%")],
    )
    # 渲染后的字面量含 ESCAPE 子句，且转义反斜杠在 SQL 文本里被再次加倍
    assert "ESCAPE '\\\\'" in sql
    assert "LIKE '%50\\\\%%'" in sql


def test_plain_input_still_matches_as_substring():
    assert like_contains("admin") == "%admin%"
    assert bind("WHERE a LIKE $1" + LIKE_ESCAPE_SQL, [like_contains("admin")]).endswith(
        "LIKE '%admin%' ESCAPE '\\\\'"
    )


# =====================================================
# SHR-029：bcrypt 72 字节截断
# =====================================================
def test_new_hash_is_prefixed_and_round_trips():
    h = hash_password("Adm1n@2026!")
    assert h.startswith("v2$")
    assert len(h) == 63  # v2$ + 60 位 bcrypt，落在 VARCHAR(256) 内
    assert verify_password("Adm1n@2026!", h) is True
    assert verify_password("Adm1n@2026", h) is False


def test_over_72_byte_password_is_not_truncated():
    """修复前：hash_password 直接抛 ValueError（500），两个前 72 字节相同的长口令等价。"""
    long_a = "A" * 80 + "-tail-one"
    long_b = "A" * 80 + "-tail-two"
    h = hash_password(long_a)
    assert verify_password(long_a, h) is True
    # 关键断言：仅尾部不同即不再互认（截断语义下必然互认）
    assert verify_password(long_b, h) is False


def test_multibyte_password_hashing_does_not_raise():
    pw = "密码口令" * 20  # 160 个多字节字符 = 480 字节
    h = hash_password(pw)
    assert verify_password(pw, h) is True


def test_legacy_and_pgcrypto_hashes_still_verify():
    """无 v2$ 前缀的存量哈希（含 pgcrypto crypt() 的 $2a$）必须继续可登录。"""
    plain = "Legacy@2026!"
    legacy = bcrypt.hashpw(plain.encode(), bcrypt.gensalt(rounds=4)).decode()
    assert not legacy.startswith("v2$")
    assert verify_password(plain, legacy) is True
    assert verify_password("wrong", legacy) is False
    assert verify_password("", legacy) is False


def test_burn_password_verify_matches_real_cost_branch():
    """用户名不存在分支必须走与真实校验同一条预哈希路径（恒时化，UACA-022）。"""
    security.burn_password_verify("x" * 200)  # 修复前此处 ValueError → 登录 500
    security.burn_password_verify("")


# =====================================================
# SHR-033：extra 不得覆盖核心声明
# =====================================================
@pytest.fixture()
def jwt_settings(monkeypatch):
    settings = Settings(
        jwt_private_key_path=str(_KEY_DIR / "jwt-private.pem"),
        jwt_public_key_path=str(_KEY_DIR / "jwt-public.pem"),
        jwt_access_expire_minutes=30,
    )
    if not Path(settings.jwt_private_key_path).exists():
        pytest.skip("缺少 .secrets.local/jwt-private.pem（请先执行 start-dev.sh 生成）")
    monkeypatch.setattr(security, "get_settings", lambda: settings)
    return settings


@pytest.mark.parametrize("claimed", ["role", "type", "sub", "exp", "jti", "iss", "iat", "username", "pwd_expired"])
def test_extra_cannot_override_core_claims(jwt_settings, claimed):
    with pytest.raises(ValueError, match="核心 JWT 声明"):
        create_access_token(user_id=1, username="u", role_code="user", extra={claimed: "x"})


def test_extra_still_carries_non_core_claims(jwt_settings):
    token, jti, _ = create_access_token(
        user_id=7, username="user_admin", role_code="admin", extra={"org_id": 3}
    )
    payload = decode_token(token)
    assert payload["org_id"] == 3
    assert payload["sub"] == "7"
    assert payload["role"] == "admin"
    assert payload["type"] == "access"
    assert payload["jti"] == jti
