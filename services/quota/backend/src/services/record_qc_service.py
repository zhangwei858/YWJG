"""病历内涵质控服务。

融合 hospital-quality-platform 的 record_qc 模块。
复用现有 department、sys_user 等基础表，新增 t_quota_rec_qc 表。
P0-D：patient_name 以 AES 密文落库，读出口统一经 mask_patient_name 脱敏。
S7 SQL 收敛：全部语句/动态条件 builder 见 sql/record_qc.py（服务层不再内联 SQL）。
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from ..core.exceptions import ValidationError
from ..database import db
from ..sql import record_qc as rec_qc_sql
from ..utils.patient_privacy import encrypt_patient_name, mask_patient_name

logger = logging.getLogger(__name__)

# QUOTA-012：写侧科室存在性校验。`t_quota_rec_qc.department_id` 上没有外键，而列表/科室统计的
# 口径是 `JOIN `public`.`department` … AND is_deleted = 0`，不校验就会写出"接口返回成功、列表永远查不到"
# 的悬空记录（total 与明细同时错位）。


async def _ensure_department_exists(department_id: int) -> None:
    if not await db.fetchval(rec_qc_sql.department_exists_sql(), department_id):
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
    where, args, _ = rec_qc_sql.filter_where(dept_id, qc_type, status)

    # 总体统计
    overall_row = await db.fetch(
        rec_qc_sql.stats_overall_sql(where),
        *args,
    )
    overall = overall_row[0] if overall_row else {}

    # 科室统计
    dept_rows = await db.fetch(
        rec_qc_sql.stats_dept_sql(where),
        *args,
    )
    dept_stats = [dict(r) for r in dept_rows]

    # 质控类型统计
    type_rows = await db.fetch(
        rec_qc_sql.stats_type_sql(where),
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
    where, args, idx = rec_qc_sql.filter_where(dept_id, qc_type, status)

    # 总数
    # QUOTA-012：计数不 JOIN、明细原为 INNER JOIN `public`.`department` → 科室被软删（或历史悬空 ID）的
    # 记录算进 total 却永远不出现在 items 里，表现为"共 23 条、逐页翻完只有 20 条"。
    # 改为两侧同一口径：明细用 LEFT JOIN（科室名留空但记录可见），计数保持不 JOIN。
    # 写侧同时补上科室存在性校验，杜绝新悬空行。
    count_row = await db.fetch(
        rec_qc_sql.count_sql(where),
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
        rec_qc_sql.list_sql(where, idx, sort_field, sort_dir),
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
        rec_qc_sql.insert_sql(),
        department_id, name_enc, record_type, qc_type,
        score, diagnosis_logic, treatment_rationality,
        record_timeliness, logic_consistency,
        defect_count, defects, qc_person_id, qc_date, status, created_by, org_id,
    )
    rows = await db.fetch(
        rec_qc_sql.select_by_id_sql(), new_id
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
        rec_qc_sql.select_by_id_sql(),
        case_id,
    )
    if not existing:
        return {}
    existing = existing[0]

    # 构建更新字段（SET 片段拼装见 sql/record_qc.update_sets；
    # 加密姓名与评分重算状态等业务口径在服务层完成后传入）
    if department_id is not None:
        await _ensure_department_exists(department_id)
    updates, args, idx = rec_qc_sql.update_sets(
        department_id=department_id,
        patient_name_enc=encrypt_patient_name(patient_name) if patient_name is not None else None,
        record_type=record_type,
        qc_type=qc_type,
        score=score,
        status=_status_from_score(score) if score is not None else None,
        diagnosis_logic=diagnosis_logic,
        treatment_rationality=treatment_rationality,
        record_timeliness=record_timeliness,
        logic_consistency=logic_consistency,
        defect_count=defect_count,
        defects=defects,
        qc_person_id=qc_person_id,
        qc_date=qc_date,
        updated_by=updated_by,
    )

    sql = rec_qc_sql.update_sql(", ".join(updates), idx)
    args.append(case_id)

    await db.execute(sql, *args)
    row = await db.fetch(
        rec_qc_sql.select_by_id_sql(), case_id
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
        rec_qc_sql.soft_delete_sql(),
        case_id,
    )
    return result != "UPDATE 0"
