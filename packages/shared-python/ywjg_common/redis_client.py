"""共享 Redis 客户端：连接管理 + 未启用时同机文件降级存储。

AUTH-01/02 降级：Redis 未启用时使用本地文件存储 key -> (value, expire_at)，
get/set/delete 语义与 Redis 一致，保证 refresh 白名单与 logout 吊销在
单机多 worker / 多服务场景可用（SHR-005：原实现降级为进程内字典，
跨进程共享的 refresh 白名单语义被破坏，任一其他进程刷新必然 401）。

注意：文件降级只在"同一台机器"上成立；跨机/集群部署必须启用 Redis。
存储文件路径取 settings.local_key_store，缺省为系统临时目录。
"""
from __future__ import annotations
import asyncio
import json
import logging
import os
import tempfile
import time
from typing import Optional

import redis.asyncio as redis

from .config import get_settings

logger = logging.getLogger(__name__)

_DEFAULT_FALLBACK_FILE = os.path.join(
    tempfile.gettempdir(), "ywjg-local-key-store.json")

# CM-029：降级存储（无 Redis）的容量闸门。键只增不减会在长期运行的进程里
# 无上限增长（rt:/blacklist: 每登录、每登出各留一条），过期条目又只在被读到时才删。
_MEMORY_MAX_KEYS = 5000
# 吊销记录不参与常规淘汰：淘汰一条 blacklist:{jti} = 把已登出的 access token 放回可用状态。
_NO_EVICTION_PREFIX = "blacklist:"


class RedisClient:
    def __init__(self):
        self._client = None
        # 内存缓存：key -> (value, expire_at)；expire_at=0 表示永不过期
        self._memory: dict[str, tuple[str, float]] = {}
        # 降级文件（跨进程共享）；asyncio 锁只串行化本进程写，跨进程以整体重写保证弱一致
        self._fallback_path = _DEFAULT_FALLBACK_FILE
        self._file_loaded = False
        self._file_mtime = 0.0
        self._io_lock = asyncio.Lock()
        # DF-008：本进程登记过的租约键（文件存储里以第三位标记持久化，跨进程可见）。
        # 租约键不参与容量淘汰：挤掉一条锁键等于把正在跑的批次让给第二个 worker，
        # 故障形态是"同一任务双跑、水位互相覆盖"，比容量超限更贵。
        self._leases: set[str] = set()

    def _set_fallback_path(self, path: str) -> None:
        self._fallback_path = path
        self._file_loaded = False
        self._file_mtime = 0.0

    # ---------------------------------------------------------------- 文件持久化
    def _load_file_if_changed(self) -> None:
        """按键读时拉近文件最新内容（跨进程写入可见）。"""
        try:
            path = self._fallback_path
            mtime = os.path.getmtime(path) if os.path.exists(path) else 0
            if mtime != self._file_mtime:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                # 整体替换而非 merge：其他进程的 delete 才能在本进程可见
                # （写路径 set/delete 都同步落盘，内存与文件始终一致）
                loaded = {}
                leases = set()
                for k, item in (data or {}).items():
                    if isinstance(item, list) and len(item) >= 2:
                        loaded[k] = (str(item[0]), float(item[1]))
                        if len(item) >= 3 and item[2]:
                            leases.add(k)
                self._memory = loaded
                self._leases = leases
                self._file_mtime = mtime
        except Exception as exc:  # 文件损坏/占用不应拖垮认证
            logger.warning("本地降级存储读取失败（忽略）：%s", exc)

    def _prune(self) -> None:
        """容量闸门（CM-029）：先扫掉过期条目，仍超限再按插入序淘汰最旧的键。

        淘汰顺序按 dict 插入序（≈写入序），黑名单键跳过——吊销记录被提前淘汰
        等于让已登出的 access token 复活；若只剩黑名单键仍超限，则宁可超容量
        也保留吊销语义（记 WARN，正常量级不会走到这一步）。
        """
        now = time.time()
        for key in [k for k, (_, e) in self._memory.items() if e and e <= now]:
            self._memory.pop(key, None)
        if len(self._memory) <= _MEMORY_MAX_KEYS:
            return
        for key in list(self._memory):
            if len(self._memory) <= _MEMORY_MAX_KEYS:
                break
            if key.startswith(_NO_EVICTION_PREFIX) or key in self._leases:
                continue
            self._memory.pop(key, None)
        if len(self._memory) > _MEMORY_MAX_KEYS:
            logger.warning("降级存储仅剩黑名单/租约键且超过 %d 条，为保证登出吊销与分布式锁不回退，不予淘汰",
                           _MEMORY_MAX_KEYS)

    def _persist_file(self) -> None:
        """整体重写降级文件（临时文件 + 原子替换，避免读到半截 JSON）。"""
        path = self._fallback_path
        try:
            self._prune()
            clean = {k: ([v, e, 1] if k in self._leases else [v, e])
                     for k, (v, e) in self._memory.items()}
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path) or ".")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(clean, f, ensure_ascii=False)
            os.replace(tmp, path)
            self._file_mtime = os.path.getmtime(path)
        except Exception as exc:
            logger.warning("本地降级存储写入失败（仅进程内生效）：%s", exc)

    async def connect(self):
        settings = get_settings()
        if not settings.redis_enabled:
            if settings.local_key_store:
                self._set_fallback_path(settings.local_key_store)
            logger.warning(
                "Redis 未启用（REDIS_ENABLED=false），refresh 白名单降级为"
                "同机文件存储 %s（跨机部署必须启用 Redis）",
                self._fallback_path)
            return
        self._client = redis.Redis(host=settings.redis_host, port=settings.redis_port, password=settings.redis_password, decode_responses=True)
        await self._client.ping()
        logger.info("Redis 连接已建立")

    async def disconnect(self):
        if self._client:
            await self._client.close()
            self._client = None
            logger.info("Redis 连接已关闭")

    @property
    def client(self):
        if self._client is None:
            raise RuntimeError("Redis 未连接")
        return self._client

    @property
    def enabled(self) -> bool:
        """是否连了真实 Redis（False = 本地降级存储，跨 worker 语义有限）。"""
        return self._client is not None

    def _mem_get(self, key: str) -> Optional[str]:
        item = self._memory.get(key)
        if item is None:
            return None
        value, expire_at = item
        if expire_at and time.time() >= expire_at:
            self._memory.pop(key, None)
            return None
        return value

    async def get(self, key):
        if self._client is None:
            self._load_file_if_changed()
            return self._mem_get(key)
        return await self._client.get(key)

    async def set(self, key, value, expire=None):
        if self._client is None:
            async with self._io_lock:
                self._load_file_if_changed()
                self._memory[key] = (value, time.time() + expire if expire else 0.0)
                self._persist_file()
            return
        if expire:
            await self._client.setex(key, expire, value)
        else:
            await self._client.set(key, value)

    async def delete(self, key):
        if self._client is None:
            async with self._io_lock:
                self._load_file_if_changed()
                self._memory.pop(key, None)
                self._persist_file()
            return
        await self._client.delete(key)

    async def consume(self, key):
        """原子消费：取出值并删除该 key（GETDEL 语义）。

        SHR-003：refresh 白名单的校验+删除必须原子化——原实现 GET 与 DEL
        两步存在 TOCTOU 竞态，同一 refresh token 并发刷新时多个请求可同时
        通过校验并各自签发新 RT。
        """
        if self._client is not None:
            script = (
                "local v = redis.call('GET', KEYS[1]) "
                "if v then redis.call('DEL', KEYS[1]) end "
                "return v"
            )
            return await self._client.eval(script, 1, key)
        async with self._io_lock:
            self._load_file_if_changed()
            value = self._memory.pop(key, None)  # pop 同时保证原子删除（本进程）
            self._persist_file()
            if value is None:
                return None
            v, expire_at = value
            if expire_at and time.time() >= expire_at:
                return None
            return v

    # ------------------------------------------------------------------ 租约锁（DF-008）
    # 三步都要在"一次判定 + 一次写"里完成：改前调度器用 GET 再 DEL，两个 worker
    # 同时释放/同时占锁时会出现"删掉别人的锁"和"同一任务双跑"。
    _LUA_SETNX = ("if redis.call('SET', KEYS[1], ARGV[1], 'NX', 'EX', ARGV[2]) then return 1 end return 0")
    _LUA_RENEW = ("if redis.call('GET', KEYS[1]) == ARGV[1] "
                  "then return redis.call('EXPIRE', KEYS[1], ARGV[2]) end return 0")
    _LUA_RELEASE = ("if redis.call('GET', KEYS[1]) == ARGV[1] "
                    "then return redis.call('DEL', KEYS[1]) end return 0")

    async def set_if_absent(self, key: str, value: str, ttl: int) -> bool:
        """原子占锁：键不存在才写入并带 TTL；成功 True，被他人持有 False。"""
        if self._client is not None:
            return bool(await self._client.eval(self._LUA_SETNX, 1, key, value, int(ttl)))
        async with self._io_lock:
            self._load_file_if_changed()
            if self._mem_get(key) is not None:
                return False
            self._memory[key] = (value, time.time() + ttl)
            self._leases.add(key)
            self._persist_file()
            return True

    async def renew(self, key: str, token: str, ttl: int) -> bool:
        """心跳续租：只有当前持有者能续（锁 TTL 不必再按"最坏跑批时长"写死）。"""
        if self._client is not None:
            return bool(await self._client.eval(self._LUA_RENEW, 1, key, token, int(ttl)))
        async with self._io_lock:
            self._load_file_if_changed()
            if self._mem_get(key) != token:
                return False
            self._memory[key] = (token, time.time() + ttl)
            self._persist_file()
            return True

    async def compare_delete(self, key: str, token: str) -> bool:
        """CAS 释放：判定与删除原子化，绝不删别人的锁。"""
        if self._client is not None:
            return bool(await self._client.eval(self._LUA_RELEASE, 1, key, token))
        async with self._io_lock:
            self._load_file_if_changed()
            if self._mem_get(key) != token:
                return False
            self._memory.pop(key, None)
            self._leases.discard(key)
            self._persist_file()
            return True


redis_client = RedisClient()
