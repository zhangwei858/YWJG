"""病历内涵质控服务。

融合 hospital-quality-platform 的 record_qc 模块。
复用现有 department、sys_user 等基础表，新增 record_qc_tasks 表。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..database import db

logger = logging.getLogger(__name__)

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
            ROUND(AVG(rqt.score)::numeric, 1) as avg_score,
            ROUND(AVG(rqt.diagnosis_logic)::numeric, 1) as avg_diag,
            ROUND(AVG(rqt.treatment_rationality)::numeric, 1) as avg_treat,
            ROUND(AVG(rqt.record_timeliness)::numeric, 1) as avg_time,
            ROUND(AVG(rqt.logic_consistency)::numeric, 1) as avg_logic,
            SUM(CASE WHEN rqt.status = '优秀' THEN 1 ELSE 0 END) as excellent,
            SUM(CASE WHEN rqt.status = '合格' THEN 1 ELSE 0 END) as qualified,
            SUM(CASE WHEN rqt.status = '需整改' THEN 1 ELSE 0 END) as need_fix,
            SUM(rqt.defect_count) as total_defects
        FROM record_qc_tasks rqt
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
            ROUND(AVG(rqt.score)::numeric, 1) as avg_score,
            SUM(CASE WHEN rqt.status = '需整改' THEN 1 ELSE 0 END) as need_fix
        FROM record_qc_tasks rqt
        JOIN department d ON d.id = rqt.department_id AND d.is_deleted = 0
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
            ROUND(AVG(rqt.score)::numeric, 1) as avg_score
        FROM record_qc_tasks rqt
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
    keyword: Optional[str] = None,
    sort_field: str = "qc_date",
    sort_order: str = "DESC",
) -> dict[str, Any]:
    """内涵质控病例分页列表。"""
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
    if keyword:
        where += f" AND rqt.patient_name ILIKE ${idx}"
        args.append(f"%{keyword}%")
        idx += 1

    # 总数
    count_row = await db.fetch(
        f"SELECT COUNT(*) as c FROM record_qc_tasks rqt {where}",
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
        FROM record_qc_tasks rqt
        JOIN department d ON d.id = rqt.department_id AND d.is_deleted = 0
        LEFT JOIN sys_user su ON su.id = rqt.qc_person_id AND su.is_deleted = 0
        {where}
        ORDER BY rqt."{sort_field}" {sort_dir}
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *args,
        page_size,
        offset,
    )
    data = [dict(r) for r in rows]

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
) -> dict[str, Any]:
    """创建内涵质控任务记录。"""
    status = _status_from_score(score)

    row = await db.fetch(
        """
        INSERT INTO record_qc_tasks (
            department_id, patient_name, record_type, qc_type,
            score, diagnosis_logic, treatment_rationality,
            record_timeliness, logic_consistency,
            defect_count, defects, qc_person_id, qc_date, status, created_by
        ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15)
        RETURNING id, department_id, patient_name, record_type, qc_type,
                  score, diagnosis_logic, treatment_rationality,
                  record_timeliness, logic_consistency,
                  defect_count, defects, qc_person_id, qc_date, status, created_at
        """,
        department_id, patient_name, record_type, qc_type,
        score, diagnosis_logic, treatment_rationality,
        record_timeliness, logic_consistency,
        defect_count, defects, qc_person_id, qc_date, status, created_by,
    )
    return dict(row[0]) if row else {}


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
        "SELECT * FROM record_qc_tasks WHERE id = $1 AND is_deleted = 0",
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
        updates.append(f"department_id = ${idx}")
        args.append(department_id)
        idx += 1
    if patient_name is not None:
        updates.append(f"patient_name = ${idx}")
        args.append(patient_name)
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
        return dict(existing)

    sql = f"""
        UPDATE record_qc_tasks
        SET {', '.join(updates)}
        WHERE id = ${idx} AND is_deleted = 0
        RETURNING id, department_id, patient_name, record_type, qc_type,
                  score, diagnosis_logic, treatment_rationality,
                  record_timeliness, logic_consistency,
                  defect_count, defects, qc_person_id, qc_date, status, updated_at
        """
    args.append(case_id)

    row = await db.fetch(sql, *args)
    return dict(row[0]) if row else {}


async def delete_case(case_id: int) -> bool:
    """软删除内涵质控任务记录。"""
    result = await db.fetch(
        "UPDATE record_qc_tasks SET is_deleted = 1, updated_at = NOW() WHERE id = $1 AND is_deleted = 0 RETURNING id",
        case_id,
    )
    return bool(result)
