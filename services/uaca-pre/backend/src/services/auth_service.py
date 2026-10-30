"""认证服务：登录、登出、刷新、当前用户。

修复记录（2026-10-28 代码审核批次）：
- UACA-P1B [P1] refresh 轮换改用 redis_client.consume()（GETDEL 原子），
  消除 GET→DEL 两步的 TOCTOU 重放窗口（对齐共享库 SHR-003）
- UACA-P2B [P2] 登录防枚举：用户不存在时对 dummy hash 跑一次 bcrypt（恒定时间）；
  禁用/密码错/不存在统一返回"用户名或密码错误"（禁用原因仅留日志）
- UACA-P2C [P2] 登录失败增加 IP 维度限流：login:fail:ip:{ip} 15 分钟窗口 20 次
- UACA-P2F [P2] 登出黑名单 TTL 改按 access token 剩余有效期计算（exp - now）
- UACA-P3B [P3] login_max_fail/login_lock_minutes 改 $n 绑定；institution 全限定
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from ..config import get_settings
from ..core.audit_context import apply_audit_session, current_request_ip, current_user_agent
from ..core.exceptions import AuthError
from ..core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from ..database import db
from ..redis_client import redis_client
from ..schemas.login import LoginRequest, UserInfo
from ..sql import auth as auth_sql
from .user_service import build_user_info

logger = logging.getLogger(__name__)

# Refresh Token Redis key 前缀
RT_KEY_PREFIX = "rt:"
# 用户令牌世代 key 前缀（改密/重置密码 bump，吊销该用户全部 refresh token；
# bump 与 TTL 由 user_service._revoke_refresh_tokens 写入，TTL 与 refresh 有效期一致 7 天）
EPOCH_KEY_PREFIX = "rt-epoch:"
# UACA-P2C：IP 维度登录失败限流（密码喷洒面）——15 分钟窗口 20 次失败
_IP_FAIL_KEY_PREFIX = "login:fail:ip:"
_IP_FAIL_LIMIT = 20
_IP_FAIL_WINDOW_SECONDS = 15 * 60


def _db_now_naive() -> datetime:
    """MySQL 会话时区 +08:00，DATETIME 列存取均为 naive 北京时间，比较须用同基准。"""
    return (datetime.now(timezone.utc) + timedelta(hours=8)).replace(tzinfo=None)


_RT_EPOCH_PREFIX = "rt-epoch:"

# UACA-P2B：dummy hash（懒生成一次，cost=12）——用户不存在时也跑一次 bcrypt 校验，
# 使"用户不存在"与"密码错误"的响应耗时一致，杜绝按耗时的账户枚举。
_dummy_hash: Optional[str] = None


def _get_dummy_hash() -> str:
    """惰性生成一次性 bcrypt dummy hash（模块级缓存，全程仅生成一次）。"""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = hash_password("uaca-anti-enumeration-dummy")
    return _dummy_hash


def _ip_fail_key(ip: Optional[str]) -> str:
    return f"{_IP_FAIL_KEY_PREFIX}{ip or 'unknown'}"


async def _ip_fail_window_check(ip: Optional[str]) -> None:
    """UACA-P2C：窗口内失败次数超限则直接拒绝（redis_client 降级抽象已兼容内存模式）。

    值格式 "{count}:{window_end_epoch}"：固定窗口，读改写保留原窗口截止时间，
    不因持续失败而无限顺延；窗口结束后首次失败重置计数。
    """
    key = _ip_fail_key(ip)
    raw = await redis_client.get(key)
    now = int(time.time())
    if raw:
        try:
            count_s, _, end_s = raw.partition(":")
            count = int(count_s)
            window_end = int(end_s)
        except ValueError:
            count, window_end = 0, 0
        if window_end > now:
            if count >= _IP_FAIL_LIMIT:
                logger.warning(
                    "[UACA-P2C] IP 登录失败限流触发: ip=%s count=%s", ip, count
                )
                raise AuthError("登录失败次数过多，请 15 分钟后重试")
            return
    # 窗口外（或无记录）：由失败路径负责写入新窗口，此处直接放行


async def _ip_fail_record(ip: Optional[str]) -> None:
    """UACA-P2C：记录一次登录失败（新窗口写入 TTL；窗口内累加计数）。"""
    key = _ip_fail_key(ip)
    now = int(time.time())
    raw = await redis_client.get(key)
    count, window_end = 0, 0
    if raw:
        try:
            count_s, _, end_s = raw.partition(":")
            count = int(count_s)
            window_end = int(end_s)
        except ValueError:
            count, window_end = 0, 0
    if window_end <= now:
        count, window_end = 0, now + _IP_FAIL_WINDOW_SECONDS
    count += 1
    await redis_client.set(key, f"{count}:{window_end}", expire=max(window_end - now, 1))


async def _current_epoch(user_id: int) -> str:
    return await redis_client.get(f"{_RT_EPOCH_PREFIX}{user_id}") or "0"


async def _audit_login(success: bool, user_id: Optional[int], username: str,
                       role_code: Optional[str], detail: Optional[str]) -> None:
    """登录成功/失败写精简审计行（UACA-020）：不落全行 JSON，带 IP/UA。"""
    try:
        await db.execute(
            auth_sql.AUDIT_LOGIN_INSERT,
            user_id,
            username,
            role_code,
            "LOGIN" if success else "LOGIN_FAIL",
            str(user_id) if user_id is not None else None,
            detail,
            current_request_ip(),
            current_user_agent(),
            1 if success else 0,
        )
    except Exception:  # 审计失败不影响主流程
        logger.warning("登录审计落库失败", exc_info=True)


async def login(req: LoginRequest) -> dict:
    """登录流程：IP 限流 → 校验账户 → 校验密码 → 检查锁定 → 生成双令牌。"""
    settings = get_settings()
    login_ip = current_request_ip()

    # 0. UACA-P2C：IP 维度失败限流（密码喷洒防护），先于任何账户查询
    await _ip_fail_window_check(login_ip)

    # 1. 查询用户
    row = await db.fetchrow(auth_sql.LOGIN_USER_BY_USERNAME, req.username)

    # 2. 用户不存在：对 dummy hash 跑一次 bcrypt 保持恒定耗时（UACA-P2B 防枚举），
    #    统一返回"用户名或密码错误"
    if row is None or row["is_deleted"]:
        await _ip_fail_record(login_ip)
        verify_password(req.password, _get_dummy_hash())
        raise AuthError("用户名或密码错误")

    # 3. 账户状态校验（UACA-P2B：禁用不外显，统一"用户名或密码错误"，原因留日志）
    if row["status"] != 1:
        logger.warning(
            "[UACA-P2B] 登录被拒（账户禁用）: username=%s ip=%s", row["username"], login_ip
        )
        await _ip_fail_record(login_ip)
        verify_password(req.password, row["password_hash"])
        raise AuthError("用户名或密码错误")

    # 4. 锁定校验
    locked_until = row["locked_until"]
    if locked_until is not None and locked_until > _db_now_naive():
        raise AuthError(f"账户已锁定，请于 {locked_until.strftime('%H:%M')} 后重试")

    # 5. 密码校验（UACA-007：失败计数原子自增，先自增后读判定，杜绝读-改-写竞态；
    #    借用户变量确定阈值判断使用的正是本次自增后的计数，避免提前一次锁定。
    #    UACA-P3B：阈值/时长配置改 $n 绑定，不再内插 f-string）
    if not verify_password(req.password, row["password_hash"]):
        await db.execute(
            auth_sql.LOGIN_FAIL_BUMP,
            row["id"], settings.login_max_fail, settings.login_lock_minutes,
        )
        state = await db.fetchrow(auth_sql.LOGIN_FAIL_STATE, row["id"])
        fail_now = int(state["login_fail_count"] or 0)
        await _ip_fail_record(login_ip)
        await _audit_login(False, row["id"], row["username"], row["role_code"],
                           f"密码错误（第 {fail_now} 次）")
        if state["locked_until"] is not None and state["locked_until"] > _db_now_naive():
            raise AuthError(f"密码错误次数过多，账户已锁定 {settings.login_lock_minutes} 分钟")
        raise AuthError(
            f"用户名或密码错误，剩余尝试 {settings.login_max_fail - fail_now} 次"
        )

    # 6. 登录成功：重置失败计数，记录登录时间（带审计上下文，触发器记真实用户；
    #    心跳类 UPDATE 不再产生全行审计，登录审计由 _audit_login 精简落库）
    async with db.transaction() as conn:
        await db.set_user_context(conn, row["id"], row["username"], "auth")
        await apply_audit_session(conn, row["role_code"])
        await conn.execute(auth_sql.LOGIN_SUCCESS_RESET, row["id"])

    # 7. 生成双令牌（携带 org_id 与令牌世代 epoch，UACA-006 吊销链）
    epoch = await _current_epoch(row["id"])
    access_token, access_jti, access_expire = create_access_token(
        user_id=row["id"],
        username=row["username"],
        role_code=row["role_code"],
        extra={"org_id": row.get("org_id"), "epoch": epoch},
    )
    refresh_token, refresh_jti, refresh_expire = create_refresh_token(
        user_id=row["id"], username=row["username"]
    )

    # 8. Refresh Token 存入 Redis（key: rt:{jti}，值 {user_id}:{epoch}）
    #    epoch 为用户令牌世代：改密/重置密码会 bump（rt-epoch:{uid}），旧 token 随即吊销
    await redis_client.set(
        f"{RT_KEY_PREFIX}{refresh_jti}",
        f"{row['id']}:{epoch}",
        expire=refresh_expire,
    )

    # 9. 构造用户信息（含 org_id）
    user_info = await build_user_info(row, [p for p in (row["perms"] or []) if p is not None])
    # 获取机构名称
    if row.get("org_id"):
        org_row = await db.fetchrow(auth_sql.ORG_INFO_BY_ID, row["org_id"])
        if org_row:
            user_info.org_id = row["org_id"]
            user_info.org_name = org_row["org_name"]
            user_info.org_level = org_row["org_level"]
            user_info.org_type = org_row["org_type"]
            user_info.org_bed_count = org_row["bed_count"]
            user_info.org_logo_url = org_row["logo_url"]

    # 密码是否过期需改密
    if row["password_expired_at"] is not None:
        user_info.need_change_password = (
            row["password_expired_at"] < _db_now_naive()
        )

    logger.info("用户登录成功: id=%s username=%s", row["id"], row["username"])
    await _audit_login(True, row["id"], row["username"], row["role_code"], None)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "Bearer",
        "expires_in": access_expire,
        "user": user_info.model_dump(),
    }


async def refresh(refresh_token: str) -> dict:
    """刷新令牌：轮换 Refresh Token（旧 token 立即作废，防重放）并签发新 Access Token。"""
    try:
        payload = decode_token(refresh_token)
    except Exception as e:
        raise AuthError("刷新令牌无效或已过期")

    if payload.get("type") != "refresh":
        raise AuthError("令牌类型错误")

    jti = payload.get("jti")
    # UACA-P1B：原子消费（GETDEL 语义，SHR-003）——校验+删除一步完成，
    # 同一 RT 并发刷新只有一个请求能胜出，其余一律 401（原 GET→DEL 两步存在 TOCTOU 重放窗口）
    stored = await redis_client.consume(f"{RT_KEY_PREFIX}{jti}")
    if stored is None:
        raise AuthError("刷新令牌已失效，请重新登录")

    # 值格式 {user_id}:{epoch}：epoch 与当前世代不一致 = 已被改密/重置吊销
    user_id_stored, _, token_epoch = stored.partition(":")
    current_epoch = await redis_client.get(f"{EPOCH_KEY_PREFIX}{payload['sub']}") or "0"
    if str(payload["sub"]) != user_id_stored or token_epoch != current_epoch:
        raise AuthError("刷新令牌已失效，请重新登录")

    # 重新签发 access token
    row = await db.fetchrow(auth_sql.REFRESH_USER_BY_ID, int(payload["sub"]))
    if row is None:
        raise AuthError("用户不存在")
    if row["status"] != 1:
        raise AuthError("账户已被禁用")

    access_token, _, access_expire = create_access_token(
        user_id=row["id"], username=row["username"], role_code=row["role_code"],
        extra={"epoch": current_epoch},
    )

    # 轮换：旧 refresh token 已在上面被原子消费作废，直接签发新的（防止旧 token 被重放）
    new_refresh_token, new_jti, new_expire = create_refresh_token(
        user_id=row["id"], username=row["username"]
    )
    await redis_client.set(
        f"{RT_KEY_PREFIX}{new_jti}",
        f"{row['id']}:{current_epoch}",
        expire=new_expire,
    )
    return {
        "access_token": access_token,
        "refresh_token": new_refresh_token,
        "token_type": "Bearer",
        "expires_in": access_expire,
    }


async def logout(refresh_token: Optional[str], access_jti: Optional[str] = None,
                 access_exp: Optional[int] = None) -> None:
    """登出：删除 Refresh Token；可选将 Access Token jti 加入黑名单。

    UACA-P2F：黑名单 TTL 按 access token 的 exp - now 计算（原 1800 硬编码与
    JWT_ACCESS_EXPIRE_MINUTES 解耦，改时效后会留下吊销空洞或无谓长驻）。
    """
    if refresh_token:
        try:
            payload = decode_token(refresh_token)
            if payload.get("type") == "refresh":
                jti = payload.get("jti")
                await redis_client.delete(f"{RT_KEY_PREFIX}{jti}")
        except Exception:
            # 即使令牌无效也视为登出成功
            pass

    if access_jti:
        now = int(time.time())
        remaining = int(access_exp) - now if access_exp else 0
        if remaining <= 0:
            return  # token 已自然过期，无需拉黑
        await redis_client.set(f"blacklist:{access_jti}", "1", expire=remaining)


async def get_current_user_info(user_id: int) -> dict:
    """获取当前用户完整信息。"""
    row = await db.fetchrow(auth_sql.ME_USER_FULL, user_id)
    if row is None:
        raise AuthError("用户不存在")

    user_info = await build_user_info(row, [p for p in (row["perms"] or []) if p is not None])
    # 获取机构信息
    if row.get("org_id"):
        org_row = await db.fetchrow(auth_sql.ORG_INFO_BY_ID, row["org_id"])
        if org_row:
            user_info.org_id = row["org_id"]
            user_info.org_name = org_row["org_name"]
            user_info.org_level = org_row["org_level"]
            user_info.org_type = org_row["org_type"]
            user_info.org_bed_count = org_row["bed_count"]
            user_info.org_logo_url = org_row["logo_url"]

    # UACA-012：/auth/me 与登录响应使用同一 计算，need_change_password 不再恒 false
    if row.get("password_expired_at") is not None:
        user_info.need_change_password = row["password_expired_at"] < _db_now_naive()
    return user_info.model_dump()
