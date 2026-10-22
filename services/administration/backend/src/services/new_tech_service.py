"""新技术准入服务：申请、审批流转、列表查询。"""
from __future__ import annotations

import logging
from typing import Any

from ..core.exceptions import NotFoundError, ValidationError
from ..database import db
from ..schemas.new_tech import NewTechCreate, NewTechQuery, NewTechUpdate

logger = logging.getLogger(__name__)

STATUS_MAP: dict[int, str] = {
    0: "待立项",
    1: "委员会审批中",
    2: "已通过",
    3: "已拒绝",
    4: "考察期",
    5: "已评定",
    6: "已撤销",
}

# 允许的状态跳转：from_status -> [allowed_to_statuses]
TRANSITIONS: dict[int, list[int]] = {
    0: [1, 6],
    1: [2, 3, 4],
    4: [5],
    5: [6],
}


async def _gen_apply_no() -> str:
    """生成申请编号：NT+YYYYMMDD+4位流水（原子序列，防并发撞号 ADMIN-015）。"""
    from datetime import datetime as _dt
    today = _dt.now().strftime("%Y%m%d")
    try:
        seq = await db.fetchval(
            "SELECT `public`.`fn_nextval`('admin.seq_new_tech_no')"
        )
    except Exception:  # 序列异常时退避：直接用时间戳，保证唯一性优先于格式
        logger.exception("新技术申请号序列生成失败，退化为时间戳编号")
        return f"NT{today}{_dt.now().strftime('%H%M%S%f')[:10]}"
    return f"NT{today}{seq:04d}"


async def create_new_tech(req: NewTechCreate, user_id: int, org_id: int | None = None) -> dict:
    """提交新技术准入申请。"""
    apply_no = await _gen_apply_no()
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "new_tech")
        new_id = await conn.insert(
            """
            INSERT INTO t_admin_new_tech (
                apply_no, title, tech_category, apply_physician_id, dept_id,
                tech_description, literature_ref, risk_assessment,
                expected_benefit, status, created_by, updated_by, org_id
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, 0, $10, $11, $12)
            """,
            apply_no, req.tech_name, req.tech_category,
            req.applicant_id, req.apply_dept_id,
            req.application, req.literature_ref, req.risk_assessment,
            req.expected_benefit, user_id, user_id, org_id,
        )
    logger.info("新技术申请创建: id=%s no=%s applicant=%s", new_id, apply_no, user_id)
    return {"id": new_id, "apply_no": apply_no, "status": 0, "status_name": STATUS_MAP[0]}


async def get_new_tech(tech_id: int) -> dict:
    """新技术详情。"""
    from ..sql import new_tech as sql
    row = await db.fetchrow(sql.TECH_DETAIL, tech_id)
    if not row:
        raise NotFoundError("新技术准入申请不存在")
    return _format(row)


async def list_new_techs(req: NewTechQuery, org_id: int | None = None) -> dict:
    """分页查询列表。"""
    from ..sql import new_tech as sql
    parts: list[str] = []
    args: list[Any] = []

    if org_id is not None:
        parts.append("AND (t.org_id = $%d OR t.org_id IS NULL)" % (len(args) + 1))
        args.append(org_id)
    if req.status is not None:
        parts.append("AND t.status = $%d" % (len(args) + 1))
        args.append(req.status)
    if req.tech_name:
        parts.append("AND t.title LIKE $%d" % (len(args) + 1))
        args.append(f"%{req.tech_name}%")
    if req.dept_id:
        parts.append("AND t.dept_id = $%d" % (len(args) + 1))
        args.append(req.dept_id)
    if req.org_id:
        parts.append("AND (t.org_id = $%d OR t.org_id IS NULL)" % (len(args) + 1))
        args.append(req.org_id)

    where = (" ".join(parts)) if parts else ""

    total = await db.fetchval(sql.TECH_COUNT % {"where": where}, *args)
    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(
        sql.TECH_LIST % {
            "where": where,
            "page_size": req.page_size,
            "offset": offset,
        },
        *args,
    )
    items = [_format_brief(r) for r in rows]
    return {
        "items": items,
        "total": total,
        "page": req.page,
        "page_size": req.page_size,
        "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0,
    }


async def update_new_tech(tech_id: int, req: NewTechUpdate, operator_id: int) -> dict:
    """审批流转：更新状态及相关字段。"""
    tech = await db.fetchrow(
        "SELECT id, status FROM t_admin_new_tech WHERE id = $1 AND is_deleted = 0",
        tech_id,
    )
    if not tech:
        raise NotFoundError("新技术准入申请不存在")

    new_status = req.status
    if new_status is None:
        raise ValidationError("必须指定目标状态")
    if tech["status"] not in TRANSITIONS:
        raise ValidationError(f"当前状态 [{STATUS_MAP.get(tech['status'], '?')}] 不允许操作")
    if new_status not in TRANSITIONS[tech["status"]]:
        allowed = [STATUS_MAP[s] for s in TRANSITIONS[tech["status"]] if s in STATUS_MAP]
        raise ValidationError(
            f"状态非法：当前 [{STATUS_MAP[tech['status']]}] 只能流转到 {', '.join(allowed)}"
        )

    async with db.transaction() as conn:
        await db.set_user_context(conn, operator_id, None, "new_tech")
        await conn.execute(
            """
            UPDATE t_admin_new_tech
            SET status = $2,
                approved_by = COALESCE($3, approved_by),
                committee_opinion = COALESCE($4, committee_opinion),
                approved_at = CASE WHEN $2 IN (2, 3) THEN NOW() ELSE approved_at END,
                updated_by = $5, updated_at = NOW()
            WHERE id = $1
            """,
            tech_id, new_status, req.approved_by,
            req.approval_remark, operator_id,
        )
    logger.info("新技术状态流转: id=%s %s -> %s operator=%s", tech_id, STATUS_MAP[tech["status"]], STATUS_MAP[new_status], operator_id)
    return {"id": tech_id, "status": new_status, "status_name": STATUS_MAP[new_status]}


def _format(r) -> dict:
    return {
        "id": r["id"],
        "apply_no": r["apply_no"],
        "tech_name": r["title"],
        "tech_category": r["tech_category"] or "",
        "applicant_id": r["apply_physician_id"],
        "applicant_name": r["physician_name"] or "",
        "apply_dept_id": r["dept_id"],
        "apply_dept_name": r["dept_name"] or "",
        "application": r["tech_description"] or "",
        "literature_ref": r["literature_ref"] or "",
        "risk_assessment": r["risk_assessment"] or "",
        "expected_benefit": r["expected_benefit"] or "",
        "committee_opinion": r["committee_opinion"] or "",
        "status": r["status"],
        "status_name": STATUS_MAP.get(r["status"], ""),
        # 前端契约字段 approval_remark：库层无独立列，审批备注落 committee_opinion（ADMIN-007：此前读不存在列必 500）
        "approval_remark": r["committee_opinion"] or "",
        "approved_by": r["approved_by"],
        "approved_by_name": r["approved_by_name"] or "",
        "approved_at": r["approved_at"].isoformat() if r["approved_at"] else None,
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    }


def _format_brief(r) -> dict:
    return {
        "id": r["id"],
        "apply_no": r["apply_no"],
        "tech_name": r["title"],
        "tech_category": r["tech_category"] or "",
        "applicant_name": r["physician_name"] or "",
        "apply_dept_name": r["dept_name"] or "",
        "status": r["status"],
        "status_name": STATUS_MAP.get(r["status"], ""),
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        "approved_at": r["approved_at"].isoformat() if r["approved_at"] else None,
    }
