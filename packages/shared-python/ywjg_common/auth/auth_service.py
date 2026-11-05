"""认证服务（共享实现）：登录、登出、刷新、当前用户。

原 administration / bern-drg / quota / cooperation-main 四份相同代码收敛于此
（docs/数据库Schema所有权与变更约定.md 2.4 V-4）。SQL 统一写 `public`.`表名`
限定——cooperation-main 默认库即 public，限定后语义不变。
uaca-pre 为 sys_user 登录态写路径的 owner，保留其本地实现，不经本模块。

依赖注入（见 deps.py）：db / redis / auth_error / settings_getter。
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from ..security import (
    burn_password_verify,
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from .deps import configure, dep  # noqa: F401  (configure 供各 shim 统一导入)
from .schemas import LoginRequest, UserInfo  # noqa: F401
from .user_service import build_user_info

logger = logging.getLogger(__name__)


def _db_now_naive() -> datetime:
    """MySQL 会话时区 +08:00，DATETIME 列存取均为 naive 北京时间，比较须用同基准。"""
    return (datetime.now(timezone.utc) + timedelta(hours=8)).replace(tzinfo=None)

# Refresh Token Redis key 前缀
RT_KEY_PREFIX = "rt:"
# 用户令牌世代 key 前缀（改密/重置密码 bump，吊销该用户全部 refresh token）
EPOCH_KEY_PREFIX = "rt-epoch:"


async def login(req: LoginRequest) -> dict:
    """登录流程：校验账户 → 校验密码 → 检查锁定 → 生成双令牌。"""
    db = dep("db")
    redis_client = dep("redis")
    AuthError = dep("auth_error")
    get_settings = dep("settings_getter")

    # 1. 查询用户
    row = await db.fetchrow(
        """
        SELECT u.id, u.username, u.password_hash, u.real_name, u.status, u.is_deleted,
               u.login_fail_count, u.locked_until, u.last_login_at, u.password_expired_at,
               u.dept_id, u.org_id, r.role_code, r.role_name,
               JSON_ARRAYAGG(CASE WHEN p.perm_code IS NOT NULL THEN p.perm_code END) AS perms
        FROM `public`.`sys_user` u
        JOIN `public`.`sys_role` r ON u.role_id = r.id AND r.is_deleted = 0
        LEFT JOIN `public`.`sys_role_permission` rp ON rp.role_id = r.id
        LEFT JOIN `public`.`sys_permission` p ON rp.perm_id = p.id AND p.is_deleted = 0
        WHERE u.username = $1
        GROUP BY u.id, r.id
        """,
        req.username,
    )

    # 2. 用户不存在/已删除：统一返回"用户名或密码错误"（避免账户枚举）。
    #    UACA-022：该分支必须先烧一次同成本 bcrypt，否则 1.4ms vs 385ms 的耗时差
    #    本身就是可直接利用的用户名枚举 oracle
    if row is None or row["is_deleted"]:
        burn_password_verify(req.password)
        raise AuthError("用户名或密码错误")

    # 3. 密码校验：失败计数原子 +1，达到阈值锁定（与 uaca-pre 同一套 sys_user 锁定策略）
    #    SHR-004：先读后写会丢并发计数，必须单条语句原子自增
    #    UACA-022：状态/锁定判定后置于本步之后，禁用/锁定文案只暴露给已掌握密码者
    settings = get_settings()
    if not verify_password(req.password, row["password_hash"]):
        # 注意 SET 求值自左向右：必须先写 locked_until（读取自增前旧值），再自增计数，
        # 否则 IF(login_fail_count + 1 >= N) 读到的是已自增后的新值，提早一次触发锁定
        await db.execute(
            f"""
            UPDATE `public`.`sys_user`
            SET locked_until = IF(login_fail_count + 1 >= {settings.login_max_fail},
                                  DATE_ADD(NOW(), INTERVAL {settings.login_lock_minutes} MINUTE), locked_until),
                login_fail_count = login_fail_count + 1
            WHERE id = $1
            """,
            row["id"],
        )
        # 原子自增后回读真实计数（其他并发请求可能已把计数推得更高）
        new_count = await db.fetchval(
            "SELECT login_fail_count FROM `public`.`sys_user` WHERE id = $1", row["id"]
        )
        # SHR-023：对外只回"用户名或密码错误"，不回剩余尝试次数、也不回"账户已锁定"——
        # 这两句都只在密码错误分支出现，等于告诉攻击者"这个用户名是真实存在的"。
        # 锁定状态改由第 4 步（密码正确时）提示，锁定事实仍写库并由触发器进审计。
        if (new_count or 0) >= settings.login_max_fail:
            logger.warning(
                "用户 %s 连续密码错误 %s 次，账户已锁定 %s 分钟",
                row["username"], new_count, settings.login_lock_minutes,
            )
        raise AuthError("用户名或密码错误")

    # 4. 账户状态/锁定校验（锁定不再回显解锁时间点）
    if row["status"] != 1:
        raise AuthError("账户已被禁用，请联系管理员")
    locked_until = row["locked_until"]
    if locked_until is not None and locked_until > _db_now_naive():
        raise AuthError("账户已锁定，请稍后重试")

    # 5. 登录成功：重置失败计数，记录登录时间（带审计上下文，触发器记真实用户）
    async with db.transaction() as conn:
        # 登录请求无 Bearer token，中间件取不到角色 → 用 DB 查出的 role_code 覆盖
        await db.set_user_context(conn, row["id"], row["username"], "auth",
                                  role=row["role_code"])
        await conn.execute(
            """
            UPDATE `public`.`sys_user`
            SET login_fail_count = 0, locked_until = NULL, last_login_at = NOW()
            WHERE id = $1
            """,
            row["id"],
        )

    # 6. 生成双令牌（携带 org_id 与令牌世代 epoch）
    #    UACA-006 残留：epoch 必须同时打进 access token。此前只有 refresh 侧带，
    #    guard 的世代校验对登录签发的 AT 整段跳过（payload.get("epoch") is None），
    #    改密/重置后其他五域的门户会话只能等黑名单兜底或 ≤30min 自然过期
    epoch = await redis_client.get(f"{EPOCH_KEY_PREFIX}{row['id']}") or "0"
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
            "SELECT org_name, org_level, org_type, bed_count, logo_url FROM `public`.`institution` WHERE id = $1 AND is_deleted = 0",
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

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "Bearer",
        "expires_in": access_expire,
        "user": user_info.model_dump(),
    }


def _decode_refresh_payload(refresh_token: str, auth_error) -> dict:
    try:
        payload = decode_token(refresh_token)
    except Exception:
        raise auth_error("刷新令牌无效或已过期")
    if payload.get("type") != "refresh":
        raise auth_error("令牌类型错误")
    return payload


async def _consume_refresh_token(redis_client, payload: dict, auth_error) -> str:
    """原子消费旧 RT 并返回当前 epoch；任何不一致按失效处理（SHR-003）。"""
    jti = payload.get("jti")
    # SHR-003：原子消费（GETDEL 语义）——校验+删除一步完成，
    # 同一 RT 并发刷新只有一个请求能胜出，其余一律 401（原 GET→DEL 两步存在 TOCTOU 竞态）
    stored = await redis_client.consume(f"{RT_KEY_PREFIX}{jti}")
    if stored is None:
        raise auth_error("刷新令牌已失效，请重新登录")

    # 值格式 {user_id}:{epoch}：epoch 与当前世代不一致 = 已被改密/重置吊销
    user_id_stored, _, token_epoch = stored.partition(":")
    current_epoch = await redis_client.get(f"{EPOCH_KEY_PREFIX}{payload['sub']}") or "0"
    if str(payload["sub"]) != user_id_stored or token_epoch != current_epoch:
        raise auth_error("刷新令牌已失效，请重新登录")
    return current_epoch


async def _load_refresh_user(db, payload: dict, auth_error) -> dict:
    """按 RT 的 sub 重查用户；角色/状态校验与 login、guard 同口径。

    CM-027：角色 LEFT JOIN 带 r.is_deleted = 0；角色被软删后在刷新时就干净拒绝，
    而不是签出"看似正常"的 token 让后续请求 401。
    """
    row = await db.fetchrow(
        """
        SELECT u.id, u.username, u.status, u.org_id, r.role_code
        FROM `public`.`sys_user` u
        LEFT JOIN `public`.`sys_role` r ON u.role_id = r.id AND r.is_deleted = 0
        WHERE u.id = $1 AND u.is_deleted = 0
        """,
        int(payload["sub"]),
    )
    if row is None:
        raise auth_error("用户不存在")
    if row["role_code"] is None:
        raise auth_error("角色已失效，请联系管理员")
    if row["status"] != 1:
        raise auth_error("账户已被禁用")
    return row


async def refresh(refresh_token: str) -> dict:
    """刷新令牌：轮换 Refresh Token（旧 token 立即作废，防重放）并签发新 Access Token。"""
    db = dep("db")
    redis_client = dep("redis")
    AuthError = dep("auth_error")
    payload = _decode_refresh_payload(refresh_token, AuthError)
    current_epoch = await _consume_refresh_token(redis_client, payload, AuthError)
    row = await _load_refresh_user(db, payload, AuthError)

    # CM-006：刷新必须带上 org_id（数据隔离依据），否则刷新一次就丢机构归属；
    # epoch 与 RT 世代同源，保证改密/重置后签出的 access token 同样进入吊销链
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
    redis_client = dep("redis")
    if refresh_token:
        try:
            payload = decode_token(refresh_token)
            if payload.get("type") == "refresh":
                jti = payload.get("jti")
                await redis_client.delete(f"{RT_KEY_PREFIX}{jti}")
        except Exception:
            # 即使令牌无效也视为登出成功
            pass

    # SHR-002：Access Token jti 写入黑名单（至其自然过期）。
    # 消费点：各服务 get_current_user 经 ywjg_common.auth.blacklist.
    # assert_jti_not_blacklisted() 统一校验（Redis 不可用静默跳过）。
    if access_jti:
        await redis_client.set(f"blacklist:{access_jti}", "1", expire=1800)


async def get_current_user_info(user_id: int) -> dict:
    """获取当前用户完整信息。"""
    db = dep("db")
    AuthError = dep("auth_error")
    row = await db.fetchrow(
        """
        SELECT u.id, u.username, u.real_name, u.status, u.is_deleted,
               u.dept_id, u.org_id, u.last_login_at, u.password_expired_at,
               r.role_code, r.role_name,
               JSON_ARRAYAGG(CASE WHEN p.perm_code IS NOT NULL THEN p.perm_code END) AS perms,
               d.dept_name
        FROM `public`.`sys_user` u
        JOIN `public`.`sys_role` r ON u.role_id = r.id AND r.is_deleted = 0
        LEFT JOIN `public`.`department` d ON u.dept_id = d.id AND d.is_deleted = 0
        LEFT JOIN `public`.`sys_role_permission` rp ON rp.role_id = r.id
        LEFT JOIN `public`.`sys_permission` p ON rp.perm_id = p.id AND p.is_deleted = 0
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
            "SELECT org_name, org_level, org_type, bed_count, logo_url FROM `public`.`institution` WHERE id = $1 AND is_deleted = 0",
            row["org_id"],
        )
        if org_row:
            user_info.org_id = row["org_id"]
            user_info.org_name = org_row["org_name"]
            user_info.org_level = org_row["org_level"]
            user_info.org_type = org_row["org_type"]
            user_info.org_bed_count = org_row["bed_count"]
            # SHR-001：SELECT 列名为 logo_url（原 org_logo_url 取错列名 → 有机构必 500）
            user_info.org_logo_url = org_row["logo_url"]
    return user_info.model_dump()
