"""认证服务：登录、登出、刷新、当前用户。"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from ywjg_common.audit_context import (
    IP_VAR,
    METHOD_VAR,
    URL_VAR,
    USER_AGENT_VAR,
    current_request_context,
)

from ..config import get_settings
from ..core.exceptions import AuthError, ValidationError
from ..core.security import (
    burn_password_verify,
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from ..database import db
from ..redis_client import redis_client
from ..schemas.login import LoginRequest, UserInfo
from .user_service import build_user_info
import time

logger = logging.getLogger(__name__)

# Refresh Token Redis key 前缀
RT_KEY_PREFIX = "rt:"
# 用户令牌世代 key 前缀（改密/重置密码 bump，吊销该用户全部 refresh token）
EPOCH_KEY_PREFIX = "rt-epoch:"

# ==== ours UACA-P2C：IP 维度登录失败限流（密码喷洒防护，theirs 未覆盖，叠加）====
_IP_FAIL_KEY_PREFIX = "login:fail:ip:"
_IP_FAIL_LIMIT = 20
_IP_FAIL_WINDOW_SECONDS = 15 * 60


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


def _db_now_naive() -> datetime:
    """MySQL 会话时区 +08:00，DATETIME 列存取均为 naive 北京时间，比较须用同基准。"""
    return (datetime.now(timezone.utc) + timedelta(hours=8)).replace(tzinfo=None)


_RT_EPOCH_PREFIX = "rt-epoch:"


async def _current_epoch(user_id: int) -> str:
    return await redis_client.get(f"{_RT_EPOCH_PREFIX}{user_id}") or "0"


async def _audit_login(success: bool, user_id: Optional[int], username: str,
                       role_code: Optional[str], detail: Optional[str]) -> None:
    """登录成功/失败写精简审计行（UACA-020）：不落全行 JSON，带请求上下文。

    直插 audit_log 不经触发器，故请求侧列由共享审计上下文显式取值。
    """
    try:
        ctx = current_request_context()
        await db.execute(
            """
            INSERT INTO audit_log
                (user_id, user_name, user_role, module, action, target_type, target_id,
                 target_name, error_msg, request_url, request_method, request_ip,
                 user_agent, result, created_at, is_deleted)
            VALUES (COALESCE($1, 0), $2, $3, 'auth', $4, 'sys_user', $5, NULL, $6, $7, $8, $9, $10, $11, NOW(3), 0)
            """,
            user_id,
            username,
            role_code,
            "LOGIN" if success else "LOGIN_FAIL",
            str(user_id) if user_id is not None else None,
            detail,
            ctx.get(URL_VAR),
            ctx.get(METHOD_VAR),
            ctx.get(IP_VAR),
            ctx.get(USER_AGENT_VAR),
            1 if success else 0,
        )
    except Exception:  # 审计失败不影响主流程
        logger.warning("登录审计落库失败", exc_info=True)


async def login(req: LoginRequest) -> dict:
    """登录流程：IP 限流 → 校验账户 → 校验密码 → 检查锁定 → 生成双令牌。"""
    settings = get_settings()

    # UACA-P2C：IP 维度失败限流（密码喷洒防护），先于任何账户查询；
    # IP 取自共享审计上下文（add_audit_middleware 已写入 @app_ip）
    login_ip = current_request_context().get(IP_VAR)
    await _ip_fail_window_check(login_ip)

    # 1. 查询用户
    row = await db.fetchrow(
        """
        SELECT u.id, u.username, u.password_hash, u.real_name, u.status, u.is_deleted,
               u.login_fail_count, u.locked_until, u.last_login_at, u.password_expired_at,
               u.dept_id, u.org_id, r.role_code, r.role_name,
               JSON_ARRAYAGG(CASE WHEN p.perm_code IS NOT NULL THEN p.perm_code END) AS perms
        FROM sys_user u
        JOIN sys_role r ON u.role_id = r.id AND r.is_deleted = 0
        LEFT JOIN sys_role_permission rp ON rp.role_id = r.id
        LEFT JOIN sys_permission p ON rp.perm_id = p.id AND p.is_deleted = 0
        WHERE u.username = $1
        GROUP BY u.id, r.id
        """,
        req.username,
    )

    # 2. 用户不存在/已删除：统一返回"用户名或密码错误"（避免账户枚举）。
    #    UACA-022：该分支必须先烧一次同成本 bcrypt 再返回，否则 ~1.4ms vs ~385ms
    #    的耗时差本身就是用户名枚举 oracle；同时补一条 LOGIN_FAIL 审计，
    #    未在册用户名的爆破尝试也能留痕（user_id=0）
    if row is None or row["is_deleted"]:
        burn_password_verify(req.password)
        await _ip_fail_record(login_ip)
        await _audit_login(False, None, req.username[:64], None, "用户名或密码错误")
        raise AuthError("用户名或密码错误")

    # 3. 密码校验（UACA-007：失败计数原子自增，先自增后读判定，杜绝读-改-写竞态；
    #    借用户变量确定阈值判断使用的正是本次自增后的计数，避免提前一次锁定。
    #    UACA-022：状态/锁定判定后置于本步之后，禁用与锁定文案只暴露给已掌握密码者）
    if not verify_password(req.password, row["password_hash"]):
        settings_ = settings
        await db.execute(
            f"""
            UPDATE sys_user
            SET login_fail_count = @uaca_new_fail := login_fail_count + 1,
                locked_until = IF(@uaca_new_fail >= {settings_.login_max_fail},
                                  DATE_ADD(NOW(), INTERVAL {settings_.login_lock_minutes} MINUTE),
                                  locked_until)
            WHERE id = $1
            """,
            row["id"],
        )
        state = await db.fetchrow(
            "SELECT login_fail_count, locked_until FROM sys_user WHERE id = $1", row["id"]
        )
        fail_now = int(state["login_fail_count"] or 0)
        await _ip_fail_record(login_ip)
        await _audit_login(False, row["id"], row["username"], row["role_code"],
                           f"密码错误（第 {fail_now} 次）")
        # SHR-023 / UACA-022：失败分支对外只给统一文案。"剩余尝试 N 次"与
        # "密码错误次数过多，账户已锁定"都只在密码错误时出现，任何一句都等于
        # 向攻击者确认该用户名真实存在；锁定事实已写库并在第 4 步（密码正确时）提示。
        if state["locked_until"] is not None and state["locked_until"] > _db_now_naive():
            logger.warning(
                "用户 %s 连续密码错误 %s 次，账户已锁定 %s 分钟",
                row["username"], fail_now, settings.login_lock_minutes,
            )
        raise AuthError("用户名或密码错误")

    # 4. 账户状态/锁定校验（密码正确后才给出专属文案；锁定不回显解锁时间点）
    if row["status"] != 1:
        await _ip_fail_record(login_ip)
        await _audit_login(False, row["id"], row["username"], row["role_code"], "账户已禁用")
        raise AuthError("账户已被禁用，请联系管理员")
    locked_until = row["locked_until"]
    if locked_until is not None and locked_until > _db_now_naive():
        await _audit_login(False, row["id"], row["username"], row["role_code"], "账户已锁定")
        raise AuthError("账户已锁定，请稍后重试")

    # 5. 登录成功：重置失败计数，记录登录时间（带审计上下文，触发器记真实用户；
    #    心跳类 UPDATE 不再产生全行审计，登录审计由 _audit_login 精简落库）
    async with db.transaction() as conn:
        # 登录请求尚无 Bearer token，中间件取不到角色 → 用 DB 查出的 role_code 覆盖
        await db.set_user_context(conn, row["id"], row["username"], "auth",
                                  role=row["role_code"])
        await conn.execute(
            """
            UPDATE sys_user
            SET login_fail_count = 0, locked_until = NULL, last_login_at = NOW()
            WHERE id = $1
            """,
            row["id"],
        )

    # 6. 生成双令牌（携带 org_id 与令牌世代 epoch，UACA-006 吊销链）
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

    # 7. Refresh Token 存入 Redis（key: rt:{jti}，值 {user_id}:{epoch}）
    #    epoch 为用户令牌世代：改密/重置密码会 bump（rt-epoch:{uid}），旧 token 随即吊销
    await redis_client.set(
        f"{RT_KEY_PREFIX}{refresh_jti}",
        f"{row['id']}:{epoch}",
        expire=refresh_expire,
    )

    # 8. 构造用户信息（含 org_id）
    user_info = await build_user_info(row, [p for p in (row["perms"] or []) if p is not None])
    # 获取机构名称
    if row.get("org_id"):
        org_row = await db.fetchrow(
            "SELECT org_name, org_level, org_type, bed_count, logo_url FROM institution WHERE id = $1 AND is_deleted = 0",
            row["org_id"],
        )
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
    # SHR-003：原子消费（GETDEL 语义）——校验+删除一步完成，同一 RT 并发刷新只有一个
    # 请求能胜出，其余一律 401（原 GET→DEL 两步存在 TOCTOU 竞态，与共享实现 SHR-003 同源）
    stored = await redis_client.consume(f"{RT_KEY_PREFIX}{jti}")
    if stored is None:
        raise AuthError("刷新令牌已失效，请重新登录")

    # 值格式 {user_id}:{epoch}：epoch 与当前世代不一致 = 已被改密/重置吊销
    user_id_stored, _, token_epoch = stored.partition(":")
    current_epoch = await redis_client.get(f"{EPOCH_KEY_PREFIX}{payload['sub']}") or "0"
    if str(payload["sub"]) != user_id_stored or token_epoch != current_epoch:
        raise AuthError("刷新令牌已失效，请重新登录")

    # 重新签发 access token
    # CM-027：角色 LEFT JOIN 带 r.is_deleted = 0（与 login `:54`、共享 guard `:138` 同口径），
    # 角色被软删后在刷新时干净拒绝，而不是签出"看似正常"的 token 让后续请求 401
    row = await db.fetchrow(
        """
        SELECT u.id, u.username, u.status, u.org_id, r.role_code
        FROM sys_user u
        LEFT JOIN sys_role r ON u.role_id = r.id AND r.is_deleted = 0
        WHERE u.id = $1 AND u.is_deleted = 0
        """,
        int(payload["sub"]),
    )
    if row is None:
        raise AuthError("用户不存在")
    if row["role_code"] is None:
        raise AuthError("角色已失效，请联系管理员")
    if row["status"] != 1:
        raise AuthError("账户已被禁用")

    # CM-006：刷新必须带上 org_id（数据隔离依据），与 login 侧声明保持一致，
    # 否则用户刷新一次令牌就丢失机构归属
    access_token, _, access_expire = create_access_token(
        user_id=row["id"], username=row["username"], role_code=row["role_code"],
        extra={"org_id": row["org_id"], "epoch": current_epoch},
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


async def logout(refresh_token: Optional[str], access_jti: Optional[str] = None) -> None:
    """登出：删除 Refresh Token；可选将 Access Token jti 加入黑名单。"""
    if refresh_token:
        try:
            payload = decode_token(refresh_token)
            if payload.get("type") == "refresh":
                jti = payload.get("jti")
                await redis_client.delete(f"{RT_KEY_PREFIX}{jti}")
        except Exception:
            # 即使令牌无效也视为登出成功
            pass

    # SHR-002：Access Token jti 写入黑名单（至多 30 分钟，即 access 最长剩余期），
    # 六个服务的 get_current_user 均在共享 guard 里消费 blacklist:{jti}
    if access_jti:
        await redis_client.set(f"blacklist:{access_jti}", "1", expire=1800)


async def get_current_user_info(user_id: int) -> dict:
    """获取当前用户完整信息。"""
    row = await db.fetchrow(
        """
        SELECT u.id, u.username, u.real_name, u.status, u.is_deleted,
               u.dept_id, u.org_id, u.last_login_at, u.password_expired_at,
               r.role_code, r.role_name,
               JSON_ARRAYAGG(CASE WHEN p.perm_code IS NOT NULL THEN p.perm_code END) AS perms,
               d.dept_name
        FROM sys_user u
        JOIN sys_role r ON u.role_id = r.id AND r.is_deleted = 0
        LEFT JOIN department d ON u.dept_id = d.id AND d.is_deleted = 0
        LEFT JOIN sys_role_permission rp ON rp.role_id = r.id
        LEFT JOIN sys_permission p ON rp.perm_id = p.id AND p.is_deleted = 0
        WHERE u.id = $1 AND u.is_deleted = 0
        GROUP BY u.id, r.id, d.dept_name
        """,
        user_id,
    )
    if row is None:
        raise AuthError("用户不存在")

    user_info = await build_user_info(row, [p for p in (row["perms"] or []) if p is not None])
    # 获取机构信息
    if row.get("org_id"):
        org_row = await db.fetchrow(
            "SELECT org_name, org_level, org_type, bed_count, logo_url FROM institution WHERE id = $1 AND is_deleted = 0",
            row["org_id"],
        )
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
