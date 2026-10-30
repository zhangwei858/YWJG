"""入组异常 SQL 查询（原生参数化）。"""
from __future__ import annotations

import re

from ywjg_common.sqlbind import LIKE_ESCAPE_SQL, like_contains

from ..core.exceptions import NotFoundError
from ..database import db as _db
from ..utils.mask import mask_name, mask_patient_no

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

# 状态转移表（BERNDRG-008）：待处理→处理中/已解决/已关闭；处理中→已解决/已关闭；
# 已解决→已关闭（复核归档）；已关闭是终态。同状态重复提交按幂等处理，不落库。
ALLOWED_TRANSITIONS: dict[int, set[int]] = {
    0: {1, 2, 3},
    1: {2, 3},
    2: {3},
    3: set(),
}

# `t_drg_mr.实际住院（天）` 与 `住院总费用` 是 TEXT 列（V1__mysql_baseline.sql:185），
# 同步进来的原值可能是 '8.5'、'8天'、'-1'、'' 这类形态。
# BERNDRG-001：原先直接 int(r["los_days"])，一个非数字文本就让整页列表 500。
# 口径：解析不出来的按"缺失"（None）处理，与 `medical_record_fact` 视图的
# REGEXP→NULL 保持一致，绝不因为脏数据把接口打挂。
_NUM_RE = re.compile(r"^-?\d+(?:\.\d+)?$")


def _parse_num(value: object) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if not _NUM_RE.match(text):
        return None
    try:
        return float(text)
    except (TypeError, ValueError):  # pragma: no cover - 正则已挡，留作兜底
        return None


def _parse_los(value: object) -> int | None:
    """住院日按整天数返回（'8.5' → 8），与视图层 NULL 口径同源。"""
    num = _parse_num(value)
    return int(num) if num is not None else None


def _parse_money(value: object) -> float | None:
    num = _parse_num(value)
    return round(num, 2) if num is not None else None


async def list_anomalies(
    anomaly_type: str | None,
    status: int | None,
    drg_group: str | None,
    page: int,
    page_size: int,
    keyword: str | None = None,
    discharge_from: str | None = None,
    discharge_to: str | None = None,
) -> dict:
    """分页查询异常记录，JOIN v_drg_mr_wide（宽表拆分兼容视图）获取病例信息。"""
    conditions = ["a.is_deleted = 0"]
    case_conditions: list[str] = []  # 引用 m. 列，需要把 JOIN 一起带进 COUNT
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
    # BERNDRG-016：改前接口只认 type/status/drg_group，前端 DRGQuery 的病案号关键字与
    # 出院日期区间被 loadData 直接丢掉——控件存在但永远不起作用。
    # 关键字走共享 like_contains，`%`/`_` 不当通配符（CM-023/BERNDRG-029 同族）。
    if keyword:
        case_conditions.append(
            f"(m.`病案号` LIKE ${idx}{LIKE_ESCAPE_SQL} OR m.`姓名` LIKE ${idx + 1}{LIKE_ESCAPE_SQL})"
        )
        args.extend([like_contains(keyword), like_contains(keyword)])
        idx += 2
    if discharge_from or discharge_to:
        # 出院时间是 TEXT 原值（'YYYY/M/D'），先按视图同款 REGEXP 守卫再 STR_TO_DATE，
        # 否则脏值让整表比较退化成 NULL 甚至报错。
        case_conditions.append("m.`出院时间` REGEXP '^[0-9]{4}/[0-9]{1,2}/[0-9]{1,2}$'")
        if discharge_from:
            case_conditions.append(f"STR_TO_DATE(m.`出院时间`, '%Y/%m/%d') >= STR_TO_DATE(${idx}, '%Y-%m-%d')")
            args.append(discharge_from)
            idx += 1
        if discharge_to:
            case_conditions.append(f"STR_TO_DATE(m.`出院时间`, '%Y/%m/%d') <= STR_TO_DATE(${idx}, '%Y-%m-%d')")
            args.append(discharge_to)
            idx += 1

    where = " AND ".join(conditions + case_conditions)
    join = "LEFT JOIN v_drg_mr_wide m ON m.id = a.record_id AND m.is_deleted = 0" if case_conditions else ""

    # 总数（筛选口径与列表一致：带病例侧条件时同样带上 JOIN）
    total = await _db.fetchval(
        f"SELECT COUNT(*) FROM t_drg_anomaly a {join} WHERE {where}",
        *args,
    )
    total = int(total or 0)

    # 列表
    # BERNDRG-031：详情侧 JOIN 了科室字典、列表侧漏了，同一条异常在列表显示科室码、在详情显示科室名。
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
            COALESCE(d.dept_name, CONCAT('未知科室(', m.`出院科别`, ')')) AS dept_name,
            m.`出院主要诊断名称`,
            m.`实际住院（天）` AS los_days,
            m.`住院总费用` AS total_cost
        FROM t_drg_anomaly a
        LEFT JOIN v_drg_mr_wide m ON m.id = a.record_id AND m.is_deleted = 0
        LEFT JOIN t_drg_dept_dict d ON d.dept_code = m.`出院科别` AND d.is_deleted = 0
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
            "patient_no": mask_patient_no(r["病案号"]),
            "patient_name": mask_name(r["patient_name"]),
            "gender": r["性别"] or "",
            "dept_name": r["dept_name"] or r["出院科别"] or "",
            "diagnosis_name": r["出院主要诊断名称"] or "",
            "los_days": _parse_los(r["los_days"]),
            "total_cost": _parse_money(r["total_cost"]),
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
        raise NotFoundError(f"异常记录不存在: {anomaly_id}")

    # 病例基本信息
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
        "case_info": _case_info(case_row),
        "handle_logs": handles,
    }


def _case_info(case_row: dict | None) -> dict:
    """详情里的病例基本块。

    BERNDRG-024（本轮 live 复验新登记）：`t_drg_anomaly.record_id` 允许悬空
    （异常产生后病案被软删/重同步删除），原实现无条件 `case_row["病案号"]` →
    None 上取键抛 TypeError，异常详情整页 500。改为缺病案时返回空壳，
    异常本身的信息仍然可读——异常记录不该因为病案缺失而彻底打不开。
    """
    if not case_row:
        return {
            "record_id": None, "patient_no": "", "patient_name": "", "gender": "",
            "age": "", "dept_code": "", "dept_name": "", "diagnosis_code": "",
            "diagnosis_name": "", "surgery_name": "", "los_days": None,
            "total_cost": None, "self_pay": None, "admit_date": "",
            "discharge_date": "", "attending_physician": "", "case_missing": True,
        }
    return {
        "record_id": int(case_row["record_id"]) if case_row["record_id"] else None,
        "patient_no": mask_patient_no(case_row["病案号"]),
        "patient_name": mask_name(case_row["patient_name"]),
        "gender": case_row["性别"] or "",
        "age": case_row["age"] or "",
        "dept_code": case_row["出院科别"] or "",
        "dept_name": case_row["dept_name"] or "",
        "diagnosis_code": case_row["出院主要诊断编码"] or "",
        "diagnosis_name": case_row["出院主要诊断名称"] or "",
        "surgery_name": case_row["主要手术操作名称"] or "",
        "los_days": _parse_los(case_row["los_days"]),
        "total_cost": _parse_money(case_row["住院总费用"]),
        "self_pay": _parse_money(case_row["self_pay"]),
        "admit_date": str(case_row["入院时间"])[:10] if case_row["入院时间"] else "",
        "discharge_date": str(case_row["出院时间"])[:10] if case_row["出院时间"] else "",
        "attending_physician": case_row["主治医师"] or "",
        "case_missing": False,
    }


async def lock_anomaly(anomaly_id: int) -> dict:
    """事务内取异常当前状态并锁行，供 handle 路径做"先校验后写"。

    BERNDRG-002：改前是 UPDATE 自动提交、提交之后才调 `get_anomaly` 读校验，
    读侧一崩（脏文本 int() / 病案悬空）就被 service 层伪装成 404，
    客户端看到"记录不存在"而库里那行**已经改完了**。
    现在整条路径包在一个事务里（`db.transaction()`），锁行 → 校验 → 守卫写 → 读回，
    任何一步失败都回滚，不存在"写成功但响应失败"。
    """
    row = await _db.fetchrow(
        "SELECT id, record_id, status FROM t_drg_anomaly WHERE id = $1 AND is_deleted = 0 FOR UPDATE",
        anomaly_id,
    )
    if row is None:
        raise NotFoundError(f"异常记录不存在: {anomaly_id}")
    return row


async def apply_handle(
    anomaly_id: int,
    status: int,
    from_statuses: set[int],
    handle_remark: str | None,
    reviewer_id: int,
) -> int:
    """带前置状态约束的更新（BERNDRG-008），返回受影响行数。

    `from_statuses` 是**前置状态**集合（调用方锁行后校验过的那个当前状态），
    不是"允许转去的目标状态"——传错会让合法转移恒 0 行、被误判成并发冲突。
    行数=0 表示并发下该行的状态已被他人改动——调用方据此判冲突，
    而不是把"我以为的当前状态"当成真。
    """
    ordered = sorted(from_statuses)
    in_list = ", ".join(f"${4 + i + 1}" for i in range(len(ordered)))
    result = await _db.execute(
        f"""
        UPDATE t_drg_anomaly
        SET status = $1, review_comment = $2, reviewer_id = $3,
            reviewed_at = NOW(), updated_at = NOW()
        WHERE id = $4 AND status IN ({in_list}) AND is_deleted = 0
        """,
        status, handle_remark, reviewer_id, anomaly_id, *ordered,
    )
    return int(result.split()[-1])
