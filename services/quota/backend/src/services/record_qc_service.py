"""病历内涵质控服务。

融合 hospital-quality-platform 的 record_qc 模块。
复用现有 department、sys_user 等基础表，新增 t_quota_rec_qc 表。
SQL 集中在 sql/record_qc（S7 起），本模块只做编排与加解密/脱敏编排。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..database import db
from ..sql import record_qc as sql
from ..utils.patient_privacy import encrypt_patient_name, mask_patient_name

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
    where, args = sql.filter_where(dept_id, qc_type, status)

    # 总体统计
    overall_row = await db.fetch(
        sql.stats_overall_sql(where),
        *args,
    )
    overall = overall_row[0] if overall_row else {}

    # 科室统计
    dept_rows = await db.fetch(
        sql.stats_dept_sql(where),
        *args,
    )
    dept_stats = [dict(r) for r in dept_rows]

    # 质控类型统计
    type_rows = await db.fetch(
        sql.stats_type_sql(where),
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
    where, args = sql.filter_where(dept_id, qc_type, status)

    # 总数
    count_row = await db.fetch(
        sql.count_sql(where),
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
        sql.list_sql(where, sort_field, sort_dir, idx=len(args) + 1),
        *args,
        page_size,
        offset,
    )
    # P0-D：读出口统一解密+脱敏，不暴露密文/明文姓名
    data = [dict(r) for r in rows]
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
    status = _status_from_score(score)
    name_enc = encrypt_patient_name(patient_name)

    new_id = await db.insert(
        sql.CASE_INSERT,
        department_id, name_enc, record_type, qc_type,
        score, diagnosis_logic, treatment_rationality,
        record_timeliness, logic_consistency,
        defect_count, defects, qc_person_id, qc_date, status, created_by, org_id,
    )
    rows = await db.fetch(sql.CASE_GET_BY_ID, new_id)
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
    existing = await db.fetch(sql.CASE_GET_BY_ID, case_id)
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
        result["patient_name"] = mask_patient_name(result.get("patient_name"))
        return result

    sql_text = sql.update_sql(updates, idx)
    args.append(case_id)

    await db.execute(sql_text, *args)
    row = await db.fetch(sql.CASE_GET_BY_ID, case_id)
    if not row:
        return {}
    result = dict(row[0])
    # P0-D：返回前脱敏，不回吐密文
    result["patient_name"] = mask_patient_name(result.get("patient_name"))
    return result


async def delete_case(case_id: int) -> bool:
    """软删除内涵质控任务记录。"""
    result = await db.execute(
        sql.CASE_SOFT_DELETE,
        case_id,
    )
    return result != "UPDATE 0"
