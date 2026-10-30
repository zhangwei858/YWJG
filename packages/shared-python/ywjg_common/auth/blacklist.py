"""登出黑名单消费（SHR-002 / 审核 S1）。

写入点：auth_service.logout() 将 access token 的 jti 写入 `blacklist:{jti}`
（TTL 1800s ≈ access token 最长剩余有效期）。
消费点：各服务 core/dependencies.py 的 get_current_user 在 decode_token
之后调用本模块的 assert_jti_not_blacklisted()，命中即 401。

容错约定：Redis 不可用（连接失败/超时）时静默跳过校验并记 warning 日志——
黑名单是"登出即时吊销"的增强语义，依赖不可用时不应阻断正常请求，
令牌仍有 exp 自然过期兜底（规范 §0.2 可用性优先于吊销即时性）。
"""
from __future__ import annotations

import logging
from typing import Any, Callable

logger = logging.getLogger(__name__)

# 登出黑名单 Redis key 前缀（与 auth_service.logout 写入侧一致）
BLACKLIST_KEY_PREFIX = "blacklist:"


async def assert_jti_not_blacklisted(
    redis_client: Any,
    auth_error: Callable[[str], Exception],
    jti: str,
) -> None:
    """校验 access token 的 jti 是否已被登出拉黑；命中抛 auth_error。

    Args:
        redis_client: 共享 Redis 客户端单例（ywjg_common.redis_client.redis_client，
            REDIS_ENABLED=false 时为本地文件降级存储，语义一致）。
        auth_error: 各服务本地 AuthError 异常类（401），由调用方注入以保持
            异常体系归属各服务（与 deps.configure() 注入 auth_error 同理）。
        jti: access token 的 jti 声明（decode_token 的 require 列表已强制存在）。

    Raises:
        auth_error: jti 命中黑名单（该令牌已登出）。
    """
    try:
        hit = await redis_client.get(f"{BLACKLIST_KEY_PREFIX}{jti}")
    except Exception as exc:  # 依赖不可用不应阻断认证（可用性优先）
        logger.warning("登出黑名单查询失败（跳过校验）：jti=%s err=%s", jti, exc)
        return
    if hit:
        raise auth_error("登录已失效，请重新登录")
