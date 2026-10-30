"""用户服务。

修复记录（2026-10-22 审计批次 B3）：
- UACA-002 [P0] 多机构隔离：列表/详情/写操作按操作人 org_id 过滤与校验
- UACA-003 [P0] update_user 校验 role_id/dept_id 存在性，不再写脏数据 + 假 404
- UACA-008 [P1] 统一密码策略 validate_password（创建/改密/重置共用）
- UACA-011 [P1] 禁止修改自己的 role_id；提权需角色级别约束
- UACA-029 [P2] 禁止自禁用；降权/禁用/删除保护"最后一个管理员"
- UACA-030 [P2] PUT /users/{id}/password 仅允许改自己的密码
- UACA-031 [P2] 重置密码解锁（login_fail_count=0 / locked_until=NULL）并重置过期时间
- UACA-012 [P1] 改密/重置写入 password_expired_at（90 天）
- UACA-018 [P2] 审计 IP/UA/角色：写库时由 set_user_context 从共享请求中间件的
  contextvars 取，本文件不再单独补写会话变量
"""
from __future__ import annotations

import logging
import re
from typing import Any, Optional

from ..core.exceptions import ConflictError, NotFoundError, PermissionError_, ValidationError
from ..core.security import get_aes, hash_password, verify_password
from ..database import db
from ..redis_client import redis_client
from ..schemas.login import UserInfo
from ..schemas.user import UserCreate, UserOut, UserUpdate
from ywjg_common.sqlbind import LIKE_ESCAPE_SQL, like_contains

logger = logging.getLogger(__name__)

_PASSWORD_MIN_LEN = 8
_PASSWORD_EXPIRE_DAYS = 90
_PHONE_RE = re.compile(r"^1[3-9]\d{9}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

def validate_password(password: str, *, username: Optional[str] = None,
                      old_password: Optional[str] = None) -> None:
    """统一密码策略：长度≥8、至少 3 类字符、禁止空白密码/与用户名或旧密码相同。"""
    if len(password) < _PASSWORD_MIN_LEN:
        raise ValidationError(f"新密码长度不能少于{_PASSWORD_MIN_LEN}位")
    if password.strip() == "" or password != password.strip():
        raise ValidationError("密码不能为空白，也不能包含前导/尾随空白")
    if username and password.lower() == username.lower():
        raise ValidationError("密码不能与用户名相同")
    if old_password and password == old_password:
        raise ValidationError("新密码不能与原密码相同")
    classes = sum([
        bool(re.search(r"[a-z]", password)),
        bool(re.search(r"[A-Z]", password)),
        bool(re.search(r"[0-9]", password)),
        bool(re.search(r"[^a-zA-Z0-9]", password)),
    ])
    if classes < 3:
        raise ValidationError("密码需包含大写字母/小写字母/数字/特殊字符中的至少3类")


def _validate_contact_info(req: UserCreate | UserUpdate) -> None:
    if getattr(req, "phone", None):
        phone = str(req.phone).strip()
        if phone and not _PHONE_RE.match(phone):
            raise ValidationError("手机号格式不正确（应为 1 开头的 11 位大陆手机号）")
        req.phone = phone or None
    if getattr(req, "email", None):
        email = str(req.email).strip()
        if email and not _EMAIL_RE.match(email):
            raise ValidationError("邮箱格式不正确")
        req.email = email or None


async def _revoke_refresh_tokens(user_id: int) -> None:
    """吊销该用户全部 refresh token：bump 令牌世代（rt-epoch:{uid}）。

    所有服务的 auth_service 在 refresh 时校验世代，不一致即拒绝；
    uaca 依赖 get_current_user 同步校验 access token 的 epoch 声明。
    """
    # ours 叠加 UACA-P2D/P2E：bump 失败显式告警 + 世代 key 带 TTL（与 refresh 有效期对齐）
    _RT_EPOCH_TTL = 7 * 24 * 3600
    try:
        current = await redis_client.get(f"rt-epoch:{user_id}")
        await redis_client.set(
            f"rt-epoch:{user_id}", str(int(current or 0) + 1), expire=_RT_EPOCH_TTL
        )
    except Exception:
        logger.error(
            "[UACA-P2D] 令牌世代 bump 失败（Redis 异常）：user_id=%s 的旧 refresh token "
            "未吊销，将存活至自然过期；请检查 Redis 可用性，必要时手动删除 rt:* 相关 key",
            user_id,
            exc_info=True,
        )


async def build_user_info(row: Any, perms: list[str]) -> UserInfo:
    """从数据库行构造 UserInfo。"""
    return UserInfo(
        id=row["id"],
        username=row["username"],
        real_name=row["real_name"],
        role_code=row["role_code"],
        role_name=row["role_name"],
        permissions=perms,
        dept_id=row.get("dept_id"),
        dept_name=row.get("dept_name"),
        org_id=row.get("org_id"),
        org_name=row.get("org_name"),
        org_level=row.get("org_level"),
        org_type=row.get("org_type"),
        org_bed_count=row.get("org_bed_count"),
        org_logo_url=row.get("org_logo_url"),
    )


def _row_to_user_out(row: Any, decrypt: bool = False) -> UserOut:
    """数据库行 → UserOut（脱敏）。"""
    aes = get_aes() if decrypt else None
    phone = None
    if row.get("phone_encrypted") and aes:
        try:
            phone = aes.mask_phone(aes.decrypt(row["phone_encrypted"]))
        except Exception:
            phone = "****"
    return UserOut(
        id=row["id"],
        username=row["username"],
        real_name=row["real_name"],
        role_id=row["role_id"],
        role_code=row.get("role_code"),
        role_name=row.get("role_name"),
        dept_id=row.get("dept_id"),
        dept_name=row.get("dept_name"),
        phone=phone,
        email=row.get("email"),
        status=row["status"],
        last_login_at=row.get("last_login_at"),
        password_expired_at=row.get("password_expired_at"),
        created_at=row.get("created_at"),
    )


def _assert_same_org(operator_org: Optional[int], target_org: Optional[int]) -> None:
    """UACA-002：机构隔离。双方 org_id 均非空且不同 → 拒绝；NULL 视为"无机构全局账号"
    （存量数据兼容，不阻止管理，但列表查询仍按机构过滤展示）。"""
    if operator_org is not None and target_org is not None and operator_org != target_org:
        raise PermissionError_("无权操作其他机构的数据（机构隔离）")


# ==== ours 叠加 UACA-P0D：全局账号（org_id IS NULL）管理门槛（theirs 未覆盖）====
def _assert_target_manageable(operator, target_row: Any) -> None:
    """写操作目标可管理性统一守卫（update/delete/reset/status 共用）。

    - 目标为全局账号（org_id IS NULL）→ 仅超级管理员可操作（theirs 的 _assert_same_org
      对 NULL 双向放行，机构管理员可动全局账号，此守卫关闭该缺口）；
    - 目标属于其他机构 → 拒绝（机构隔离）；
    - 同机构非全局账号 → 放行（角色级别约束由 _assert_role_level_allowed 另行把关）。
    """
    target_org = target_row.get("org_id") if target_row is not None else None
    if target_org is None:
        if not operator.is_admin:
            logger.warning(
                "[UACA-P0D] 非管理员尝试操作全局账号: operator=%s target=%s",
                operator.user_id, target_row.get("id") if target_row else None,
            )
            raise PermissionError_("全局账号（无机构归属）仅超级管理员可管理")
        return
    _assert_same_org(getattr(operator, "org_id", None), target_org)


# ==== ours 叠加 UACA-P0C：赋权方向的角色级别约束（theirs 未覆盖）====
async def _assert_role_level_allowed(operator, target_role_id: int, action: str,
                                     target_user_id: Optional[int] = None) -> None:
    """非 admin 操作者只能授予/改派严格低于自身角色级别的角色，且永不可授 admin。"""
    if operator.is_admin:
        return
    target = await db.fetchrow(
        "SELECT id, role_code, role_name, level FROM sys_role WHERE id = $1 AND is_deleted = 0",
        target_role_id,
    )
    if target is None:  # 存在性校验由 _validate_role_and_dept 负责，此处兜底
        raise ValidationError("角色不存在")
    operator_role = await db.fetchrow(
        "SELECT level, role_code FROM sys_role WHERE id = $1 AND is_deleted = 0",
        getattr(operator, "role_id", None),
    )
    operator_level = int(operator_role["level"]) if operator_role else 0
    target_level = int(target["level"] or 0)
    if target["role_code"] == "admin" or target_level >= operator_level:
        logger.warning(
            "[UACA-P0C] 角色级别约束拦截: operator=%s(%s, level=%s) 尝试对 user_id=%s %s"
            "目标角色 %s(%s, level=%s)",
            operator.user_id, operator.role_code, operator_level,
            target_user_id, action, target["id"], target["role_name"], target_level,
        )
        raise PermissionError_(
            f"无权授予角色【{target['role_name']}】：只能授予级别低于自身角色的角色"
        )


async def _fetch_user_row(user_id: int) -> Optional[Any]:
    """原始行（不做机构过滤，供写操作先取归属再判定）。"""
    return await db.fetchrow(
        """
        SELECT u.id, u.username, u.real_name, u.role_id, u.dept_id, u.org_id,
               u.status, u.is_deleted, u.email, u.phone_encrypted,
               u.last_login_at, u.password_expired_at, u.created_at,
               r.role_code, r.role_name, d.dept_name
        FROM sys_user u
        JOIN sys_role r ON u.role_id = r.id AND r.is_deleted = 0
        LEFT JOIN department d ON u.dept_id = d.id AND d.is_deleted = 0
        WHERE u.id = $1 AND u.is_deleted = 0
        """,
        user_id,
    )


async def _count_active_admins() -> int:
    return await db.fetchval(
        """
        SELECT COUNT(*) FROM sys_user u
        JOIN sys_role r ON u.role_id = r.id AND r.role_code = 'admin' AND r.is_deleted = 0
        WHERE u.is_deleted = 0 AND u.status = 1
        """
    )


async def _assert_not_last_admin(user_id: int, action: str) -> None:
    """UACA-029：降权/禁用/删除目标是启用的 admin 账号时，至少要保留一个。"""
    row = await db.fetchrow(
        """
        SELECT 1 FROM sys_user u
        JOIN sys_role r ON u.role_id = r.id AND r.role_code = 'admin' AND r.is_deleted = 0
        WHERE u.id = $1 AND u.is_deleted = 0 AND u.status = 1
        """,
        user_id,
    )
    if row and await _count_active_admins() <= 1:
        raise ValidationError(f"系统至少需保留一名启用的管理员账号，无法{action}")


async def list_users(
    page: int = 1,
    page_size: int = 20,
    keyword: Optional[str] = None,
    role_id: Optional[int] = None,
    status: Optional[int] = None,
    view_org_id: Optional[int] = None,
) -> dict:
    """用户分页列表（UACA-002：按当前用户机构过滤）。"""
    where = ["u.is_deleted = 0"]
    args: list[Any] = []
    idx = 1
    if view_org_id is not None:
        # 本机构 + 无机构归属的全局账号；跨机构账号不可见
        where.append(f"(u.org_id = ${idx} OR u.org_id IS NULL)")
        args.append(view_org_id)
        idx += 1
    if keyword:
        # CM-023 同类：转义关键词里的 %/_，避免 "keyword=%" 变成全表返回
        where.append(
            f"(u.username LIKE ${idx}{LIKE_ESCAPE_SQL} OR u.real_name LIKE ${idx}{LIKE_ESCAPE_SQL})"
        )
        args.append(like_contains(keyword))
        idx += 1
    if role_id:
        where.append(f"u.role_id = ${idx}")
        args.append(role_id)
        idx += 1
    if status is not None:
        where.append(f"u.status = ${idx}")
        args.append(status)
        idx += 1

    where_sql = " AND ".join(where)
    total = await db.fetchval(
        f"SELECT COUNT(*) FROM sys_user u JOIN sys_role r ON u.role_id = r.id AND r.is_deleted = 0 WHERE {where_sql}",
        *args,
    )

    offset = (page - 1) * page_size
    args.extend([page_size, offset])
    rows = await db.fetch(
        f"""
        SELECT u.id, u.username, u.real_name, u.role_id, u.dept_id,
               u.email, u.phone_encrypted, u.status, u.last_login_at,
               u.password_expired_at, u.created_at,
               r.role_code, r.role_name, d.dept_name
        FROM sys_user u
        JOIN sys_role r ON u.role_id = r.id AND r.is_deleted = 0
        LEFT JOIN department d ON u.dept_id = d.id AND d.is_deleted = 0
        WHERE {where_sql}
        ORDER BY u.id
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args,
    )
    items = [_row_to_user_out(r, decrypt=True) for r in rows]
    return {"items": [i.model_dump() for i in items], "total": total, "page": page, "page_size": page_size}


async def get_user(user_id: int, view_org_id: Optional[int] = None) -> UserOut:
    row = await _fetch_user_row(user_id)
    if row is None:
        raise NotFoundError("用户不存在")
    if view_org_id is not None:
        _assert_same_org(view_org_id, row.get("org_id"))
    return _row_to_user_out(row, decrypt=True)


async def _validate_role_and_dept(role_id: int, dept_id: Optional[int]) -> None:
    """UACA-003/UACA-032：关联字段存在性校验（0 视为非法）。"""
    role_exists = await db.fetchval(
        "SELECT id FROM sys_role WHERE id = $1 AND is_deleted = 0", role_id
    )
    if not role_exists:
        raise ValidationError("角色不存在")
    if dept_id is not None:
        if dept_id <= 0:
            raise ValidationError("科室不存在")
        dept_exists = await db.fetchval(
            "SELECT id FROM department WHERE id = $1 AND is_deleted = 0", dept_id
        )
        if not dept_exists:
            raise ValidationError("科室不存在")


async def create_user(req: UserCreate, operator) -> UserOut:
    """UACA-028 顺带修复：创建用户 org_id 缺省继承操作人机构。"""
    _validate_contact_info(req)
    # UACA-005：库侧 uk_sys_user_username_active 只建在 username 上（不含 is_deleted），
    # 软删除行永久占位。查重必须与库约束同口径，否则同名重建会穿过应用层查重、
    # 撞 1062 冒成 500
    existing = await db.fetchrow(
        "SELECT id, is_deleted FROM sys_user WHERE username = $1",
        req.username,
    )
    if existing:
        if existing["is_deleted"]:
            raise ConflictError(
                f"用户名 {req.username} 已被历史（已删除）账号占用，不可重复使用"
            )
        raise ConflictError(f"用户名已存在: {req.username}")

    await _validate_role_and_dept(req.role_id, req.dept_id)
    await _assert_role_level_allowed(operator, req.role_id, "创建用户赋角色")
    validate_password(req.password, username=req.username)

    org_id = req.org_id if req.org_id is not None else getattr(operator, "org_id", None)
    # 显式传入 org_id 时校验机构存在（UACA-028）；继承操作人 org 只透传不阻断
    if req.org_id is not None:
        org_exists = await db.fetchval(
            "SELECT id FROM institution WHERE id = $1 AND is_deleted = 0", req.org_id
        )
        if not org_exists:
            raise ValidationError("机构不存在")
    # UACA-002：非超管只能在本机构内建号
    if org_id is not None and org_id != getattr(operator, "org_id", None) and not operator.is_admin:
        raise PermissionError_("无权在其他机构创建用户")

    aes = get_aes()
    phone_enc = aes.encrypt(req.phone) if req.phone else None
    id_card_enc = aes.encrypt(req.id_card) if req.id_card else None
    password_hash = hash_password(req.password)

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator.user_id, operator.username, "sys_user")
        new_id = await conn.insert(
            """
            INSERT INTO sys_user (
                username, password_hash, real_name, phone_encrypted, email,
                id_card_encrypted, role_id, physician_id, dept_id, org_id, status,
                password_expired_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 1,
                      DATE_ADD(NOW(), INTERVAL 90 DAY))
            """,
            req.username, password_hash, req.real_name, phone_enc, req.email,
            id_card_enc, req.role_id, req.physician_id, req.dept_id, org_id,
        )
    logger.info("用户创建成功: id=%s username=%s operator=%s", new_id, req.username, operator.user_id)
    view_org = None if operator.is_admin else getattr(operator, "org_id", None)
    return await get_user(new_id, view_org)


async def update_user(user_id: int, req: UserUpdate, operator) -> UserOut:
    _validate_contact_info(req)
    target = await _fetch_user_row(user_id)
    if target is None:
        raise NotFoundError("用户不存在")
    _assert_target_manageable(operator, target)  # ours 叠加 UACA-P0D（含同机构校验）

    provided = req.model_fields_set

    # UACA-011：禁止修改自己的角色（提权自举）
    if user_id == operator.user_id and req.role_id is not None and req.role_id != target["role_id"]:
        raise ValidationError("不能修改自己的角色")

    role_changed = req.role_id is not None and req.role_id != target["role_id"]
    if role_changed:
        await _assert_role_level_allowed(operator, req.role_id, "改派角色",
                                         target_user_id=user_id)  # ours 叠加 UACA-P0C
    if req.role_id is not None or "dept_id" in provided and req.dept_id is not None:
        await _validate_role_and_dept(
            req.role_id if req.role_id is not None else target["role_id"],
            req.dept_id if req.dept_id is not None else target.get("dept_id"),
        )
    elif "dept_id" in provided and req.dept_id is None:
        pass  # 显式置空科室（UACA-032）

    # UACA-029：降权目标是最后一个启用的 admin 时拒绝
    if role_changed and target.get("role_code") == "admin":
        await _assert_not_last_admin(user_id, "将该用户降级")

    fields = []
    args: list[Any] = []
    idx = 1
    if req.real_name is not None:
        fields.append(f"real_name = ${idx}")
        args.append(req.real_name)
        idx += 1
    if req.role_id is not None:
        fields.append(f"role_id = ${idx}")
        args.append(req.role_id)
        idx += 1
    if "dept_id" in provided:
        fields.append(f"dept_id = ${idx}")
        args.append(req.dept_id)
        idx += 1
    # ours 叠加 UACA-P3H：显式提交 null（model_fields_set 含该键且值为 None）→ 清空
    if "email" in provided and req.email is None:
        fields.append("email = NULL")
    if req.email is not None:
        fields.append(f"email = ${idx}")
        args.append(req.email)
        idx += 1
    if req.physician_id is not None:
        fields.append(f"physician_id = ${idx}")
        args.append(req.physician_id)
        idx += 1
    # ours 叠加 UACA-P3H：显式提交 null 的 phone → 清空手机号密文
    if "phone" in provided and req.phone is None:
        fields.append("phone_encrypted = NULL")
    if req.phone is not None:
        aes = get_aes()
        fields.append(f"phone_encrypted = ${idx}")
        args.append(aes.encrypt(req.phone))
        idx += 1

    if not fields:
        return _row_to_user_out(target, decrypt=True)

    args.append(operator.user_id)
    args.append(user_id)
    sql = (
        f"UPDATE sys_user SET {', '.join(fields)}, updated_at = NOW(), updated_by = ${idx} "
        f"WHERE id = ${idx + 1} AND is_deleted = 0"
    )
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator.user_id, operator.username, "sys_user")
        result = await conn.execute(sql, *args)
    if result == "UPDATE 0":
        raise NotFoundError("用户不存在")
    return await get_user(user_id, getattr(operator, "org_id", None))


# =====================================================
# 密码管理
# =====================================================

async def change_password(user_id: int, old_password: str, new_password: str, operator) -> None:
    """用户修改自己的密码（UACA-030：仅限本人；管理员走 reset-password）。"""
    if user_id != operator.user_id:
        raise PermissionError_("只能修改自己的密码（他人密码请由管理员重置）")
    validate_password(new_password, username=operator.username, old_password=old_password)
    row = await db.fetchrow(
        "SELECT password_hash FROM sys_user WHERE id = $1 AND is_deleted = 0",
        user_id,
    )
    if not row:
        raise NotFoundError("用户不存在")
    if not verify_password(old_password, row["password_hash"]):
        raise ValidationError("原密码不正确")
    new_hash = hash_password(new_password)
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator.user_id, operator.username, "sys_user")
        await conn.execute(
            """
            UPDATE sys_user SET password_hash = $1,
                   password_expired_at = DATE_ADD(NOW(), INTERVAL 90 DAY),
                   login_fail_count = 0, locked_until = NULL,
                   updated_at = NOW(), updated_by = $2
            WHERE id = $3 AND is_deleted = 0
            """,
            new_hash, operator.user_id, user_id,
        )
    # 改密后吊销该用户全部已签发 token（世代 bump；access 侧由 epoch 声明拦截）
    await _revoke_refresh_tokens(user_id)
    logger.info("用户修改密码: user_id=%s", user_id)


async def reset_password(user_id: int, new_password: str, operator) -> UserOut:
    """管理员重置用户密码（UACA-031：同步解锁 + 重置过期时间）。"""
    target = await _fetch_user_row(user_id)
    if target is None:
        raise NotFoundError("用户不存在")
    validate_password(new_password, username=target.get("username"))
    _assert_target_manageable(operator, target)  # ours 叠加 UACA-P0D（含同机构校验）
    new_hash = hash_password(new_password)
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator.user_id, operator.username, "sys_user")
        result = await conn.execute(
            """
            UPDATE sys_user SET password_hash = $1,
                   login_fail_count = 0, locked_until = NULL,
                   password_expired_at = DATE_ADD(NOW(), INTERVAL 90 DAY),
                   updated_at = NOW(), updated_by = $2
            WHERE id = $3 AND is_deleted = 0
            """,
            new_hash, operator.user_id, user_id,
        )
    if result == "UPDATE 0":
        raise NotFoundError("用户不存在")
    # 重置密码后吊销该用户全部已签发 token
    await _revoke_refresh_tokens(user_id)
    logger.info("管理员重置密码: target=%s operator=%s", user_id, operator.user_id)
    return await get_user(user_id, getattr(operator, "org_id", None))


async def change_user_status(user_id: int, status: int, operator) -> None:
    """状态变更（UACA-029/UACA-038：禁止自操作、锁定态由系统管理、最后管理员保护）。"""
    if user_id == operator.user_id:
        raise ValidationError("不能修改自己的状态")
    if status == 2:
        raise ValidationError("锁定状态由系统根据失败次数自动管理，请使用 启用/禁用")
    target = await _fetch_user_row(user_id)
    if target is None:
        raise NotFoundError("用户不存在")
    _assert_target_manageable(operator, target)  # ours 叠加 UACA-P0D（含同机构校验）
    if status == 0 and target.get("status", 1) == 1:
        await _assert_not_last_admin(user_id, "禁用该管理员")
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator.user_id, operator.username, "sys_user")
        result = await conn.execute(
            """
            UPDATE sys_user SET status = $2, updated_at = NOW(), updated_by = $3
            WHERE id = $1 AND is_deleted = 0
            """,
            user_id, status, operator.user_id,
        )
    if result == "UPDATE 0":
        raise NotFoundError("用户不存在")


async def delete_user(user_id: int, operator) -> None:
    # 禁止删除自己
    if user_id == operator.user_id:
        raise ValidationError("不能删除自己")
    target = await _fetch_user_row(user_id)
    if target is None:
        raise NotFoundError("用户不存在")
    _assert_target_manageable(operator, target)  # ours 叠加 UACA-P0D（含同机构校验）
    if target.get("status", 1) == 1:
        await _assert_not_last_admin(user_id, "删除该管理员")
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator.user_id, operator.username, "sys_user")
        result = await conn.execute(
            """
            UPDATE sys_user SET is_deleted = 1, updated_at = NOW(), updated_by = $2
            WHERE id = $1 AND is_deleted = 0
            """,
            user_id, operator.user_id,
        )
    if result == "UPDATE 0":
        raise NotFoundError("用户不存在")
