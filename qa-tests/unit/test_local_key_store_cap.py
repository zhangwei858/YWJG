"""降级键存储容量闸门单测（CM-029 / cooperation 台账 T-5 残余）。

原实现只在"读到命中"时删过期键，长期运行进程里 rt:/blacklist: 键只增不减；
补闸门时最容易踩的坑是"顺手把最早的键淘汰掉"——blacklist:{jti} 是被淘汰的
那条 access token 的吊销凭证，提前淘汰等于让已登出的 token 复活，所以淘汰
顺序本身就是安全语义，必须用断言钉住。
"""
from __future__ import annotations

import asyncio
import time

import pytest

from ywjg_common import redis_client as rc
from ywjg_common.redis_client import RedisClient, _MEMORY_MAX_KEYS


@pytest.fixture()
def store(tmp_path):
    client = RedisClient()
    client._set_fallback_path(str(tmp_path / "keys.json"))
    return client


def test_expired_keys_are_swept_on_next_write(store):
    # 只改内存不落盘，模拟"过期键躺在内存里等被读到才删"的旧行为
    store._memory = {"dead:1": ("x", time.time() - 1), "alive:1": ("y", 0.0)}
    asyncio.run(store.set("trigger", "1", expire=60))
    assert "dead:1" not in store._memory
    assert "alive:1" in store._memory


def test_memory_and_file_stay_in_sync_after_sweep(store):
    store._memory = {"dead:1": ("x", time.time() - 1), "alive:1": ("y", 0.0)}
    asyncio.run(store.set("trigger", "1", expire=60))
    import json
    with open(store._fallback_path, encoding="utf-8") as f:
        on_disk = json.load(f)
    assert "dead:1" not in on_disk and set(on_disk) == set(store._memory)


def test_over_cap_evicts_oldest_non_blacklist(store, monkeypatch):
    monkeypatch.setattr(rc, "_MEMORY_MAX_KEYS", 10)
    # 黑名单键放在最前面：淘汰必须跳过它们，而不是按"最旧"一刀切
    store._memory = {**{f"blacklist:{i}": ("1", 0.0) for i in range(5)},
                     **{f"rt:{i}": (str(i), 0.0) for i in range(20)}}
    asyncio.run(store.set("rt:newcomer", "v", expire=60))
    kept_blacklist = [k for k in store._memory if k.startswith("blacklist:")]
    assert len(store._memory) <= 10
    assert len(kept_blacklist) == 5, "吊销记录不得被容量淘汰"
    assert "rt:0" not in store._memory and "rt:newcomer" in store._memory


def test_blacklist_only_over_cap_keeps_revocations(store, monkeypatch):
    monkeypatch.setattr(rc, "_MEMORY_MAX_KEYS", 2)
    original = {f"blacklist:{i}": ("1", 0.0) for i in range(6)}
    store._memory = dict(original)
    asyncio.run(store.set("trigger", "1", expire=60))
    assert {k: v for k, v in store._memory.items() if k.startswith("blacklist:")} == original


def test_cap_constant_is_sane():
    assert _MEMORY_MAX_KEYS > 0
