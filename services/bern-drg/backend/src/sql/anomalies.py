"""入组异常 SQL 查询（原生参数化）。"""
from __future__ import annotations

import logging

from ..database import db as _db
from ..utils.mask import mask_name, mask_patient_no

logger = logging.getLogger(__name__)

# 异常类型枚举
ANOMALY_TYPE_NAMES = {
    "misgroup": "错误入组",
    "high_cost": "高额费用",
    "long_stay": "超长住院",
    "low_weight": "低权重",
    "death": "死亡病例",
    "complication": "并发症/合并症",
}

# 状态枚举
STATUS_NAMES = {
    0: "待处理",
    1: "处理中",
    2: "已解决",
    3: "已关闭",
}


async def list_anomalies(
    anomaly_type: str | None,
    status: int | None,
    drg_group: str | None,
    page: int,
    page_size: int,
    keyword: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    """分页查询异常记录，JOIN v_drg_mr_wide（宽表拆分兼容视图）获取病例信息。

    keyword 按病案号/患者姓名模糊过滤（DRGQuery 页搜索框）；
    start_date/end_date 按病例入院日期过滤（DRGQuery 页日期区间）。
    """
    conditions = ["a.is_deleted = 0"]
    args: list = []
    idx = 1

    if anomaly_type:
        conditions.append(f"a.anomaly_type = ${idx}")
        args.append(anomaly_type)
        idx += 1
    if status is not None:
        conditions.append(f"a.status = ${idx}")
        args.append(status)
        idx += 1
    if drg_group:
        conditions.append(f"a.drg_code = ${idx}")
        args.append(drg_group)
        idx += 1
    if keyword:
        # 病案号/患者姓名任一命中；计数与列表共用同一 EXISTS 子查询保证口径一致
        conditions.append(
            f"EXISTS (SELECT 1 FROM v_drg_mr_wide km WHERE km.id = a.record_id "
            f"AND km.is_deleted = 0 "
            f"AND (km.`病案号` LIKE ${idx} OR km.`姓名` LIKE ${idx}))"
        )
        args.append(f"%{keyword}%")
        idx += 1
    if start_date:
        conditions.append(
            f"EXISTS (SELECT 1 FROM v_drg_mr_wide dm WHERE dm.id = a.record_id "
            f"AND dm.is_deleted = 0 "
            f"AND dm.`入院时间` REGEXP '^[0-9]{{4}}/[0-9]{{1,2}}/[0-9]{{1,2}}$' "
            f"AND STR_TO_DATE(dm.`入院时间`, '%Y/%m/%d') >= ${idx})"
        )
        args.append(start_date)
        idx += 1
    if end_date:
        conditions.append(
            f"EXISTS (SELECT 1 FROM v_drg_mr_wide dm WHERE dm.id = a.record_id "
            f"AND dm.is_deleted = 0 "
            f"AND dm.`入院时间` REGEXP '^[0-9]{{4}}/[0-9]{{1,2}}/[0-9]{{1,2}}$' "
            f"AND STR_TO_DATE(dm.`入院时间`, '%Y/%m/%d') <= ${idx})"
        )
        args.append(end_date)
        idx += 1

    where = " AND ".join(conditions)

    # 总数
    total = await _db.fetchval(
        f"SELECT COUNT(*) FROM t_drg_anomaly a WHERE {where}",
        *args,
    )
    total = int(total or 0)

    # 列表
    offset = max(0, (page - 1) * page_size)
    rows = await _db.fetch(
        f"""
        SELECT
            a.id,
            a.record_id,
            a.drg_code,
            a.drg_name,
            a.anomaly_type,
            a.severity,
            a.status,
            a.review_comment,
            a.created_at,
            m.`病案号`,
            m.`姓名` AS patient_name,
            m.`性别`,
            m.`出院科别`,
            m.`出院主要诊断名称`,
            m.`实际住院（天）` AS los_days,
            m.`住院总费用` AS total_cost
        FROM t_drg_anomaly a
        LEFT JOIN v_drg_mr_wide m ON m.id = a.record_id AND m.is_deleted = 0
        WHERE {where}
        ORDER BY a.created_at DESC
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args,
        page_size,
        offset,
    )

    items = []
    for r in rows:
        items.append({
            "id": int(r["id"]),
            "record_id": int(r["record_id"]),
            "drg_code": r["drg_code"],
            "drg_name": r["drg_name"] or "",
            "anomaly_type": r["anomaly_type"],
            "anomaly_type_name": ANOMALY_TYPE_NAMES.get(r["anomaly_type"], r["anomaly_type"] or ""),
            "severity": int(r["severity"]) if r["severity"] else 0,
            "status": int(r["status"]) if r["status"] else 0,
            "status_name": STATUS_NAMES.get(int(r["status"] or 0), ""),
            "review_comment": r["review_comment"] or "",
            "created_at": str(r["created_at"])[:19] if r["created_at"] else "",
            # P2-1：患者姓名/病案号出口脱敏
            "patient_no": mask_patient_no(r["病案号"]),
            "patient_name": mask_name(r["patient_name"]),
            "gender": r["性别"] or "",
            "dept_name": r["出院科别"] or "",
            "diagnosis_name": r["出院主要诊断名称"] or "",
            "los_days": int(r["los_days"]) if r["los_days"] else None,
            "total_cost": float(r["total_cost"]) if r["total_cost"] else None,
        })
    return {"total": total, "items": items}


async def get_anomaly(anomaly_id: int) -> dict:
    """获取单条异常记录详情。"""
    row = await _db.fetchrow(
        """
        SELECT
            a.id,
            a.record_id,
            a.drg_code,
            a.drg_name,
            a.anomaly_type,
            a.severity,
            a.status,
            a.anomaly_detail,
            a.review_comment,
            a.created_at,
            a.updated_at,
            u.real_name AS reviewer_name,
            a.reviewed_at
        FROM t_drg_anomaly a
        LEFT JOIN `public`.`sys_user` u ON u.id = a.reviewer_id AND u.is_deleted = 0
        WHERE a.id = $1 AND a.is_deleted = 0
        """,
        anomaly_id,
    )
    if row is None:
        raise ValueError(f"异常记录不存在: {anomaly_id}")

    # 病例基本信息（病案可能已被清理：case_row 为空时 case_info 全字段回退空值，不再 500）
    case_row = await _db.fetchrow(
        """
        SELECT
            m.id AS record_id,
            `病案号`,
            `姓名` AS patient_name,
            `性别`,
            `年龄（岁）` AS age,
            `出院科别`,
            d.dept_name,
            `出院主要诊断编码`,
            `出院主要诊断名称`,
            `主要手术操作名称`,
            `实际住院（天）` AS los_days,
            `住院总费用`,
            `住院总费用其中自付金额` AS self_pay,
            `入院时间`,
            `出院时间`,
            `主治医师`
        FROM v_drg_mr_wide m
        LEFT JOIN t_drg_dept_dict d ON d.dept_code = m.`出院科别` AND d.is_deleted = 0
        WHERE m.id = $1 AND m.is_deleted = 0
        """,
        row["record_id"],
    )
    # P2-10：统一判空守卫（此前除 record_id 外取值无守卫，病案缺失即 500）
    case = case_row or {}

    # 处理记录（同一 record_id 的多条异常处理日志）
    handle_rows = await _db.fetch(
        """
        SELECT r.id, r.drg_code, r.anomaly_type, r.status, r.review_comment,
               r.reviewer_id, u.real_name AS reviewer_name, r.reviewed_at, r.created_at
        FROM t_drg_anomaly r
        LEFT JOIN `public`.`sys_user` u ON u.id = r.reviewer_id AND u.is_deleted = 0
        WHERE r.record_id = $1 AND r.is_deleted = 0
        ORDER BY r.created_at DESC
        """,
        row["record_id"],
    )
    handles = [
        {
            "id": int(h["id"]),
            "drg_code": h["drg_code"],
            "anomaly_type": h["anomaly_type"],
            "status": int(h["status"]) if h["status"] else 0,
            "status_name": STATUS_NAMES.get(int(h["status"] or 0), ""),
            "review_comment": h["review_comment"] or "",
            "reviewer_name": h["reviewer_name"] or "",
            "reviewed_at": str(h["reviewed_at"])[:19] if h["reviewed_at"] else "",
            "created_at": str(h["created_at"])[:19] if h["created_at"] else "",
        }
        for h in handle_rows
    ]

    return {
        "id": int(row["id"]),
        "record_id": int(row["record_id"]),
        "drg_code": row["drg_code"],
        "drg_name": row["drg_name"] or "",
        "anomaly_type": row["anomaly_type"],
        "anomaly_type_name": ANOMALY_TYPE_NAMES.get(row["anomaly_type"], row["anomaly_type"] or ""),
        "severity": int(row["severity"]) if row["severity"] else 0,
        "status": int(row["status"]) if row["status"] else 0,
        "status_name": STATUS_NAMES.get(int(row["status"] or 0), ""),
        "anomaly_detail": row["anomaly_detail"] or "",
        "review_comment": row["review_comment"] or "",
        "reviewer_name": row["reviewer_name"] or "",
        "reviewed_at": str(row["reviewed_at"])[:19] if row["reviewed_at"] else "",
        "created_at": str(row["created_at"])[:19] if row["created_at"] else "",
        "updated_at": str(row["updated_at"])[:19] if row["updated_at"] else "",
        "case_info": {
            "record_id": int(case["record_id"]) if case.get("record_id") is not None else None,
            # P2-1：患者姓名/病案号出口脱敏
            "patient_no": mask_patient_no(case.get("病案号")),
            "patient_name": mask_name(case.get("patient_name")),
            "gender": case.get("性别") or "",
            "age": case.get("age") or "",
            "dept_code": case.get("出院科别") or "",
            "dept_name": case.get("dept_name") or "",
            "diagnosis_code": case.get("出院主要诊断编码") or "",
            "diagnosis_name": case.get("出院主要诊断名称") or "",
            "surgery_name": case.get("主要手术操作名称") or "",
            "los_days": int(case["los_days"]) if case.get("los_days") else None,
            "total_cost": float(case["住院总费用"]) if case.get("住院总费用") else None,
            "self_pay": float(case["self_pay"]) if case.get("self_pay") else None,
            "admit_date": str(case["入院时间"])[:10] if case.get("入院时间") else "",
            "discharge_date": str(case["出院时间"])[:10] if case.get("出院时间") else "",
            "attending_physician": case.get("主治医师") or "",
        },
        "handle_logs": handles,
    }


async def handle_anomaly(anomaly_id: int, status: int, handle_remark: str | None, reviewer_id: int) -> dict:
    """处理异常记录：更新状态和备注，同时更新关联的 record_id 的 review 状态。"""
    # 检查记录是否存在
    existing = await _db.fetchrow(
        "SELECT id, record_id, status FROM t_drg_anomaly WHERE id = $1 AND is_deleted = 0",
        anomaly_id,
    )
    if existing is None:
        raise ValueError(f"异常记录不存在: {anomaly_id}")

    # 更新处理记录（事务包裹：与后续状态联动 UPDATE 同事务提交，失败一并回滚）
    async with _db.transaction() as conn:
        await conn.execute(
            """
            UPDATE t_drg_anomaly
            SET status = $1, review_comment = $2, reviewer_id = $3,
                reviewed_at = NOW(), updated_at = NOW()
            WHERE id = $4
            """,
            status,
            handle_remark,
            reviewer_id,
            anomaly_id,
        )

    # 若全部子异常均已处理，同步更新 record_id 下其他未处理异常的状态
    if status in (2, 3):
        pending_count = await _db.fetchval(
            "SELECT COUNT(*) FROM t_drg_anomaly WHERE record_id = $1 AND status = 0 AND is_deleted = 0",
            existing["record_id"],
        )
        logger.info(
            "异常 #%s 已处理，关联病例 %s 仍有 %s 条待处理",
            anomaly_id,
            existing["record_id"],
            pending_count,
        )

    return await get_anomaly(anomaly_id)
