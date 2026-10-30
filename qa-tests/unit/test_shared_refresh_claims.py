"""refresh 签出声明与角色软删校验单测（CM-006 / CM-027）。

两条都属于"刷新一次就把身份改窄"型缺陷：丢 org_id 会让依赖机构隔离的请求在
刷新后突然越权或查空；角色被软删却在刷新时不校验，等于继续签发一张看似正常、
到业务接口才被 guard 拒掉的 token——报错点离原因越远越难排查。
用例既断言 token 声明，也断言 SQL 文本里的 LEFT JOIN/软删条件，防止只改一边。
"""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from ywjg_common import security
from ywjg_common.auth import auth_service
from ywjg_common.auth import deps as auth_deps
from ywjg_common.auth.deps import configure
from ywjg_common.config import Settings
from ywjg_common.exceptions import AuthError
from ywjg_common.security import create_refresh_token, decode_token

_ROOT = Path(__file__).resolve().parents[2]
_KEY_DIR = _ROOT / ".secrets.local"


@pytest.fixture(autouse=True)
def isolated_deps():
    """configure() 写的是模块级全局，跑完必须还原，否则替身会漏给后续用例。"""
    saved = dict(auth_deps._DEPS)
    yield
    auth_deps._DEPS.clear()
    auth_deps._DEPS.update(saved)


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


class FakeDB:
    """只承担 refresh 的那一条 SELECT：返回行 + 记录 SQL 文本。"""

    def __init__(self, row):
        self.row = row
        self.sql = []

    async def fetchrow(self, sql, *args):
        self.sql.append(sql)
        return self.row


class FakeRedis:
    def __init__(self, store=None):
        self.store = dict(store or {})
        self.written = []

    async def consume(self, key):
        return self.store.pop(key, None)

    async def get(self, key):
        return self.store.get(key)

    async def set(self, key, value, expire=None):
        self.written.append((key, value, expire))
        self.store[key] = value


def _make_rt(user_id=7):
    token, issued_jti, _ = create_refresh_token(user_id=user_id, username="user_admin")
    return token, issued_jti


def _store_for(user_id, jti, epoch):
    return {
        f"{auth_service.RT_KEY_PREFIX}{jti}": f"{user_id}:{epoch}",
        f"{auth_service.EPOCH_KEY_PREFIX}{user_id}": epoch,
    }


def _run_refresh(row, user_id=7, epoch="5"):
    """把共享 refresh 的三条依赖（db/redis/AuthError）换成替身跑一次。"""
    rt, issued_jti = _make_rt(user_id)
    db = FakeDB(row)
    redis_client = FakeRedis(_store_for(user_id, issued_jti, epoch))
    configure(db=db, redis=redis_client, auth_error=AuthError)
    result = asyncio.run(auth_service.refresh(rt))
    return result, db, redis_client


OK_ROW = {"id": 7, "username": "user_admin", "status": 1, "org_id": 3, "role_code": "admin"}


# =====================================================
# CM-006：刷新后的 access token 必须仍带 org_id（与 epoch 世代）
# =====================================================
def test_refresh_token_keeps_org_id_claim(jwt_settings):
    result, _, _ = _run_refresh(OK_ROW)
    claims = decode_token(result["access_token"])
    assert claims["org_id"] == 3
    assert claims["type"] == "access"
    assert claims["role"] == "admin"


def test_refresh_token_carries_current_epoch(jwt_settings):
    # 缺 epoch 的刷新 token 会绕过"改密即吊销"链（guard 只在声明存在时比对世代）
    result, _, _ = _run_refresh(OK_ROW, epoch="9")
    claims = decode_token(result["access_token"])
    assert str(claims["epoch"]) == "9"


def test_refresh_sql_projects_org_id(jwt_settings):
    _, db, _ = _run_refresh(OK_ROW)
    assert "u.org_id" in db.sql[0]


def test_rotated_refresh_token_keeps_epoch_value(jwt_settings):
    # 轮换后的 rt:{jti} 值仍是 {user_id}:{epoch}，否则下一次刷新必然自断
    result, _, redis_client = _run_refresh(OK_ROW, epoch="9")
    claims = decode_token(result["refresh_token"])
    assert redis_client.store[f"{auth_service.RT_KEY_PREFIX}{claims['jti']}"] == "7:9"


# =====================================================
# CM-027：角色软删要在刷新时干净拒绝
# =====================================================
def test_refresh_sql_filters_soft_deleted_role(jwt_settings):
    _, db, _ = _run_refresh(OK_ROW)
    sql = db.sql[0]
    assert "LEFT JOIN" in sql and "r.is_deleted = 0" in sql


def test_refresh_rejects_soft_deleted_role(jwt_settings):
    # LEFT JOIN 下角色被软删 → role_code 为 NULL；旧实现会直接签出无角色 token
    row = dict(OK_ROW, role_code=None)
    with pytest.raises(AuthError, match="角色已失效"):
        _run_refresh(row)


def test_refresh_rejects_missing_user(jwt_settings):
    with pytest.raises(AuthError, match="用户不存在"):
        _run_refresh(None)


def test_refresh_rejects_disabled_account(jwt_settings):
    with pytest.raises(AuthError, match="账户已被禁用"):
        _run_refresh(dict(OK_ROW, status=0))


def test_refresh_rejects_stale_epoch(jwt_settings):
    # 改密/重置后世代 bump，旧 RT 必须当场失效（SHR-003/UACA-006 既有语义，此处锁死）
    rt, issued_jti = _make_rt(user_id=7)
    db = FakeDB(OK_ROW)
    redis_client = FakeRedis(_store_for(7, issued_jti, "3"))
    redis_client.store[f"{auth_service.EPOCH_KEY_PREFIX}7"] = "4"
    configure(db=db, redis=redis_client, auth_error=AuthError)
    with pytest.raises(AuthError, match="刷新令牌已失效"):
        asyncio.run(auth_service.refresh(rt))
