"""病案首页质控原生 SQL（S7 收敛：自 services/homepage_qc_service.py 搬入）。

说明：
- t_quota_home_qc.patient_name 为加密存储（P0-D），关键词仅对病案号
  （record_id 明文）生效；查询出口统一由 service 层经 mask_patient_name 脱敏。
- 排序字段由 service 层白名单校验后传入（防注入）。
"""
from __future__ import annotations

from typing import Any, Optional


def filter_where(
    dept_id: Optional[int],
    qc_type: Optional[str] = None,
    status: Optional[str] = None,
    keyword: Optional[str] = None,
) -> tuple[str, list[Any]]:
    """列表/统计共用过滤片段（参数化防注入，编号随实参个数递增）。

    返回 (where, args)。
    """
    where = "WHERE hq.is_deleted = 0"
    args: list[Any] = []
    idx = 1

    if dept_id is not None:
        where += f" AND hq.department_id = ${idx}"
        args.append(dept_id)
        idx += 1
    if qc_type:
        where += f" AND hq.qc_type = ${idx}"
        args.append(qc_type)
        idx += 1
    if status:
        where += f" AND hq.status = ${idx}"
        args.append(status)
        idx += 1
    if keyword:
        # P0-D：patient_name 已加密存储，关键词仅对病案号（record_id 明文）生效；
        # 姓名模糊检索需确定性检索列，本期不做（前端占位提示已同步调整）
        where += f" AND hq.record_id LIKE ${idx}"
        args.append(f"%{keyword}%")
        idx += 1
    return where, args


def stats_overall_sql(where: str) -> str:
    """总体统计（总数/均分/甲乙丙级分布/缺陷合计）。"""
    return f"""
        SELECT
            COUNT(*) as total,
            ROUND(AVG(hq.score), 1) as avg_score,
            SUM(CASE WHEN hq.status = '甲级' THEN 1 ELSE 0 END) as grade_a,
            SUM(CASE WHEN hq.status = '乙级' THEN 1 ELSE 0 END) as grade_b,
            SUM(CASE WHEN hq.status = '丙级' THEN 1 ELSE 0 END) as grade_c,
            SUM(hq.defect_count) as total_defects
        FROM t_quota_home_qc hq
        {where}
        """


def stats_dept_sql(where: str) -> str:
    """科室统计（均分升序）。"""
    return f"""
        SELECT
            d.id as dept_id,
            d.dept_name,
            COUNT(*) as total,
            ROUND(AVG(hq.score), 1) as avg_score,
            SUM(CASE WHEN hq.status = '甲级' THEN 1 ELSE 0 END) as grade_a,
            SUM(hq.defect_count) as defects
        FROM t_quota_home_qc hq
        JOIN `public`.`department` d ON d.id = hq.department_id AND d.is_deleted = 0
        {where}
        GROUP BY d.id, d.dept_name
        ORDER BY avg_score ASC
        """


def stats_type_sql(where: str) -> str:
    """质控类型统计。"""
    return f"""
        SELECT
            hq.qc_type,
            COUNT(*) as count,
            ROUND(AVG(hq.score), 1) as avg_score,
            SUM(hq.defect_count) as defects
        FROM t_quota_home_qc hq
        {where}
        GROUP BY hq.qc_type
        ORDER BY count DESC
        """


def count_sql(where: str) -> str:
    """病例总数（与列表同条件）。"""
    return f"SELECT COUNT(*) as c FROM t_quota_home_qc hq {where}"


def list_sql(where: str, sort_field: str, sort_dir: str, idx: int) -> str:
    """病例分页列表（排序字段经 service 白名单校验后传入）。"""
    return f"""
        SELECT
            hq.id,
            hq.patient_name,
            hq.record_id,
            d.dept_name,
            hq.qc_type,
            hq.score,
            hq.status,
            hq.defect_count,
            hq.defects,
            su.real_name as checker,
            hq.check_date
        FROM t_quota_home_qc hq
        JOIN `public`.`department` d ON d.id = hq.department_id AND d.is_deleted = 0
        LEFT JOIN `public`.`sys_user` su ON su.id = hq.checker_id AND su.is_deleted = 0
        {where}
        ORDER BY hq.`{sort_field}` {sort_dir}
        LIMIT ${idx} OFFSET ${idx + 1}
        """
