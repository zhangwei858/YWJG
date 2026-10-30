"""病历内涵质控原生 SQL（S7 收敛：自 services/record_qc_service.py 搬入）。

说明：
- t_quota_rec_qc.patient_name 为 AES 密文存储（P0-D），查询出口统一由
  service 层经 mask_patient_name 脱敏，SQL 不做姓名模糊检索。
- 排序字段由 service 层白名单校验后传入（防注入）。
"""
from __future__ import annotations

from typing import Any, Optional


def filter_where(
    dept_id: Optional[int],
    qc_type: Optional[str],
    status: Optional[str],
) -> tuple[str, list[Any]]:
    """列表/统计共用过滤片段（参数化防注入，编号随实参个数递增）。

    返回 (where, args)。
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
    return where, args


def stats_overall_sql(where: str) -> str:
    """总体统计（总数/均分/分项均分/状态分布/缺陷合计）。"""
    return f"""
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
        """


def stats_dept_sql(where: str) -> str:
    """科室统计（均分升序）。"""
    return f"""
        SELECT
            d.id as dept_id,
            d.dept_name,
            COUNT(*) as total,
            ROUND(AVG(rqt.score), 1) as avg_score,
            SUM(CASE WHEN rqt.status = '需整改' THEN 1 ELSE 0 END) as need_fix
        FROM t_quota_rec_qc rqt
        JOIN `public`.`department` d ON d.id = rqt.department_id AND d.is_deleted = 0
        {where}
        GROUP BY d.id, d.dept_name
        ORDER BY avg_score ASC
        """


def stats_type_sql(where: str) -> str:
    """质控类型统计。"""
    return f"""
        SELECT
            qc_type,
            COUNT(*) as count,
            ROUND(AVG(rqt.score), 1) as avg_score
        FROM t_quota_rec_qc rqt
        {where}
        GROUP BY rqt.qc_type
        ORDER BY count DESC
        """


def count_sql(where: str) -> str:
    """病例总数（与列表同条件）。"""
    return f"SELECT COUNT(*) as c FROM t_quota_rec_qc rqt {where}"


def list_sql(where: str, sort_field: str, sort_dir: str, idx: int) -> str:
    """病例分页列表（排序字段经 service 白名单校验后传入）。"""
    return f"""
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
        JOIN `public`.`department` d ON d.id = rqt.department_id AND d.is_deleted = 0
        LEFT JOIN `public`.`sys_user` su ON su.id = rqt.qc_person_id AND su.is_deleted = 0
        {where}
        ORDER BY rqt.`{sort_field}` {sort_dir}
        LIMIT ${idx} OFFSET ${idx + 1}
        """


CASE_INSERT = """
        INSERT INTO t_quota_rec_qc (
            department_id, patient_name, record_type, qc_type,
            score, diagnosis_logic, treatment_rationality,
            record_timeliness, logic_consistency,
            defect_count, defects, qc_person_id, qc_date, status, created_by, org_id
        ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
        """

CASE_GET_BY_ID = "SELECT * FROM t_quota_rec_qc WHERE id = $1 AND is_deleted = 0"


def update_sql(set_clauses: list[str], idx: int) -> str:
    """按传入字段动态更新（SET 片段由 service 按 model_fields_set 组装，
    占位符编号随参数递增；id 条件占位符为 idx）。"""
    return f"""
        UPDATE t_quota_rec_qc
        SET {', '.join(set_clauses)}
        WHERE id = ${idx} AND is_deleted = 0
        """


CASE_SOFT_DELETE = "UPDATE t_quota_rec_qc SET is_deleted = 1, updated_at = NOW() WHERE id = $1 AND is_deleted = 0"
