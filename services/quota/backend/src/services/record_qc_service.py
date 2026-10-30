"""病历内涵质控服务。

融合 hospital-quality-platform 的 record_qc 模块。
复用现有 department、sys_user 等基础表，新增 t_quota_rec_qc 表。
P0-D：patient_name 以 AES 密文落库，读出口统一经 mask_patient_name 脱敏。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..core.exceptions import ValidationError
from ..database import db
from ..utils.patient_privacy import encrypt_patient_name, mask_patient_name

logger = logging.getLogger(__name__)

# QUOTA-012：写侧科室存在性校验。`t_quota_rec_qc.department_id` 上没有外键，而列表/科室统计的
# 口径是 `JOIN `public`.`department` … AND is_deleted = 0`，不校验就会写出"接口返回成功、列表永远查不到"
# 的悬空记录（total 与明细同时错位）。
_DEPARTMENT_EXISTS = (
    "SELECT EXISTS(SELECT 1 FROM `public`.`department` WHERE id = $1 AND is_deleted = 0)"
)


async def _ensure_department_exists(department_id: int) -> None:
    if not await db.fetchval(_DEPARTMENT_EXISTS, department_id):
        raise ValidationError(f"科室不存在: {department_id}")

RECORD_TYPE_MAP = {
    "入院记录": "入院记录",
    "首次病程": "首次病程记录",
    "日常病程": "日常病程记录",
    "出院记录": "出院记录",
    "手术记录": "手术记录",
}

QC_TYPE_MAP = {
    "常规质控": "常规质控",
    "专项质控": "专项质控",
    "重点质控": "重点质控",
    "随机抽查": "随机抽查",
}


def _status_from_score(score: float) -> str:
    """根据综合评分判定状态。"""
    if score >= 90:
        return "优秀"
    elif score >= 80:
        return "合格"
    else:
        return "需整改"


async def get_stats(
    dept_id: Optional[int] = None,
    qc_type: Optional[str] = None,
    status: Optional[str] = None,
) -> dict[str, Any]:
    """内涵质控统计概览。"""
    where = "WHERE rqt.is_deleted = 0"
    args: list[Any] = []
    idx = 1

    if dept_id is not None:
        where += f" AND rqt.department_id = ${idx}"
        args.append(dept_id)
        idx += 1
    if qc_type is not None:
        where += f" AND rqt.qc_type = ${idx}"
        args.append(qc_type)
        idx += 1
    if status is not None:
        where += f" AND rqt.status = ${idx}"
        args.append(status)
        idx += 1

    # 总体统计
    overall_row = await db.fetch(
        f"""
        SELECT
            COUNT(*) as total,
            ROUND(AVG(rqt.score), 1) as avg_score,
            ROUND(AVG(rqt.diagnosis_logic), 1) as avg_diag,
            ROUND(AVG(rqt.treatment_rationality), 1) as avg_treat,
            ROUND(AVG(rqt.record_timeliness), 1) as avg_time,
            ROUND(AVG(rqt.logic_consistency), 1) as avg_logic,
            SUM(CASE WHEN rqt.status = '优秀' THEN 1 ELSE 0 END) as excellent,
            SUM(CASE WHEN rqt.status = '合格' THEN 1 ELSE 0 END) as qualified,
            SUM(CASE WHEN rqt.status = '需整改' THEN 1 ELSE 0 END) as need_fix,
            SUM(rqt.defect_count) as total_defects
        FROM t_quota_rec_qc rqt
        {where}
        """,
        *args,
    )
    overall = overall_row[0] if overall_row else {}

    # 科室统计
    dept_rows = await db.fetch(
        f"""
        SELECT
            d.id as dept_id,
            d.dept_name,
            COUNT(*) as total,
            ROUND(AVG(rqt.score), 1) as avg_score,
            SUM(CASE WHEN rqt.status = '需整改' THEN 1 ELSE 0 END) as need_fix
        FROM t_quota_rec_qc rqt
        # 科室分组按 dept 归组，未挂到有效科室的记录无法归组，这里保持 INNER JOIN：
        # "各科室之和 ≤ overall.total" 是预期差值，差额即悬空/软删科室的记录（QUOTA-012 核查结论）。
        JOIN `public`.`department` d ON d.id = rqt.department_id AND d.is_deleted = 0
        {where}
        GROUP BY d.id, d.dept_name
        ORDER BY avg_score ASC
        """,
        *args,
    )
    dept_stats = [dict(r) for r in dept_rows]

    # 质控类型统计
    type_rows = await db.fetch(
        f"""
        SELECT
            qc_type,
            COUNT(*) as count,
            ROUND(AVG(rqt.score), 1) as avg_score
        FROM t_quota_rec_qc rqt
        {where}
        GROUP BY rqt.qc_type
        ORDER BY count DESC
        """,
        *args,
    )
    type_stats = [dict(r) for r in type_rows]

    return {
        "overall": {
            "total": int(overall.get("total") or 0),
            "avg_score": float(overall.get("avg_score") or 0),
            "avg_diag": float(overall.get("avg_diag") or 0),
            "avg_treat": float(overall.get("avg_treat") or 0),
            "avg_time": float(overall.get("avg_time") or 0),
            "avg_logic": float(overall.get("avg_logic") or 0),
            "excellent": int(overall.get("excellent") or 0),
            "qualified": int(overall.get("qualified") or 0),
            "need_fix": int(overall.get("need_fix") or 0),
            "total_defects": int(overall.get("total_defects") or 0),
        },
        "dept_stats": dept_stats,
        "type_stats": type_stats,
    }


async def list_cases(
    page: int = 1,
    page_size: int = 20,
    dept_id: Optional[int] = None,
    qc_type: Optional[str] = None,
    status: Optional[str] = None,
    sort_field: str = "qc_date",
    sort_order: str = "DESC",
) -> dict[str, Any]:
    """内涵质控病例分页列表。

    P0-D：patient_name 改为密文存储后不支持明文模糊检索，keyword 参数已移除
    （前端姓名搜索框同步下线）；列表出口统一经 mask_patient_name 脱敏。
    """
    where = "WHERE rqt.is_deleted = 0"
    args: list[Any] = []
    idx = 1

    if dept_id is not None:
        where += f" AND rqt.department_id = ${idx}"
        args.append(dept_id)
        idx += 1
    if qc_type is not None:
        where += f" AND rqt.qc_type = ${idx}"
        args.append(qc_type)
        idx += 1
    if status is not None:
        where += f" AND rqt.status = ${idx}"
        args.append(status)
        idx += 1

    # 总数
    # QUOTA-012：计数不 JOIN、明细原为 INNER JOIN `public`.`department` → 科室被软删（或历史悬空 ID）的
    # 记录算进 total 却永远不出现在 items 里，表现为"共 23 条、逐页翻完只有 20 条"。
    # 改为两侧同一口径：明细用 LEFT JOIN（科室名留空但记录可见），计数保持不 JOIN。
    # 写侧同时补上科室存在性校验，杜绝新悬空行。
    count_row = await db.fetch(
        f"SELECT COUNT(*) as c FROM t_quota_rec_qc rqt {where}",
        *args,
    )
    total = int(count_row[0]["c"]) if count_row else 0

    # 排序
    valid_sort_fields = {"qc_date", "score", "diagnosis_logic", "treatment_rationality", "record_timeliness", "logic_consistency"}
    if sort_field not in valid_sort_fields:
        sort_field = "qc_date"
    sort_dir = "ASC" if sort_order.upper() == "ASC" else "DESC"

    # 列表
    offset = (page - 1) * page_size
    rows = await db.fetch(
        f"""
        SELECT
            rqt.id,
            rqt.patient_name,
            d.dept_name,
            rqt.record_type,
            rqt.qc_type,
            rqt.score,
            rqt.diagnosis_logic,
            rqt.treatment_rationality,
            rqt.record_timeliness,
            rqt.logic_consistency,
            rqt.defect_count,
            rqt.defects,
            su.real_name as qc_person,
            rqt.qc_date,
            rqt.status
        FROM t_quota_rec_qc rqt
        # 与列表同口径（QUOTA-012）：LEFT JOIN，科室缺失时 dept_name 为空但仍计入明细，
        # 否则 total 与逐页条数对不上。
        LEFT JOIN `public`.`department` d ON d.id = rqt.department_id AND d.is_deleted = 0
        LEFT JOIN `public`.`sys_user` su ON su.id = rqt.qc_person_id AND su.is_deleted = 0
        {where}
        ORDER BY rqt.`{sort_field}` {sort_dir}
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args,
        page_size,
        offset,
    )
    data = [dict(r) for r in rows]
    # P0-D：读出口统一脱敏，不暴露明文姓名
    for item in data:
        item["patient_name"] = mask_patient_name(item.get("patient_name"))

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "data": data,
    }


async def create_case(
    department_id: int,
    patient_name: str,
    record_type: str,
    qc_type: str,
    score: float,
    diagnosis_logic: float,
    treatment_rationality: float,
    record_timeliness: float,
    logic_consistency: float,
    defect_count: int = 0,
    defects: Optional[str] = None,
    qc_person_id: Optional[int] = None,
    qc_date: str = "",
    created_by: int = 0,
    org_id: Optional[int] = None,
) -> dict[str, Any]:
    """创建内涵质控任务记录（P0-D：姓名加密落库；P3：写入机构归属 org_id）。"""
    await _ensure_department_exists(department_id)
    status = _status_from_score(score)
    name_enc = encrypt_patient_name(patient_name)

    new_id = await db.insert(
        """
        INSERT INTO t_quota_rec_qc (
            department_id, patient_name, record_type, qc_type,
            score, diagnosis_logic, treatment_rationality,
            record_timeliness, logic_consistency,
            defect_count, defects, qc_person_id, qc_date, status, created_by, org_id
        ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
        """,
        department_id, name_enc, record_type, qc_type,
        score, diagnosis_logic, treatment_rationality,
        record_timeliness, logic_consistency,
        defect_count, defects, qc_person_id, qc_date, status, created_by, org_id,
    )
    rows = await db.fetch(
        "SELECT * FROM t_quota_rec_qc WHERE id = $1 AND is_deleted = 0", new_id
    )
    if not rows:
        return {}
    result = dict(rows[0])
    # P0-D：返回前脱敏，不回吐密文
    result["patient_name"] = mask_patient_name(result.get("patient_name"))
    return result


async def update_case(
    case_id: int,
    department_id: Optional[int] = None,
    patient_name: Optional[str] = None,
    record_type: Optional[str] = None,
    qc_type: Optional[str] = None,
    score: Optional[float] = None,
    diagnosis_logic: Optional[float] = None,
    treatment_rationality: Optional[float] = None,
    record_timeliness: Optional[float] = None,
    logic_consistency: Optional[float] = None,
    defect_count: Optional[int] = None,
    defects: Optional[str] = None,
    qc_person_id: Optional[int] = None,
    qc_date: Optional[str] = None,
    updated_by: int = 0,
) -> dict[str, Any]:
    """更新内涵质控任务记录。"""
    # 先获取现有记录
    existing = await db.fetch(
        "SELECT * FROM t_quota_rec_qc WHERE id = $1 AND is_deleted = 0",
        case_id,
    )
    if not existing:
        return {}
    existing = existing[0]

    # 构建更新字段
    updates: list[tuple[str, Any]] = []
    args: list[Any] = []
    idx = 1

    if department_id is not None:
        await _ensure_department_exists(department_id)
        updates.append(f"department_id = ${idx}")
        args.append(department_id)
        idx += 1
    if patient_name is not None:
        # P0-D：姓名更新走加密通道
        updates.append(f"patient_name = ${idx}")
        args.append(encrypt_patient_name(patient_name))
        idx += 1
    if record_type is not None:
        updates.append(f"record_type = ${idx}")
        args.append(record_type)
        idx += 1
    if qc_type is not None:
        updates.append(f"qc_type = ${idx}")
        args.append(qc_type)
        idx += 1
    if score is not None:
        updates.append(f"score = ${idx}")
        args.append(score)
        idx += 1
        updates.append(f"status = ${idx}")
        args.append(_status_from_score(score))
        idx += 1
    if diagnosis_logic is not None:
        updates.append(f"diagnosis_logic = ${idx}")
        args.append(diagnosis_logic)
        idx += 1
    if treatment_rationality is not None:
        updates.append(f"treatment_rationality = ${idx}")
        args.append(treatment_rationality)
        idx += 1
    if record_timeliness is not None:
        updates.append(f"record_timeliness = ${idx}")
        args.append(record_timeliness)
        idx += 1
    if logic_consistency is not None:
        updates.append(f"logic_consistency = ${idx}")
        args.append(logic_consistency)
        idx += 1
    if defect_count is not None:
        updates.append(f"defect_count = ${idx}")
        args.append(defect_count)
        idx += 1
    if defects is not None:
        updates.append(f"defects = ${idx}")
        args.append(defects)
        idx += 1
    if qc_person_id is not None:
        updates.append(f"qc_person_id = ${idx}")
        args.append(qc_person_id)
        idx += 1
    if qc_date is not None:
        updates.append(f"qc_date = ${idx}")
        args.append(qc_date)
        idx += 1

    updates.append(f"updated_by = ${idx}")
    args.append(updated_by)
    idx += 1

    if not updates:
        result = dict(existing)
        # P0-D：返回前脱敏，不回吐密文
        result["patient_name"] = mask_patient_name(result.get("patient_name"))
        return result

    sql = f"""
        UPDATE t_quota_rec_qc
        SET {', '.join(updates)}
        WHERE id = ${idx} AND is_deleted = 0
        """
    args.append(case_id)

    await db.execute(sql, *args)
    row = await db.fetch(
        "SELECT * FROM t_quota_rec_qc WHERE id = $1 AND is_deleted = 0", case_id
    )
    if not row:
        return {}
    result = dict(row[0])
    # P0-D：返回前脱敏，不回吐密文
    result["patient_name"] = mask_patient_name(result.get("patient_name"))
    return result


async def delete_case(case_id: int) -> bool:
    """软删除内涵质控任务记录。"""
    result = await db.execute(
        "UPDATE t_quota_rec_qc SET is_deleted = 1, updated_at = NOW() WHERE id = $1 AND is_deleted = 0",
        case_id,
    )
    return result != "UPDATE 0"
