"""资质授权服务：申请、审批、撤销、预警、列表。

设计稿第2轮 - 第5.2节。
"""
from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Any, Optional

from pymysql.err import IntegrityError

from ..core.exceptions import ConflictError, NotFoundError, ValidationError
from ..core.ownership import ensure_accessible, raise_on_zero_update
from ..database import db
from src.schemas.credential import (
    CredentialApply,
    CredentialApprove,
    CredentialQuery,
)
from ..sql import credentials as cred_sql
from .rule_engine import evaluate_rule_group

logger = logging.getLogger(__name__)


# =====================================================
# 资质申请
# =====================================================
async def apply_credential(req: CredentialApply, applicant_id: int) -> dict:
    """提交资质申请，触发规则引擎预校验。"""
    # 1. 查询医师信息（t_admin_physician 表列名即 status，无需别名）
    physician = await db.fetchrow(
        """
        SELECT id, name, title_code, status
        FROM t_admin_physician
        WHERE id = $1 AND is_deleted = 0
        """,
        req.physician_id,
    )
    if not physician:
        raise NotFoundError("医师不存在")
    if physician["status"] != 1:
        raise ValidationError("医师非在职状态，不能申请资质")

    # 2. 规则引擎预校验（R-CRE-001/002/003）
    context = {
        "physician_id": req.physician_id,
        "physician_name": physician["name"],
        "credential_type": req.credential_type,
        "credential_subtype": req.credential_subtype,
        "title_code": physician["title_code"],
    }
    rule_result = await evaluate_rule_group("credential.apply", context)
    if not rule_result.passed:
        raise ValidationError(rule_result.message)

    # 3. 重复申请校验（R-CRE-004，service 层实现）
    duplicate = await db.fetchval(
        """
        SELECT id FROM t_admin_credential
        WHERE physician_id = $1 AND credential_type = $2
          AND status IN (0, 1) AND is_deleted = 0
        """,
        req.physician_id, req.credential_type,
    )
    if duplicate:
        raise ConflictError("该资质类型已有有效记录或待审批申请，请勿重复提交")

    # 4. 生成申请单号
    apply_no = await db.fetchval(
        "SELECT `public`.`fn_generate_credential_no`($1)", req.credential_type
    )

    # 5. 创建申请记录（status=0 待审批）
    async with db.transaction() as conn:
        await db.set_user_context(conn, applicant_id, None, "credential")
        # P3-⑨：事务内复用事务连接 conn 执行，避免嵌套 db.* 触发连接复用告警
        org_id = await conn.fetchval(
            "SELECT org_id FROM `public`.`sys_user` WHERE id = $1", applicant_id
        )
        try:
            new_id = await conn.insert(
                """
                INSERT INTO t_admin_credential (
                    apply_no, physician_id, credential_type, credential_subtype,
                    scope, status, org_id, apply_date, created_by, updated_by
                ) VALUES ($1, $2, $3, $4, $5, 0, $6, NOW(), $7, $7)
                """,
                apply_no, req.physician_id, req.credential_type,
                req.credential_subtype, req.scope, org_id, applicant_id,
            )
        except IntegrityError:
            # P1-6：并发"查后插"竞态兜底（未加唯一索引，遗留说明见审核回复）
            raise ConflictError("该资质类型已有有效记录或待审批申请，请勿重复提交")

    logger.info(
        "资质申请提交: id=%s apply_no=%s physician=%s type=%s",
        new_id, apply_no, req.physician_id, req.credential_type,
    )
    return {
        "credential_id": new_id,
        "apply_no": apply_no,
        "status": 0,
    }


# =====================================================
# 资质审批
# =====================================================
async def approve_credential(
    credential_id: int, req: CredentialApprove, operator_id: int,
    org_id: int | None = None,
) -> dict:
    """审批资质申请。"""
    # 1. 查询资质记录
    cred = await db.fetchrow(
        "SELECT * FROM t_admin_credential WHERE id = $1 AND is_deleted = 0",
        credential_id,
    )
    if not cred:
        raise NotFoundError("资质记录不存在")
    # P1-1D：归属校验（不存在 404 / 跨机构 403）
    ensure_accessible(cred, "资质记录", org_id)
    if cred["status"] != 0:
        raise ValidationError("该资质申请状态不允许审批")

    # 2. 查询资质类型配置（获取有效期）
    cred_type = await db.fetchrow(
        """
        SELECT type_code, type_name, validity_years
        FROM t_admin_cred_type WHERE type_code = $1 AND is_deleted = 0
        """,
        cred["credential_type"],
    )

    now = date.today()
    expiry_date = None
    if req.action == "approve":
        years = cred_type["validity_years"] if cred_type else 2
        expiry_date = now + timedelta(days=years * 365)

    # 3. 执行审批
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "credential")
        if req.action == "approve":
            # P1-5：并发审批乐观锁——status = 0 守卫（既有正确示范，此处补 affected 校验与 org 守卫）
            result = await conn.execute(
                """
                UPDATE t_admin_credential
                SET status = 1,
                    effective_date = $2,
                    expiry_date = $3,
                    approved_by = $4,
                    approved_at = NOW(),
                    approve_comment = $5,
                    updated_by = $6,
                    updated_at = NOW()
                WHERE id = $1 AND status = 0 AND (org_id = $7 OR org_id IS NULL)
                """,
                credential_id, now, expiry_date, operator_id,
                req.comment, operator_id, org_id,
            )
            logger.info("资质审批通过: id=%s operator=%s", credential_id, operator_id)
        else:  # reject
            result = await conn.execute(
                """
                UPDATE t_admin_credential
                SET status = 4,
                    approved_by = $2,
                    approve_comment = $3,
                    updated_by = $4,
                    updated_at = NOW()
                WHERE id = $1 AND status = 0 AND (org_id = $5 OR org_id IS NULL)
                """,
                credential_id, operator_id, req.comment, operator_id, org_id,
            )
            logger.info(
                "资质审批拒绝: id=%s operator=%s reason=%s",
                credential_id, operator_id, req.comment,
            )
    if result == "UPDATE 0":
        row = await db.fetchrow(
            "SELECT org_id, status FROM t_admin_credential WHERE id = $1", credential_id,
        )
        raise_on_zero_update(row, "资质记录", org_id)

    return {
        "credential_id": credential_id,
        "status": 1 if req.action == "approve" else 4,
        "approved_by": operator_id,
        "approved_at": now.isoformat(),
        "expiry_date": expiry_date.isoformat() if expiry_date else None,
    }


# =====================================================
# 撤销资质
# =====================================================
async def revoke_credential(
    credential_id: int, reason: str, operator_id: int,
    org_id: int | None = None,
) -> None:
    """撤销有效资质。"""
    cred = await db.fetchrow(
        "SELECT id, org_id FROM t_admin_credential WHERE id = $1 AND is_deleted = 0",
        credential_id,
    )
    if not cred:
        raise NotFoundError("资质记录不存在")
    # P1-1D：归属校验（BOLA）
    ensure_accessible(cred, "资质记录", org_id)

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "credential")
        result = await conn.execute(
            """
            UPDATE t_admin_credential
            SET status = 3,
                revoked_reason = $2,
                revoked_at = NOW(),
                updated_by = $3,
                updated_at = NOW()
            WHERE id = $1 AND status = 1 AND is_deleted = 0
              AND (org_id = $4 OR org_id IS NULL)
            """,
            credential_id, reason, operator_id, org_id,
        )
    if result == "UPDATE 0":
        row = await db.fetchrow(
            "SELECT org_id, status FROM t_admin_credential WHERE id = $1", credential_id,
        )
        raise_on_zero_update(row, "资质记录", org_id)
    logger.info("资质撤销: id=%s operator=%s reason=%s", credential_id, operator_id, reason)


async def batch_revoke_by_physician(
    physician_id: int, reason: str, operator_id: int
) -> int:
    """批量撤销医师所有有效资质（离职联动）。"""
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "credential")
        result = await conn.execute(
            """
            UPDATE t_admin_credential
            SET status = 3,
                revoked_reason = $2,
                revoked_at = NOW(),
                updated_by = $3,
                updated_at = NOW()
            WHERE physician_id = $1 AND status = 1 AND is_deleted = 0
            """,
            physician_id, reason, operator_id,
        )
    affected = int(result.split()[-1]) if result.startswith("UPDATE") else 0
    logger.info("批量撤销资质: t_admin_physician=%s affected=%s", physician_id, affected)
    return affected


# =====================================================
# 资质列表查询
# =====================================================
async def list_credentials(req: CredentialQuery, org_id: int | None = None) -> dict:
    """分页查询资质列表。"""
    where = "WHERE c.is_deleted = 0"
    args: list[Any] = []
    idx = 1

    # 机构隔离
    if org_id is not None:
        where += f" AND (c.org_id = ${idx} OR c.org_id IS NULL)"
        args.append(org_id)
        idx += 1

    if req.physician_id:
        where += f" AND c.physician_id = ${idx}"
        args.append(req.physician_id)
        idx += 1
    if req.credential_type:
        where += f" AND c.credential_type = ${idx}"
        args.append(req.credential_type)
        idx += 1
    if req.status is not None:
        where += f" AND c.status = ${idx}"
        args.append(req.status)
        idx += 1
    if req.keyword:
        where += f" AND (p.name LIKE ${idx} OR p.physician_code LIKE ${idx} OR c.apply_no LIKE ${idx})"
        args.append(f"%{req.keyword}%")
        idx += 1

    total = await db.fetchval(
        f"""
        SELECT COUNT(*) FROM t_admin_credential c
        JOIN t_admin_physician p ON c.physician_id = p.id AND p.is_deleted = 0
        {where}
        """,
        *args,
    )

    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        f"""
        SELECT c.id, c.apply_no, c.physician_id, p.name AS physician_name,
               p.physician_code, d.dept_name,
               c.credential_type AS credential_type, c.credential_subtype, c.scope,
               c.status, c.apply_date, c.effective_date, c.expiry_date,
               c.approved_by, c.approved_at, c.approve_comment,
               c.revoked_reason, c.revoked_at, c.created_at
        FROM t_admin_credential c
        JOIN t_admin_physician p ON c.physician_id = p.id AND p.is_deleted = 0
        LEFT JOIN `public`.`department` d ON p.dept_id = d.id AND d.is_deleted = 0
        {where}
        ORDER BY c.created_at DESC
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args, req.page_size, offset,
    )

    STATUS_MAP = {0: "待审批", 1: "有效", 2: "已过期", 3: "已撤销", 4: "已拒绝"}
    items = []
    for r in rows:
        items.append({
            "id": r["id"],
            "apply_no": r["apply_no"],
            "physician_id": r["physician_id"],
            "physician_name": r["physician_name"],
            "physician_code": r["physician_code"],
            "dept_name": r["dept_name"] or "",
            "credential_type": r["credential_type"],
            "credential_subtype": r["credential_subtype"] or "",
            "scope": r["scope"] or "",
            "status": r["status"],
            "status_name": STATUS_MAP.get(r["status"], "未知"),
            "apply_date": r["apply_date"].isoformat() if r["apply_date"] else None,
            "effective_date": r["effective_date"].isoformat() if r["effective_date"] else None,
            "expiry_date": r["expiry_date"].isoformat() if r["expiry_date"] else None,
            "approved_by": r["approved_by"],
            "approved_at": r["approved_at"].isoformat() if r["approved_at"] else None,
            "approve_comment": r["approve_comment"] or "",
            "revoked_reason": r["revoked_reason"] or "",
            "revoked_at": r["revoked_at"].isoformat() if r["revoked_at"] else None,
            "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        })

    return {
        "items": items,
        "total": total,
        "page": req.page,
        "page_size": req.page_size,
        "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0,
    }


# =====================================================
# 我的申请 / 我的待审批
# =====================================================
async def my_applications(user_id: int) -> list[dict]:
    """查询当前用户关联的医师的申请记录。"""
    rows = await db.fetch(
        """
        SELECT c.id, c.apply_no, c.credential_type AS credential_type, ct.type_name,
               c.status, c.apply_date, c.effective_date, c.expiry_date,
               c.approve_comment
        FROM t_admin_credential c
        LEFT JOIN t_admin_cred_type ct ON c.credential_type = ct.type_code
        WHERE c.created_by = $1 AND c.is_deleted = 0
        ORDER BY c.created_at DESC
        """,
        user_id,
    )
    STATUS_MAP = {0: "待审批", 1: "有效", 2: "已过期", 3: "已撤销", 4: "已拒绝"}
    return [
        {
            "id": r["id"],
            "apply_no": r["apply_no"],
            "credential_type": r["credential_type"],
            "type_name": r["type_name"] or "",
            "status": r["status"],
            "status_name": STATUS_MAP.get(r["status"], "未知"),
            "apply_date": r["apply_date"].isoformat() if r["apply_date"] else None,
            "effective_date": r["effective_date"].isoformat() if r["effective_date"] else None,
            "expiry_date": r["expiry_date"].isoformat() if r["expiry_date"] else None,
            "approve_comment": r["approve_comment"] or "",
        }
        for r in rows
    ]


async def my_pending_tasks() -> list[dict]:
    """查询所有待审批资质（简化版：不区分审批节点）。"""
    rows = await db.fetch(
        """
        SELECT c.id, c.apply_no, c.physician_id, p.name AS physician_name,
               p.physician_code, d.dept_name,
               c.credential_type AS credential_type, ct.type_name,
               c.scope, c.apply_date, c.created_by
        FROM t_admin_credential c
        JOIN t_admin_physician p ON c.physician_id = p.id AND p.is_deleted = 0
        LEFT JOIN `public`.`department` d ON p.dept_id = d.id AND d.is_deleted = 0
        LEFT JOIN t_admin_cred_type ct ON c.credential_type = ct.type_code
        WHERE c.status = 0 AND c.is_deleted = 0
        ORDER BY c.apply_date ASC
        """
    )
    return [
        {
            "id": r["id"],
            "apply_no": r["apply_no"],
            "physician_id": r["physician_id"],
            "physician_name": r["physician_name"],
            "physician_code": r["physician_code"],
            "dept_name": r["dept_name"] or "",
            "credential_type": r["credential_type"],
            "type_name": r["type_name"] or "",
            "scope": r["scope"] or "",
            "apply_date": r["apply_date"].isoformat() if r["apply_date"] else None,
        }
        for r in rows
    ]


# =====================================================
# 到期预警
# =====================================================
async def get_expiry_alerts(alert_level: Optional[int] = None,
                            org_id: int | None = None) -> dict:
    """查询资质到期预警列表。"""
    # P1-1D：到期预警查询补机构隔离（口径对齐 get_statistics 的 (org_id = $1 OR org_id IS NULL)）
    org_clause = " AND (c.org_id = $1 OR c.org_id IS NULL) " if org_id is not None else ""
    org_args: list[Any] = [org_id] if org_id is not None else []

    # alert_level 是 SELECT 别名，MySQL 不能在 WHERE 引用，套派生表过滤
    if alert_level is not None:
        level_param = len(org_args) + 1
        rows = await db.fetch(
            f"SELECT * FROM ({cred_sql.CREDENTIAL_EXPIRY_LIST}{org_clause}) x "
            f"WHERE x.alert_level = ${level_param} ORDER BY x.expiry_date ASC",
            *org_args, alert_level,
        )
    else:
        rows = await db.fetch(
            cred_sql.CREDENTIAL_EXPIRY_LIST + org_clause + " ORDER BY expiry_date ASC",
            *org_args,
        )
    items = [
        {
            "credential_id": r["credential_id"],
            "physician_id": r["physician_id"],
            "physician_name": r["physician_name"],
            "physician_code": r["physician_code"],
            "dept_name": r["dept_name"] or "",
            "credential_type": r["credential_type"],
            "credential_subtype": r["credential_subtype"] or "",
            "credential_scope": r["credential_scope"] or "",
            "expiry_date": r["expiry_date"].isoformat() if r["expiry_date"] else None,
            "effective_date": r["effective_date"].isoformat() if r["effective_date"] else None,
            "days_remaining": r["days_remaining"],
            "alert_level": r["alert_level"],
            "alert_level_name": r["alert_level_name"],
        }
        for r in rows
    ]
    return {"items": items, "total": len(items)}


# =====================================================
# 资质统计看板
# =====================================================
async def get_statistics(org_id: int | None = None) -> dict:
    """资质统计看板数据（带机构隔离 ADMIN-019）。"""
    # 机构过滤：沿用 list 口径 (org_id = $1 OR org_id IS NULL)
    org_clause = " AND (c.org_id = $1 OR c.org_id IS NULL) " if org_id is not None else ""
    org_args: list[Any] = [org_id] if org_id is not None else []

    # 状态分布
    status_rows = await db.fetch(
        f"""
        SELECT status, COUNT(*) AS cnt
        FROM t_admin_credential c WHERE is_deleted = 0{org_clause}
        GROUP BY status ORDER BY status
        """,
        *org_args,
    )
    status_dist = {r["status"]: r["cnt"] for r in status_rows}

    # 类型分布（有效资质）
    type_rows = await db.fetch(
        f"""
        SELECT c.credential_type AS credential_type, ct.type_name, COUNT(*) AS cnt
        FROM t_admin_credential c
        LEFT JOIN t_admin_cred_type ct ON c.credential_type = ct.type_code
        WHERE c.is_deleted = 0 AND c.status = 1{org_clause}
        GROUP BY c.credential_type, ct.type_name
        ORDER BY cnt DESC
        """,
        *org_args,
    )
    type_dist = [
        {"credential_type": r["credential_type"], "type_name": r["type_name"] or "", "count": r["cnt"]}
        for r in type_rows
    ]

    # 到期预警计数
    if org_id is None:
        alert_count = await db.fetchval(cred_sql.CREDENTIAL_EXPIRY_COUNT)
    else:
        alert_count = await db.fetchval(
            cred_sql.CREDENTIAL_EXPIRY_COUNT + " AND (c.org_id = $1 OR c.org_id IS NULL)",
            org_id,
        )

    return {
        "status_distribution": status_dist,
        "type_distribution": type_dist,
        "expiry_alert_count": alert_count,
        "total_credentials": sum(status_dist.values()),
    }
