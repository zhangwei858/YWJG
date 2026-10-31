"""医疗纠纷管理服务：创建、查询、更新、转办。

对应数据库表 t_admin_complaint / t_admin_complaint_xfer。
"""
from __future__ import annotations

import logging
from datetime import datetime as _dt
from typing import Any

from pymysql.err import IntegrityError

from ..core.exceptions import ConflictError, ValidationError
from ..core.ownership import ensure_accessible, raise_on_zero_update
from ..core.security import get_aes
from ..database import db
from ..sql import complaints as sql
from src.schemas.complaint import ComplaintCreate, ComplaintTransfer as TransferReq, ComplaintUpdate, ComplaintQuery

logger = logging.getLogger(__name__)

# 状态映射
STATUS_MAP: dict[int, str] = {
    0: "待登记",
    1: "处理中",
    2: "已结案",
    3: "已归档",
}

# 严重级别映射
SEVERITY_MAP: dict[int, str] = {
    1: "一般",
    2: "较重",
    3: "严重",
}

# 状态机：合法状态转移（待登记→处理中/已结案；处理中→已结案；已结案→已归档）
STATUS_TRANSITIONS: dict[int, set[int]] = {
    0: {1, 2},
    1: {2},
    2: {3},
}


async def _gen_complaint_no() -> str:
    """生成投诉编号：CPL+YYYYMMDD+4位流水（原子序列，防并发撞号 P1-6）。

    与 new_tech_service._gen_apply_no 同口径：fn_nextval 原子递增，
    序列异常时退化为时间戳，唯一性优先于格式。
    """
    today = _dt.now().strftime("%Y%m%d")
    try:
        seq = await db.fetchval(sql.COMPLAINT_GENERATE_NO)
    except Exception:
        logger.exception("投诉编号序列生成失败，退化为时间戳编号")
        return f"CPL{today}{_dt.now().strftime('%H%M%S%f')[:10]}"
    return f"CPL{today}{seq:04d}"


async def create_complaint(req: ComplaintCreate, user_id: int,
                           org_id: int | None = None) -> dict:
    """创建投诉记录，返回编号与 id。"""
    complaint_no = await _gen_complaint_no()
    # P2-5：敏感字段（投诉人手机号/患者身份证）走共享 AES 加密落列
    aes = get_aes()
    complainant_phone_enc = aes.encrypt(req.complainant_phone) if req.complainant_phone else None
    patient_id_card_enc = aes.encrypt(req.patient_id_card) if req.patient_id_card else None
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_complaint")
        try:
            new_id = await conn.insert(
                sql.COMPLAINT_INSERT,
                complaint_no,
                req.title,
                req.complainant_name,
                complainant_phone_enc,
                patient_id_card_enc,
                req.complaint_type,
                req.dept_id,
                req.involved_physician_id,
                req.severity_level,
                req.description,
                org_id,
                user_id,
            )
        except IntegrityError:
            # P1-6：序列极端退化（时间戳兜底）下并发同秒撞唯一键的兜底
            raise ConflictError("投诉编号生成冲突，请重试")
    logger.info(
        "创建投诉: id=%s no=%s creator=%s org=%s title=%s",
        new_id, complaint_no, user_id, org_id, req.title,
    )
    return {
        "id": new_id,
        "complaint_no": complaint_no,
        "status": 0,
        "status_name": STATUS_MAP[0],
    }


async def list_complaints(req: ComplaintQuery, org_id: int | None = None) -> dict:
    """分页查询投诉列表。"""
    where_sql, args = sql.build_list_filter(org_id=org_id, status=req.status,
                                            complaint_type=req.complaint_type,
                                            dept_id=req.dept_id)
    total = await db.fetchval(sql.count_sql(where_sql), *args)

    offset = (req.page - 1) * req.page_size
    rows = await db.fetch(sql.list_sql(where_sql, req.page_size, offset), *args)

    items = [_format_brief(r) for r in rows]
    return {
        "items": items,
        "total": total,
        "page": req.page,
        "page_size": req.page_size,
        "total_pages": (total + req.page_size - 1) // req.page_size if req.page_size else 0,
    }


async def get_complaint(complaint_id: int, org_id: int | None = None) -> dict:
    """获取投诉详情（含转办记录）。"""
    # COMPLAINT_GET 为 c.*，迁移 V7 后含 org_id 列
    row = await db.fetchrow(sql.COMPLAINT_GET, complaint_id)
    # P1-1D：按 ID 详情归属校验（不存在 404 / 跨机构 403）
    ensure_accessible(row, "投诉", org_id)
    transfers = await db.fetch(sql.COMPLAINT_TRANSFERS, complaint_id)
    result = _format_detail(row)
    result["transfers"] = [_format_transfer(t) for t in transfers]
    return result


def _masked_sensitive(row: Any) -> dict:
    """P2-5：解密敏感列并脱敏输出（手机号 138****1234 / 身份证 110101********1234）。"""
    aes = get_aes()
    phone = None
    if row.get("complainant_phone_encrypted"):
        try:
            phone = aes.mask_phone(aes.decrypt(row["complainant_phone_encrypted"]))
        except Exception as exc:
            logger.warning("投诉人手机号解密失败: complaint_id=%s err=%s", row.get("id"), exc)
            phone = "****"
    id_card = None
    if row.get("patient_id_card_encrypted"):
        try:
            id_card = aes.mask_id_card(aes.decrypt(row["patient_id_card_encrypted"]))
        except Exception as exc:
            logger.warning("患者身份证解密失败: complaint_id=%s err=%s", row.get("id"), exc)
            id_card = "****"
    return {"complainant_phone": phone, "patient_id_card": id_card}


async def update_complaint(complaint_id: int, req: ComplaintUpdate, user_id: int,
                           org_id: int | None = None) -> dict:
    """更新投诉信息。"""
    existing = await db.fetchrow(sql.COMPLAINT_GET_STATUS, complaint_id)
    # P1-1D：归属校验（不存在 404 / 跨机构 403）
    ensure_accessible(existing, "投诉", org_id)

    # 状态机校验：非法跳转直接拒绝（422），不落库
    if req.status is not None and req.status != existing["status"]:
        allowed = STATUS_TRANSITIONS.get(existing["status"], set())
        if req.status not in allowed:
            raise ValidationError(
                f"非法状态跳转: {STATUS_MAP.get(existing['status'])} → "
                f"{STATUS_MAP.get(req.status, req.status)}"
            )

    status_set = req.status is not None  # P1-3：status 列只允许出现一次，否则 MySQL 1110 → 500
    update_sql, params = sql.build_update(
        user_id=user_id,
        title=req.title,
        description=req.description,
        status=req.status,
        mark_resolved=req.status in (2, 3),
        severity_level=req.severity_level,
        handler_id=req.handler_id,
        auto_assign=req.handler_id is not None and existing["status"] == 0 and not status_set,
        complainant_phone_encrypted=(get_aes().encrypt(req.complainant_phone)
                                     if req.complainant_phone is not None else None),
        patient_id_card_encrypted=(get_aes().encrypt(req.patient_id_card)
                                   if req.patient_id_card is not None else None),
    )
    params.append(complaint_id)
    params.append(org_id)
    # P1-1D：org 归属守卫；P1-5 同口径：0 行 → 重查行区分 404/403/409
    result = await db.execute(update_sql, *params)
    if result == "UPDATE 0":
        row = await db.fetchrow(sql.COMPLAINT_GET_ORG_STATUS, complaint_id)
        raise_on_zero_update(row, "投诉", org_id)
    logger.info("更新投诉: id=%s operator=%s", complaint_id, user_id)
    if req.status is not None:
        new_status = req.status
    elif req.handler_id is not None and existing["status"] == 0 and not status_set:
        new_status = 1
    else:
        new_status = existing["status"]
    return {
        "id": complaint_id,
        "status": new_status,
        "status_name": STATUS_MAP.get(new_status, ""),
    }


async def transfer_complaint(complaint_id: int, req: TransferReq, user_id: int,
                             org_id: int | None = None) -> dict:
    """转办投诉。"""
    existing = await db.fetchrow(sql.COMPLAINT_GET_TRANSFER_BASE, complaint_id)
    # P1-1D：归属校验（不存在 404 / 跨机构 403）
    ensure_accessible(existing, "投诉", org_id)
    if existing["status"] not in (0, 1):
        raise ValidationError("仅待登记或处理中状态的投诉可以转办")

    from_dept_id = existing["dept_id"]
    async with db.transaction() as conn:
        await db.set_user_context(conn, user_id, None, "t_admin_complaint")
        new_id = await conn.insert(
            sql.XFER_INSERT,
            complaint_id,
            from_dept_id,
            req.to_dept_id,
            req.to_handler_id,
            req.reason,
            user_id,
            user_id,
        )
        # 同事务同步主表：科室/处理人更新（ADMIN-004：此前仅写流水表，主表永不更新）；
        # 待登记(0)转办后视为派单 → 处理中(1)。与 update_complaint 指派处理人的规则保持一致。
        if req.to_handler_id is not None and existing["status"] == 0:
            await conn.execute(
                sql.XFER_APPLY_WITH_HANDLER,
                complaint_id, req.to_dept_id, req.to_handler_id, user_id,
            )
        else:
            await conn.execute(
                sql.XFER_APPLY_KEEP_HANDLER,
                complaint_id, req.to_dept_id, req.to_handler_id, user_id,
            )
        # transferred_at 由库侧默认值生成，需在事务内回读
        row = await conn.fetchrow(sql.XFER_GET_BY_ID, new_id)
    logger.info(
        "转办投诉: id=%s from_dept=%s to_dept=%s operator=%s",
        complaint_id, from_dept_id, req.to_dept_id, user_id,
    )
    return {
        "transfer_id": row["id"],
        "transferred_at": row["transferred_at"].isoformat() if row["transferred_at"] else None,
    }


# =====================================================
# 格式化辅助函数
# =====================================================

def _format_brief(r: Any) -> dict:
    return {
        "id": r["id"],
        "complaint_no": r["complaint_no"],
        "title": r["title"],
        "complainant_name": r["complainant_name"] or "",
        "complaint_type": r["complaint_type"] or "",
        "severity_level": r["severity_level"],
        "severity_name": SEVERITY_MAP.get(r["severity_level"], ""),
        "status": r["status"],
        "status_name": STATUS_MAP.get(r["status"], ""),
        "dept_id": r["dept_id"],
        "dept_name": r["dept_name"] or "",
        "involved_physician_id": r["involved_physician_id"],
        "physician_name": r["physician_name"] or "",
        "handler_id": r["handler_id"],
        "handler_name": r["handler_name"] or "",
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
    }


def _format_detail(r: Any) -> dict:
    # P2-5：详情返回脱敏后的敏感字段（密文不出服务层）
    masked = _masked_sensitive(r)
    return {
        "id": r["id"],
        "complaint_no": r["complaint_no"],
        "title": r["title"],
        "complainant_name": r["complainant_name"] or "",
        "complainant_phone": masked["complainant_phone"],
        "patient_id_card": masked["patient_id_card"],
        "complaint_type": r["complaint_type"] or "",
        "severity_level": r["severity_level"],
        "severity_name": SEVERITY_MAP.get(r["severity_level"], ""),
        "status": r["status"],
        "status_name": STATUS_MAP.get(r["status"], ""),
        "dept_id": r["dept_id"],
        "dept_name": r["dept_name"] or "",
        "involved_physician_id": r["involved_physician_id"],
        "physician_name": r["physician_name"] or "",
        "handler_id": r["handler_id"],
        "handler_name": r["handler_name"] or "",
        "description": r["description"] or "",
        "result_summary": r["result_summary"] or "",
        "assigned_at": r["assigned_at"].isoformat() if r.get("assigned_at") else None,
        "resolved_at": r["resolved_at"].isoformat() if r.get("resolved_at") else None,
        "created_by_name": r["created_by_name"] or "",
        "updated_by_name": r["updated_by_name"] or "",
        "created_at": r["created_at"].isoformat() if r["created_at"] else None,
        "updated_at": r["updated_at"].isoformat() if r.get("updated_at") else None,
    }


def _format_transfer(r: Any) -> dict:
    return {
        "id": r["id"],
        "complaint_id": r["complaint_id"],
        "from_dept_id": r["from_dept_id"],
        "from_dept_name": r["from_dept_name"] or "",
        "to_dept_id": r["to_dept_id"],
        "to_dept_name": r["to_dept_name"] or "",
        "to_handler_id": r["to_handler_id"],
        "to_handler_name": r["to_handler_name"] or "",
        "reason": r["reason"] or "",
        "transferred_by": r["transferred_by"],
        "transferred_by_name": r["transferred_by_name"] or "",
        "transferred_at": r["transferred_at"].isoformat() if r["transferred_at"] else None,
    }
