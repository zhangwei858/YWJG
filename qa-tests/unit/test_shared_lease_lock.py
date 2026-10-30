"""lease 型键（分布式锁）在降级文件存储里的语义单测（DF-008）。

data-front 调度器的同任务互斥从"进程内 dict"换成了共享降级存储上的 SET NX + 心跳续租 +
CAS 释放。三个原语只要有一个不是原子的，故障形态就是"同一任务双跑、水位互相覆盖"：
- set_if_absent 非原子 → 两个 worker 同时占锁；
- compare_delete 写成 GET+DEL → 慢 worker 收尾时删掉快 worker 刚占的新锁；
- 租约键被容量闸门淘汰 → 锁静默消失，与前两者同一个现场。
所以这里除了断言返回值，还断言"淘汰跳过租约键"与"租约标记跨进程（落盘第三位）可见"。
真 Redis 分支走同样的 Lua 语义，由 .logs/qa/b7b_verify.mjs 在 live 侧覆盖。
"""
from __future__ import annotations

import asyncio
import json
import time

import pytest

from ywjg_common import redis_client as rc
from ywjg_common.redis_client import RedisClient

LOCK = "df:sync:lock:1"


@pytest.fixture()
def store(tmp_path):
    client = RedisClient()
    client._set_fallback_path(str(tmp_path / "keys.json"))
    return client


def run(fn):
    asyncio.run(fn())


# =====================================================
# SET NX：占锁互斥
# =====================================================
def test_second_holder_cannot_take_the_lease(store):
    async def scenario():
        assert await store.set_if_absent(LOCK, "aaa", 60) is True
        assert await store.set_if_absent(LOCK, "bbb", 60) is False
    run(scenario)
    assert store._mem_get(LOCK) == "aaa", "抢占失败不得覆盖持有者的 token"


def test_lease_is_free_again_after_ttl(store):
    """崩溃的 worker 不能永久占锁：TTL 到期后必须能被下一个进程抢到。"""
    async def scenario():
        assert await store.set_if_absent(LOCK, "aaa", -1) is True
        assert await store.set_if_absent(LOCK, "bbb", 60) is True
    run(scenario)
    assert store._mem_get(LOCK) == "bbb"


def test_renew_only_extends_for_the_holder(store):
    async def scenario():
        await store.set_if_absent(LOCK, "aaa", 60)
        assert await store.renew(LOCK, "wrong-token", 60) is False
        assert await store.renew(LOCK, "aaa", 120) is True
    run(scenario)
    assert store._memory[LOCK][1] > time.time() + 100, "续租必须推后到期时间"


def test_renew_fails_on_a_dropped_lease(store):
    async def scenario():
        assert await store.renew(LOCK, "aaa", 60) is False
    run(scenario)


# =====================================================
# CAS 释放：绝不删别人的锁
# =====================================================
def test_release_with_the_wrong_token_leaves_the_lease(store):
    """GET+DEL 的两步实现会在这里"通过"——所以断言的是"键仍在"而不是"没报错"。"""
    async def scenario():
        await store.set_if_absent(LOCK, "aaa", 60)
        assert await store.compare_delete(LOCK, "bbb") is False
        assert store._mem_get(LOCK) == "aaa"
        assert await store.compare_delete(LOCK, "aaa") is True
        assert store._mem_get(LOCK) is None
    run(scenario)


def test_release_of_a_nonexistent_lease_is_silent(store):
    async def scenario():
        assert await store.compare_delete(LOCK, "aaa") is False
    run(scenario)


def test_reacquire_after_release(store):
    async def scenario():
        await store.set_if_absent(LOCK, "aaa", 60)
        await store.compare_delete(LOCK, "aaa")
        assert await store.set_if_absent(LOCK, "bbb", 60) is True
    run(scenario)


# =====================================================
# 容量闸门：租约键不参与淘汰（CM-029 与 DF-008 的交叉点）
# =====================================================
def test_over_cap_keeps_lease_keys(store, monkeypatch):
    monkeypatch.setattr(rc, "_MEMORY_MAX_KEYS", 3)

    async def scenario():
        assert await store.set_if_absent(LOCK, "aaa", 600) is True
        for i in range(10):
            await store.set(f"rt:{i}", str(i), expire=600)
    run(scenario)
    assert LOCK in store._memory, "锁键被容量淘汰 = 同一任务双跑"
    assert len(store._memory) <= 3


def test_lease_flag_survives_the_file_round_trip(store):
    """跨进程可见：另一个 worker 重新加载文件后仍知道这是租约键，不把它挤掉。"""
    async def scenario():
        await store.set_if_absent(LOCK, "aaa", 600)
    run(scenario)
    with open(store._fallback_path, encoding="utf-8") as f:
        assert json.load(f)[LOCK][2] == 1

    other = RedisClient()
    other._set_fallback_path(store._fallback_path)

    async def second():
        assert await other.set_if_absent(LOCK, "bbb", 600) is False
    run(second)
    assert LOCK in other._leases


def test_released_lease_is_gone_from_disk(store):
    async def scenario():
        await store.set_if_absent(LOCK, "aaa", 600)
        await store.compare_delete(LOCK, "aaa")
        await store.set("plain", "v", expire=600)
    run(scenario)
    assert LOCK not in store._leases
    with open(store._fallback_path, encoding="utf-8") as f:
        assert LOCK not in json.load(f)


def test_lease_exemption_does_not_stop_expired_sweep(store):
    """豁免只给租约键：普通过期键的清扫语义不能被顺手放宽。"""
    async def scenario():
        store._memory = {"dead:1": ("x", time.time() - 1), LOCK: ("t", time.time() + 600)}
        store._leases = {LOCK}
        await store.set("trigger", "1", expire=60)
    run(scenario)
    assert "dead:1" not in store._memory
    assert LOCK in store._memory
