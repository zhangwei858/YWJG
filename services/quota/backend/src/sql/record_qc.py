"""病历内涵质控原生 SQL（S7 重收敛：自 services/record_qc_service.py 搬入）。

- 跨域表在 SQL 中显式写 `` `库名`.`表名` ``（MySQL 无 search_path）。
- 参数一律 $n 编号占位符（由 ywjg_common.sqlbind 渲染为 MySQL 字面量）；
  动态条件经本模块 builder 函数拼接静态片段并参数化，排序字段走服务层白名单。
- P0-D：patient_name 以 AES 密文落库（加密在服务层完成），读出口统一由服务层
  经 mask_patient_name 脱敏。
"""
from __future__ import annotations

from typing import Any, Optional


def department_exists_sql() -> str:
    """科室存在性校验（QUOTA-012：写侧校验，杜绝悬空记录）。"""
    return (
        "SELECT EXISTS(SELECT 1 FROM `public`.`department` WHERE id = $1 AND is_deleted = 0)"
    )


def filter_where(
    dept_id: Optional[int],
    qc_type: Optional[str],
    status: Optional[str],
) -> tuple[str, list[Any], int]:
    """统计/列表共用过滤片段：返回 (where, args, 下一个可用占位符编号)。"""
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
    return where, args, idx


def stats_overall_sql(where: str) -> str:
    """总体统计（均分/分项均分/状态分布/缺陷合计）。"""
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
    """科室统计（均分升序）。

    科室分组按 dept 归组，未挂到有效科室的记录无法归组，这里保持 INNER JOIN：
    "各科室之和 ≤ overall.total" 是预期差值，差额即悬空/软删科室的记录（QUOTA-012 核查结论）。
    """
    return f"""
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
    """病例总数（与列表同条件；QUOTA-012：计数不 JOIN，两侧口径一致）。"""
    return f"SELECT COUNT(*) as c FROM t_quota_rec_qc rqt {where}"


def list_sql(where: str, idx: int, sort_field: str, sort_dir: str) -> str:
    """病例分页列表（排序字段经服务层白名单校验后传入）。

    与列表同口径（QUOTA-012）：LEFT JOIN，科室缺失时 dept_name 为空但仍计入明细，
    否则 total 与逐页条数对不上。
    """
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
        # 与列表同口径（QUOTA-012）：LEFT JOIN，科室缺失时 dept_name 为空但仍计入明细，
        # 否则 total 与逐页条数对不上。
        LEFT JOIN `public`.`department` d ON d.id = rqt.department_id AND d.is_deleted = 0
        LEFT JOIN `public`.`sys_user` su ON su.id = rqt.qc_person_id AND su.is_deleted = 0
        {where}
        ORDER BY rqt.`{sort_field}` {sort_dir}
        LIMIT ${idx} OFFSET ${idx + 1}
        """


def insert_sql() -> str:
    """创建内涵质控任务记录（P0-D：姓名密文由服务层加密后传入；P3：写入机构归属 org_id）。"""
    return """
        INSERT INTO t_quota_rec_qc (
            department_id, patient_name, record_type, qc_type,
            score, diagnosis_logic, treatment_rationality,
            record_timeliness, logic_consistency,
            defect_count, defects, qc_person_id, qc_date, status, created_by, org_id
        ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
        """


def select_by_id_sql() -> str:
    """按 id 取单条记录（新建回读/更新前置查询/更新回读共用）。"""
    return "SELECT * FROM t_quota_rec_qc WHERE id = $1 AND is_deleted = 0"


def update_sets(
    *,
    department_id: Optional[int] = None,
    patient_name_enc: Optional[str] = None,
    record_type: Optional[str] = None,
    qc_type: Optional[str] = None,
    score: Optional[float] = None,
    status: Optional[str] = None,
    diagnosis_logic: Optional[float] = None,
    treatment_rationality: Optional[float] = None,
    record_timeliness: Optional[float] = None,
    logic_consistency: Optional[float] = None,
    defect_count: Optional[int] = None,
    defects: Optional[str] = None,
    qc_person_id: Optional[int] = None,
    qc_date: Optional[str] = None,
    updated_by: int = 0,
) -> tuple[list[str], list[Any], int]:
    """逐字段 SET 片段 + 参数：返回 (set 片段列表, args, WHERE id 占位符编号)。

    字段判定与原服务层逐字段 if 完全一致（is not None 才更新）；score 非 None 时
    必定同时追加 status（状态随评分重算，由服务层传入）。加密姓名（P0-D）由服务层
    加密后经 patient_name_enc 传入，明文不进本模块。
    """
    updates: list[str] = []
    args: list[Any] = []
    idx = 1

    if department_id is not None:
        updates.append(f"department_id = ${idx}")
        args.append(department_id)
        idx += 1
    if patient_name_enc is not None:
        # P0-D：姓名更新走加密通道
        updates.append(f"patient_name = ${idx}")
        args.append(patient_name_enc)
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
        args.append(status)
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
    return updates, args, idx


def update_sql(set_clause: str, idx: int) -> str:
    """按服务层拼好的 SET 片段更新记录（$idx= WHERE id 占位符）。

    SET 片段由服务层逐字段组装（加密姓名/评分重算状态等业务逻辑留在服务层），
    本函数只负责 UPDATE 语句骨架与 WHERE 口径。
    """
    return f"""
        UPDATE t_quota_rec_qc
        SET {set_clause}
        WHERE id = ${idx} AND is_deleted = 0
        """


def soft_delete_sql() -> str:
    """软删除内涵质控任务记录。"""
    return "UPDATE t_quota_rec_qc SET is_deleted = 1, updated_at = NOW() WHERE id = $1 AND is_deleted = 0"
