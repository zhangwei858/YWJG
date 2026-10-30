"""MDT 会诊管理服务。

状态机：
  0=待申请 → 1=待审批 → 2=已拒绝 → 3=已确认 → 4=已完成 → 5=已取消
"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import ValidationError
from ..core.ownership import ensure_accessible, raise_on_zero_update
from ..database import db
from ..schemas.mdt import MdtComplete, MdtMemberAdd, MdtApprove
from ..sql import mdt as sql

logger = logging.getLogger(__name__)

STATUS_MAP = {
    0: "待申请",
    1: "待审批",
    2: "已拒绝",
    3: "已确认",
    4: "已完成",
    5: "已取消",
}


async def create_mdt(title: str, disease_type: str | None, apply_dept_id: int,
                     apply_reason: str, planned_time: Any | None,
                     location: str | None, operator_id: int, org_id: int | None) -> dict:
    """申请 MDT 会诊。"""
    mdt_no = await db.fetchval(sql.MDT_GENERATE_NO)
    if not mdt_no:
        # 无生成函数则手动构造
        from datetime import datetime
        mdt_no = f"MDT{datetime.now().strftime('%Y%m%d%H%M%S%f')[:18]}"
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "mdt")
        # P1-1A：写路径落 org_id（V6 已补列并对齐 V4 修复口径）
        new_id = await conn.insert(
            sql.MDT_INSERT,
            mdt_no, title, disease_type, apply_dept_id, operator_id,
            apply_reason, planned_time, location, org_id, operator_id,
        )
    logger.info("MDT申请: id=%s no=%s dept=%s applicant=%s org=%s",
                new_id, mdt_no, apply_dept_id, operator_id, org_id)
    return {"id": new_id, "mdt_no": mdt_no, "status": 0, "status_name": STATUS_MAP[0]}


async def list_mdts(page: int = 1, page_size: int = 10,
                    status: int | None = None, apply_dept_id: int | None = None,
                    keyword: str | None = None,
                    org_id: int | None = None) -> dict:
    """分页查询 MDT 列表。"""
    # MDT_LIST_SELECT 已含 WHERE c.is_deleted = 0，此处只追加过滤条件
    where = ""
    args: list[Any] = []
    idx = 1

    # 机构隔离（口径对齐 V4 已修复模块：org_id = $n OR org_id IS NULL）
    if org_id is not None:
        where += f" AND (c.org_id = ${idx} OR c.org_id IS NULL)"; args.append(org_id); idx += 1
    if status is not None:
        where += f" AND c.status = ${idx}"; args.append(status); idx += 1
    if apply_dept_id is not None:
        where += f" AND c.apply_dept_id = ${idx}"; args.append(apply_dept_id); idx += 1
    if keyword:
        where += f" AND (c.title LIKE ${idx} OR c.disease_diag LIKE ${idx})"
        args.append(f"%{keyword}%"); idx += 1

    total = await db.fetchval(
        f"SELECT COUNT(*) FROM t_admin_mdt c WHERE c.is_deleted = 0{where}", *args
    )

    offset = (page - 1) * page_size
    limit_clause = sql.MDT_LIMIT % (idx, idx + 1)
    rows = await db.fetch(
        f"{sql.MDT_LIST_SELECT} {where} {sql.MDT_ORDER} {limit_clause}",
        *args, page_size, offset,
    )
    items = [_format_brief(r) for r in rows]
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size if page_size else 0,
    }


async def get_mdt(mdt_id: int, org_id: int | None = None) -> dict:
    """MDT 详情（含参与人员）。"""
    row = await db.fetchrow(sql.MDT_GET, mdt_id)
    # P1-1D：按 ID 详情归属校验（BOLA）
    ensure_accessible(row, "MDT 会诊", org_id)
    members = await db.fetch(sql.MDT_MEMBERS, mdt_id)
    result = _format(row)
    result["members"] = [
        {
            "id": m["id"],
            "physician_id": m["physician_id"],
            "physician_name": m["physician_name"] or "",
            "practitioner_no": m["practitioner_no"] or "",
            "dept_id": m["dept_id"],
            "dept_name": m["dept_name"] or "",
            "role": m["role"],
            "opinions": m["opinions"] or "",
            "confirmed_at": m["confirmed_at"].isoformat() if m["confirmed_at"] else None,
        }
        for m in members
    ]
    return result


async def approve_mdt(mdt_id: int, req: MdtApprove, operator_id: int,
                      org_id: int | None = None) -> dict:
    """审批 MDT 申请。"""
    mdt = await db.fetchrow(
        "SELECT id, org_id, status FROM t_admin_mdt WHERE id = $1 AND is_deleted = 0", mdt_id,
    )
    # P1-1D：归属校验（不存在 404 / 跨机构 403）
    ensure_accessible(mdt, "MDT 会诊", org_id)
    # 待申请(0)/待审批(1) 可审批；通过 → 已确认(3)，拒绝 → 已拒绝(2)
    if mdt["status"] not in (0, 1):
        raise ValidationError("该 MDT 当前状态不允许审批")

    new_status = 3 if req.approved else 2
    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "mdt")
        result = await conn.execute(
            """
            UPDATE t_admin_mdt
            SET status = $2, updated_by = $3, updated_at = NOW()
            WHERE id = $1 AND status IN (0, 1) AND (org_id = $4 OR org_id IS NULL)
            """,
            mdt_id, new_status, operator_id, org_id,
        )
    if result == "UPDATE 0":
        # P1-5：并发审批乐观锁——状态在事务外 SELECT 后被并发修改
        row = await db.fetchrow(
            "SELECT org_id, status FROM t_admin_mdt WHERE id = $1", mdt_id,
        )
        raise_on_zero_update(row, "MDT 会诊", org_id)
    logger.info("MDT审批: id=%s approved=%s operator=%s", mdt_id, req.approved, operator_id)
    return {"id": mdt_id, "status": new_status, "status_name": STATUS_MAP.get(new_status, "")}


async def add_member(mdt_id: int, req: MdtMemberAdd, operator_id: int,
                     org_id: int | None = None) -> dict:
    """添加 MDT 参与人员。"""
    mdt = await db.fetchrow(
        "SELECT id, org_id, status FROM t_admin_mdt WHERE id = $1 AND is_deleted = 0", mdt_id,
    )
    # P1-1D：归属校验（BOLA）
    ensure_accessible(mdt, "MDT 会诊", org_id)
    if mdt["status"] not in (1, 3):
        raise ValidationError("只有待审批或已确认的 MDT 才能添加参与人员")

    # 校验医师存在
    doc = await db.fetchrow(
        "SELECT id, name FROM t_admin_physician WHERE id = $1 AND is_deleted = 0",
        req.physician_id,
    )
    if not doc:
        raise ValidationError("医师不存在")

    # 检查是否已添加
    exists = await db.fetchval(
        "SELECT id FROM t_admin_mdt_member WHERE mdt_consultation_id = $1 AND physician_id = $2 AND is_deleted = 0",
        mdt_id, req.physician_id,
    )
    if exists:
        raise ValidationError("该医师已参与此 MDT")

    # 获取医师所在科室
    dept_id = await db.fetchval(
        "SELECT dept_id FROM t_admin_physician WHERE id = $1 AND is_deleted = 0", req.physician_id,
    ) or 0

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "mdt")
        new_id = await conn.insert(
            sql.MDT_MEMBER_INSERT,
            mdt_id, req.physician_id, dept_id, req.role, None,
        )
    logger.info("MDT添加成员: mdt_id=%s physician_id=%s role=%s operator=%s", mdt_id, req.physician_id, req.role, operator_id)
    return {"id": new_id, "mdt_id": mdt_id, "physician_id": req.physician_id, "role": req.role}


async def complete_mdt(mdt_id: int, req: MdtComplete, operator_id: int,
                       org_id: int | None = None) -> dict:
    """完成 MDT 会诊。"""
    mdt = await db.fetchrow(
        "SELECT id, org_id, status FROM t_admin_mdt WHERE id = $1 AND is_deleted = 0", mdt_id,
    )
    # P1-1D：归属校验（BOLA）
    ensure_accessible(mdt, "MDT 会诊", org_id)
    if mdt["status"] != 3:
        raise ValidationError("只有已确认的 MDT 才能完成")

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "mdt")
        result = await conn.execute(
            sql.MDT_UPDATE,
            mdt_id, 4, req.conclusion, req.follow_up_date, operator_id, org_id,
        )
    if result == "UPDATE 0":
        row = await db.fetchrow(
            "SELECT org_id, status FROM t_admin_mdt WHERE id = $1", mdt_id,
        )
        raise_on_zero_update(row, "MDT 会诊", org_id)
    row = await db.fetchrow(sql.MDT_GET, mdt_id)
    logger.info("MDT完成: id=%s operator=%s", mdt_id, operator_id)
    return {"id": row["id"], "mdt_no": row["mdt_no"], "status": 4, "status_name": STATUS_MAP[4]}


# =====================================================
# 工具函数
# =====================================================
def _format(r: Any) -> dict:
    return {
        "id": r["id"],
        "mdt_no": r["mdt_no"],
        "title": r["title"],
        "disease_type": r["disease_diag"] or "",
        "apply_dept_id": r["apply_dept_id"],
        "apply_dept_name": r["apply_dept_name"] or "",
        "applicant_id": r["applicant_id"],
        "applicant_name": r["applicant_name"] or "",
        "planned_time": r["scheduled_time"].isoformat() if r["scheduled_time"] else None,
        "actual_time": r["actual_time"].isoformat() if r["actual_time"] else None,
        "location": r["location"] or "",
        "status": r["status"],
        "status_name": STATUS_MAP.get(r["status"], ""),
        "conclusion": r["conclusion"] or "",
        "follow_up_plan": r["follow_up_plan"] or "",
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    }


def _format_brief(r: Any) -> dict:
    return {
        "id": r["id"],
        "mdt_no": r["mdt_no"],
        "title": r["title"],
        "disease_type": r["disease_diag"] or "",
        "apply_dept_id": r["apply_dept_id"],
        "apply_dept_name": r["apply_dept_name"] or "",
        "applicant_id": r["applicant_id"],
        "applicant_name": r["applicant_name"] or "",
        "planned_time": r["scheduled_time"].isoformat() if r["scheduled_time"] else None,
        "location": r["location"] or "",
        "status": r["status"],
        "status_name": STATUS_MAP.get(r["status"], ""),
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    }
