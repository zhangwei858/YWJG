"""Dashboard 服务：工作台概览、待办事项、预警通知、快捷入口、全局搜索。

设计稿第5轮 §三 Dashboard API + §五 全局搜索。
所有 SQL 走原生参数化查询，禁止 ORM。
支持多机构隔离：通过 org_id 参数过滤当前机构数据。
"""
from __future__ import annotations

import logging
from typing import Any

from ..database import db
from ..schemas.dashboard import (
    AlertQuery,
    DashboardOverviewQuery,
    GlobalSearchQuery,
    PendingTaskQuery,
)

logger = logging.getLogger(__name__)

# 快捷入口配置（按角色定制）
QUICK_ACTIONS_BY_ROLE: dict[str, list[dict]] = {
    "admin": [
        {"code": "new_physician", "title": "新建医师", "path": "/physicians", "icon": "User", "color": "#1A73E8"},
        {"code": "credential_approve", "title": "资质审批", "path": "/credentials/approval", "icon": "DocumentChecked", "color": "#00A870"},
        {"code": "new_supervision", "title": "发起督导", "path": "/supervisions", "icon": "View", "color": "#FAAD14"},
        {"code": "report_incident", "title": "上报不良事件", "path": "/incidents", "icon": "Warning", "color": "#FF4D4F"},
        {"code": "new_consultation", "title": "发起会诊", "path": "/consultations/apply", "icon": "ChatDotRound", "color": "#722ED1"},
        {"code": "new_notice", "title": "发布通知", "path": "/notices", "icon": "Bell", "color": "#13C2C2"},
    ],
    "med_admin": [
        {"code": "credential_approve", "title": "资质审批", "path": "/credentials/approval", "icon": "DocumentChecked", "color": "#00A870"},
        {"code": "new_supervision", "title": "发起督导", "path": "/supervisions", "icon": "View", "color": "#FAAD14"},
        {"code": "report_incident", "title": "上报不良事件", "path": "/incidents", "icon": "Warning", "color": "#FF4D4F"},
        {"code": "new_notice", "title": "发布通知", "path": "/notices", "icon": "Bell", "color": "#13C2C2"},
    ],
    "physician": [
        {"code": "credential_apply", "title": "资质申请", "path": "/credentials/apply", "icon": "DocumentChecked", "color": "#1A73E8"},
        {"code": "new_consultation", "title": "发起会诊", "path": "/consultations/apply", "icon": "ChatDotRound", "color": "#722ED1"},
        {"code": "surgery_report", "title": "手术报告", "path": "/surgery-reports/apply", "icon": "FirstAidKit", "color": "#FF4D4F"},
        {"code": "my_schedule", "title": "我的排班", "path": "/schedules", "icon": "Calendar", "color": "#13C2C2"},
    ],
}

# 默认快捷入口（未在角色映射中的用户）
DEFAULT_QUICK_ACTIONS: list[dict] = [
    {"code": "dashboard", "title": "工作台", "path": "/dashboard", "icon": "Odometer", "color": "#1A73E8"},
    {"code": "my_profile", "title": "我的档案", "path": "/physicians", "icon": "User", "color": "#00A870"},
]


def _org_where(table: str, org_id: int | None, idx: int) -> tuple[str, list[Any]]:
    """构建 org_id 过滤条件。admin 无 org_id 时返回空（不过滤）。"""
    if org_id is None:
        return "", []
    return f" AND ({table}.org_id = ${idx} OR {table}.org_id IS NULL)", [org_id]


async def get_overview(req: DashboardOverviewQuery, user_id: int, role_code: str, dept_id: int | None, org_id: int | None = None) -> dict:
    """工作台概览：统计卡片 + 待办数 + 预警数。"""
    args: list[Any] = []
    idx = 1

    # 待审批资质数（含 org_id 过滤）
    owhere, oargs = _org_where("c", org_id, idx)
    args.extend(oargs)
    idx += len(oargs)
    # CM-004: t_admin_credential 无 dept_id 列，科室口径经医师表落实
    dept_cond = ""
    if req.dept_id:
        dept_cond = f"""
          AND EXISTS (
            SELECT 1 FROM `admin`.t_admin_physician dp
            WHERE dp.id = c.physician_id AND dp.dept_id = ${idx} AND dp.is_deleted = 0
          )
        """
        args.append(req.dept_id)
        idx += 1
    pending_approvals = await db.fetchval(
        f"SELECT COUNT(*) FROM `admin`.t_admin_credential c WHERE c.status = 0 AND c.is_deleted = 0{owhere}{dept_cond}",
        *args,
    )

    # 即将过期资质数（30天内）
    expiring_soon = await db.fetchval(
        f"""
        SELECT COUNT(*) FROM `admin`.t_admin_credential
        WHERE status = 1 AND is_deleted = 0
          AND expiry_date IS NOT NULL
          AND expiry_date BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL 30 DAY
          {owhere.replace('c.', '')}
        """,
        *oargs,
    )

    # 待整改督导记录
    swhere, sargs = _org_where("sr", org_id, 1)
    pending_rectification = await db.fetchval(
        f"SELECT COUNT(*) FROM `admin`.t_admin_superv_rec sr WHERE sr.status = 2 AND sr.is_deleted = 0{swhere}",
        *sargs,
    )

    # 待处理不良事件
    iwhere, iargs = _org_where("ir", org_id, 1)
    pending_incidents = await db.fetchval(
        f"SELECT COUNT(*) FROM `admin`.t_admin_incident ir WHERE ir.status IN (0, 1) AND ir.is_deleted = 0{iwhere}",
        *iargs,
    )

    # 在职医师数
    pwhere, pargs = _org_where("p", org_id, 1)
    active_physicians = await db.fetchval(
        f"SELECT COUNT(*) FROM `admin`.t_admin_physician p WHERE p.status = 1 AND p.is_deleted = 0{pwhere}",
        *pargs,
    )

    # 本月新增不良事件数
    monthly_incidents = await db.fetchval(
        f"""
        SELECT COUNT(*) FROM `admin`.t_admin_incident ir
        WHERE ir.is_deleted = 0
          AND CAST(DATE_FORMAT(ir.created_at, '%Y-%m-01') AS DATE) = CAST(DATE_FORMAT(CURRENT_DATE, '%Y-%m-01') AS DATE)
          {iwhere}
        """,
        *iargs,
    )

    # 本月督导检查合格率
    pass_rate_row = await db.fetchrow(
        f"""
        SELECT
            COALESCE(SUM(CASE WHEN result IS NOT NULL THEN 1 ELSE 0 END), 0) AS total,
            COALESCE(SUM(CASE WHEN result = 1 THEN 1 ELSE 0 END), 0) AS passed
        FROM `admin`.t_admin_superv_rec sr
        WHERE sr.is_deleted = 0
          AND CAST(DATE_FORMAT(sr.check_date, '%Y-%m-01') AS DATE) = CAST(DATE_FORMAT(CURRENT_DATE, '%Y-%m-01') AS DATE)
          {swhere}
        """,
        *sargs,
    )
    pass_rate = (
        round(float(pass_rate_row["passed"]) / float(pass_rate_row["total"]) * 100, 2)
        if pass_rate_row and pass_rate_row["total"] > 0 else 0.0
    )

    return {
        "stat_cards": [
            {"code": "pending_approvals", "title": "待审批", "value": pending_approvals or 0, "unit": "件", "color": "#1A73E8"},
            {"code": "expiring_soon", "title": "资质预警", "value": expiring_soon or 0, "unit": "条", "color": "#FAAD14"},
            {"code": "pending_rectification", "title": "督导整改", "value": pending_rectification or 0, "unit": "件", "color": "#FF4D4F"},
            {"code": "pending_incidents", "title": "不良事件", "value": pending_incidents or 0, "unit": "条", "color": "#722ED1"},
        ],
        "kpi": {
            "active_physicians": active_physicians or 0,
            "monthly_incidents": monthly_incidents or 0,
            "supervision_pass_rate": pass_rate,
        },
        "user_info": {
            "user_id": user_id,
            "role_code": role_code,
            "dept_id": dept_id,
            "org_id": org_id,
        },
    }


async def list_pending_tasks(req: PendingTaskQuery, user_id: int, role_code: str, dept_id: int | None, org_id: int | None = None) -> list[dict]:
    """待办事项列表。"""
    limit = req.limit
    tasks: list[dict] = []

    # 资质审批待办（仅管理员和医务专员；CM-018：status 参数落到 SQL 过滤）
    if role_code in ("admin", "med_admin") and (not req.task_type or req.task_type == "approval"):
        owhere, oargs = _org_where("c", org_id, 1)
        final_args = list(oargs) + ([req.status] if req.status is not None else [])
        st_cond = f"c.status = ${len(oargs) + 1}" if req.status is not None else "c.status = 0"
        rows = await db.fetch(
            f"""
            SELECT c.id, c.physician_id, p.name, p.physician_code,
                   ct.type_name AS credential_type_name,
                   c.apply_date, c.status
            FROM `admin`.t_admin_credential c
            LEFT JOIN `admin`.t_admin_physician p ON c.physician_id = p.id
            LEFT JOIN `admin`.t_admin_cred_type ct ON c.credential_type = ct.type_code
            WHERE {st_cond} AND c.is_deleted = 0{owhere}
            ORDER BY c.apply_date ASC
            LIMIT ${len(final_args) + 1}
            """,
            *final_args, limit,
        )
        for r in rows:
            tasks.append({
                "task_type": "approval",
                "task_id": r["id"],
                "title": f"{r['name'] or '未知'} 的 {r['credential_type_name'] or '资质'} 申请待审批",
                "link": "/credentials/approval",
                "created_at": r["apply_date"].isoformat() if r["apply_date"] else None,
                "priority": "high",
            })

    # 督导整改待办（CM-018：status 参数显式传入时覆盖默认"整改中"档位）
    if role_code in ("admin", "med_admin") and (not req.task_type or req.task_type == "supervision"):
        swhere, sargs = _org_where("sr", org_id, 1)
        final_args = list(sargs) + ([req.status] if req.status is not None else [])
        st_cond = f"sr.status = ${len(sargs) + 1}" if req.status is not None else "sr.status = 2"
        rows = await db.fetch(
            f"""
            SELECT sr.id, sr.plan_id, sp.plan_name, p.name,
                   sr.check_date, sr.rectification_deadline,
                   CASE WHEN sr.rectification_deadline IS NOT NULL
                        AND sr.rectification_deadline < CURRENT_DATE THEN 1 ELSE 0 END AS is_overdue
            FROM `admin`.t_admin_superv_rec sr
            LEFT JOIN `admin`.t_admin_superv_plan sp ON sr.plan_id = sp.id
            LEFT JOIN `admin`.t_admin_physician p ON sr.physician_id = p.id
            WHERE {st_cond} AND sr.is_deleted = 0{swhere}
            ORDER BY (sr.rectification_deadline IS NULL), sr.rectification_deadline ASC
            LIMIT ${len(final_args) + 1}
            """,
            *final_args, limit,
        )
        for r in rows:
            tasks.append({
                "task_type": "supervision",
                "task_id": r["id"],
                "title": f"{r['plan_name'] or '督导'} - {r['name'] or ''} 待整改{'(已逾期)' if r['is_overdue'] else ''}",
                "link": "/supervisions",
                "created_at": r["check_date"].isoformat() if r["check_date"] else None,
                "priority": "urgent" if r["is_overdue"] else "warning",
            })

    # 不良事件处理待办（CM-018：status 显式传入时收窄到指定状态）
    if role_code in ("admin", "med_admin") and (not req.task_type or req.task_type == "incident"):
        iwhere, iargs = _org_where("ir", org_id, 1)
        final_args = list(iargs) + ([req.status] if req.status is not None else [])
        st_cond = "ir.status IN (0, 1)" if req.status is None else f"ir.status = ${len(iargs) + 1}"
        rows = await db.fetch(
            f"""
            SELECT id, report_no, incident_type, incident_level, occur_time, created_at
            FROM `admin`.t_admin_incident ir
            WHERE {st_cond} AND ir.is_deleted = 0{iwhere}
            ORDER BY ir.incident_level DESC, ir.created_at ASC
            LIMIT ${len(final_args) + 1}
            """,
            *final_args, limit,
        )
        for r in rows:
            tasks.append({
                "task_type": "incident",
                "task_id": r["id"],
                "title": f"不良事件 {r['report_no']} (等级{r['incident_level']}) 待处理",
                "link": "/incidents",
                "created_at": r["created_at"].isoformat() if r["created_at"] else None,
                "priority": "urgent" if r["incident_level"] >= 3 else "warning",
            })

    # 我的资质申请待办（医师角色；CM-018：status 显式传入时按状态过滤）
    if role_code == "physician" and (not req.task_type or req.task_type == "credential"):
        st_cond = "AND c.status = $2" if req.status is not None else ""
        rows = await db.fetch(
            f"""
            SELECT c.id, ct.type_name, c.apply_date, c.status, c.status AS status_code
            FROM `admin`.t_admin_credential c
            LEFT JOIN `admin`.t_admin_cred_type ct ON c.credential_type = ct.type_code
            WHERE c.created_by = $1 AND c.is_deleted = 0 {st_cond}
            ORDER BY c.apply_date DESC
            LIMIT ${2 + (1 if req.status is not None else 0)}
            """,
            *( [user_id] + ([req.status] if req.status is not None else []) ), limit,
        )
        status_map = {0: "审批中", 1: "已通过", 2: "已拒绝", 3: "已撤销"}
        for r in rows:
            tasks.append({
                "task_type": "credential",
                "task_id": r["id"],
                "title": f"我的 {r['type_name'] or '资质'} 申请 - {status_map.get(r['status_code'], '未知')}",
                "link": "/credentials",
                "created_at": r["apply_date"].isoformat() if r["apply_date"] else None,
                "priority": "info",
            })

    # 按优先级排序
    priority_order = {"urgent": 0, "high": 1, "warning": 2, "info": 3}
    tasks.sort(key=lambda t: (priority_order.get(t["priority"], 99), t.get("created_at") or ""))
    return tasks[:limit]


async def list_alerts(req: AlertQuery, user_id: int, role_code: str, org_id: int | None = None) -> list[dict]:
    """预警通知列表。"""
    limit = req.limit
    alerts: list[dict] = []

    # 资质过期预警（CM-016：severity 过滤下推 SQL，避免 LIMIT 截断后再过滤丢结果）
    if not req.alert_type or req.alert_type == "credential":
        owhere, oargs = _org_where("c", org_id, 1)
        severity_filter = ""
        if req.severity:
            # 过滤条件与下方 SELECT 的 severity 分档表达式保持一致；占位符在 org 参数之后
            oargs.append(req.severity)
            severity_filter = f" AND (CASE WHEN c.expiry_date < CURRENT_DATE THEN 'expired' WHEN c.expiry_date <= CURRENT_DATE + INTERVAL 7 DAY THEN 'urgent' WHEN c.expiry_date <= CURRENT_DATE + INTERVAL 30 DAY THEN 'warning' ELSE 'notice' END) = ${len(oargs)}"
        rows = await db.fetch(
            f"""
            SELECT c.id, c.physician_id, p.name, p.physician_code,
                   ct.type_name AS credential_type_name,
                   d.dept_name,
                   c.expiry_date,
                   CASE
                       WHEN c.expiry_date < CURRENT_DATE THEN 'expired'
                       WHEN c.expiry_date <= CURRENT_DATE + INTERVAL 7 DAY THEN 'urgent'
                       WHEN c.expiry_date <= CURRENT_DATE + INTERVAL 30 DAY THEN 'warning'
                       ELSE 'notice'
                   END AS severity
            FROM `admin`.t_admin_credential c
            LEFT JOIN `admin`.t_admin_physician p ON c.physician_id = p.id
            LEFT JOIN `admin`.t_admin_cred_type ct ON c.credential_type = ct.type_code
            LEFT JOIN department d ON p.dept_id = d.id
            WHERE c.status = 1 AND c.is_deleted = 0
              AND c.expiry_date IS NOT NULL
              AND c.expiry_date <= CURRENT_DATE + INTERVAL 90 DAY{owhere}{severity_filter}
            ORDER BY c.expiry_date ASC
            LIMIT ${len(oargs) + 1}
            """,
            *oargs, limit,
        )
        for r in rows:
            alerts.append({
                "alert_type": "credential",
                "alert_id": r["id"],
                "title": f"{r['name'] or ''} - {r['credential_type_name'] or '资质'} 即将到期",
                "detail": f"到期日: {r['expiry_date'].isoformat() if r['expiry_date'] else '未知'}",
                "severity": r["severity"],
                "dept_name": r["dept_name"] or "",
                "link": "/credentials/expiry",
                "created_at": r["expiry_date"].isoformat() if r["expiry_date"] else None,
            })

    # 督导逾期预警（severity 恒为 urgent；CM-016：其他档位时跳过该来源）
    if (not req.alert_type or req.alert_type == "supervision") and (not req.severity or req.severity == "urgent"):
        swhere, sargs = _org_where("sr", org_id, 1)
        rows = await db.fetch(
            f"""
            SELECT sr.id, sp.plan_name, p.name, d.dept_name,
                   sr.rectification_deadline, sr.check_date
            FROM `admin`.t_admin_superv_rec sr
            LEFT JOIN `admin`.t_admin_superv_plan sp ON sr.plan_id = sp.id
            LEFT JOIN `admin`.t_admin_physician p ON sr.physician_id = p.id
            LEFT JOIN department d ON p.dept_id = d.id
            WHERE sr.status = 2 AND sr.is_deleted = 0
              AND sr.rectification_deadline IS NOT NULL
              AND sr.rectification_deadline < CURRENT_DATE{swhere}
            ORDER BY sr.rectification_deadline ASC
            LIMIT ${len(sargs) + 1}
            """,
            *sargs, limit,
        )
        for r in rows:
            alerts.append({
                "alert_type": "supervision",
                "alert_id": r["id"],
                "title": f"{r['plan_name'] or '督导'} - {r['name'] or ''} 整改逾期",
                "detail": f"截止日: {r['rectification_deadline'].isoformat() if r['rectification_deadline'] else ''}",
                "severity": "urgent",
                "dept_name": r["dept_name"] or "",
                "link": "/supervisions",
                "created_at": r["rectification_deadline"].isoformat() if r["rectification_deadline"] else None,
            })

    # 不良事件等级预警（CM-016：等级分档下推 SQL）
    if not req.alert_type or req.alert_type == "incident":
        if req.severity in ("urgent", "warning", None):
            iwhere, iargs = _org_where("ir", org_id, 1)
            level_filter = ""
            if req.severity:
                # urgent 档为等级>=3，warning 档为等级<3
                iargs.append(1 if req.severity == "urgent" else 0)
                level_filter = f" AND (ir.incident_level >= 3) = ${len(iargs)}"
            rows = await db.fetch(
                f"""
                SELECT ir.id, ir.report_no, ir.incident_type, ir.incident_level,
                       ir.occur_time, ir.created_at, d.dept_name
                FROM `admin`.t_admin_incident ir
                LEFT JOIN department d ON ir.dept_id = d.id
                WHERE ir.status IN (0, 1) AND ir.is_deleted = 0 AND ir.incident_level >= 2{iwhere}{level_filter}
                ORDER BY ir.incident_level DESC, ir.created_at DESC
                LIMIT ${len(iargs) + 1}
                """,
                *iargs, limit,
            )
            for r in rows:
                alerts.append({
                    "alert_type": "incident",
                    "alert_id": r["id"],
                    "title": f"不良事件 {r['report_no']} (等级{r['incident_level']}) 待处理",
                    "detail": f"发生时间: {r['occur_time'].isoformat() if r['occur_time'] else ''}",
                    "severity": "urgent" if r["incident_level"] >= 3 else "warning",
                    "dept_name": r["dept_name"] or "",
                    "link": "/incidents",
                    "created_at": r["created_at"].isoformat() if r["created_at"] else None,
                })

    severity_order = {"expired": 0, "urgent": 1, "warning": 2, "notice": 3}
    alerts.sort(key=lambda a: (severity_order.get(a["severity"], 99), a.get("created_at") or ""))
    return alerts[:limit]


async def get_quick_actions(role_code: str, permissions: list[str]) -> list[dict]:
    """快捷入口配置：按角色返回常用操作。"""
    actions = QUICK_ACTIONS_BY_ROLE.get(role_code, DEFAULT_QUICK_ACTIONS)
    perm_map = {
        "/physicians": "physician:read",
        "/credentials/approval": "credential:approve",
        "/credentials/apply": "credential:apply",
        "/supervisions": "supervision:read",
        "/incidents": "incident:read",
        "/consultations/apply": "consult:apply",
        "/notices": "notice:read",
        "/surgery-reports/apply": "surgery:apply",
        "/schedules": "schedule:read",
    }
    perm_set = set(permissions)
    is_admin = role_code == "admin"
    return [
        a for a in actions
        if is_admin or not perm_map.get(a["path"]) or perm_map.get(a["path"]) in perm_set
    ]


async def global_search(req: GlobalSearchQuery) -> dict:
    """全局搜索：医师/科室/制度文档。"""
    # CM-023: 转义 LIKE 通配符（% _ \），避免 % / _ 被当作通配符放大可见范围
    escaped = req.keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    keyword = f"%{escaped}%"
    limit = req.limit
    results: dict[str, list[dict]] = {
        "physicians": [],
        "departments": [],
        "policies": [],
    }

    # 医师搜索
    if not req.category or req.category in ("physician", "all"):
        rows = await db.fetch(
            """
            SELECT p.id, p.name, p.physician_code,
                   p.title_code, p.status, d.dept_name
            FROM `admin`.t_admin_physician p
            LEFT JOIN department d ON p.dept_id = d.id
            WHERE p.is_deleted = 0
              AND (p.name LIKE $1 OR p.physician_code LIKE $1)
            ORDER BY p.name
            LIMIT $2
            """,
            keyword, limit,
        )
        results["physicians"] = [
            {
                "id": r["id"],
                "name": r["name"],
                "code": r["physician_code"],
                "title": r["title_code"] or "",
                "dept_name": r["dept_name"] or "",
                "status": r["status"],
                "link": f"/physicians",
            }
            for r in rows
        ]

    # 科室搜索
    if not req.category or req.category in ("department", "all"):
        rows = await db.fetch(
            """
            SELECT id, dept_code, dept_name, category, parent_id
            FROM department
            WHERE is_deleted = 0
              AND (dept_name LIKE $1 OR dept_code LIKE $1)
            ORDER BY dept_name
            LIMIT $2
            """,
            keyword, limit,
        )
        results["departments"] = [
            {
                "id": r["id"],
                "dept_code": r["dept_code"],
                "dept_name": r["dept_name"],
                "category": r["category"],
                "link": "/departments",
            }
            for r in rows
        ]

    # 制度文档搜索
    if not req.category or req.category in ("policy", "all"):
        rows = await db.fetch(
            """
            SELECT id, title, doc_code, category, version
            FROM `admin`.t_admin_policy
            WHERE is_deleted = 0 AND is_active = 1
              AND (title LIKE $1 OR doc_code LIKE $1 OR content LIKE $1)
            ORDER BY updated_at DESC
            LIMIT $2
            """,
            keyword, limit,
        )
        results["policies"] = [
            {
                "id": r["id"],
                "title": r["title"],
                "doc_no": r["doc_code"] or "",
                "category": r["category"],
                "version": r["version"],
                "link": "/policies",
            }
            for r in rows
        ]

    total = sum(len(v) for v in results.values())
    return {"keyword": req.keyword, "total": total, "results": results}


async def get_leader_dashboard(org_id: int | None = None) -> dict:
    """院领导驾驶舱：大屏数据聚合。"""
    owhere, oargs = _org_where("p", org_id, 1)

    # 在职医师总数
    total_physicians = await db.fetchval(
        f"SELECT COUNT(*) FROM `admin`.t_admin_physician p WHERE p.status = 1 AND p.is_deleted = 0{owhere}",
        *oargs,
    )

    # 资质合规率
    cwhere, cargs = _org_where("c", org_id, 1)
    credential_row = await db.fetchrow(
        f"""
        SELECT
            COALESCE(SUM(CASE WHEN status = 1 AND is_deleted = 0 THEN 1 ELSE 0 END), 0) AS total_valid,
            COALESCE(SUM(CASE WHEN status = 1 AND is_deleted = 0
                AND expiry_date IS NOT NULL AND expiry_date < CURRENT_DATE THEN 1 ELSE 0 END), 0) AS expired
        FROM `admin`.t_admin_credential c
        WHERE 1=1{cwhere}
        """,
        *cargs,
    )
    if credential_row and credential_row["total_valid"] > 0:
        compliance_rate = round(
            (1 - float(credential_row["expired"]) / float(credential_row["total_valid"])) * 100, 2
        )
    else:
        compliance_rate = 100.0

    # 本月督导检查合格率
    swhere, sargs = _org_where("sr", org_id, 1)
    pass_rate_row = await db.fetchrow(
        f"""
        SELECT
            COALESCE(SUM(CASE WHEN result IS NOT NULL THEN 1 ELSE 0 END), 0) AS total,
            COALESCE(SUM(CASE WHEN result = 1 THEN 1 ELSE 0 END), 0) AS passed
        FROM `admin`.t_admin_superv_rec sr
        WHERE sr.is_deleted = 0
          AND CAST(DATE_FORMAT(sr.check_date, '%Y-%m-01') AS DATE) = CAST(DATE_FORMAT(CURRENT_DATE, '%Y-%m-01') AS DATE){swhere}
        """,
        *sargs,
    )
    supervision_pass_rate = (
        round(float(pass_rate_row["passed"]) / float(pass_rate_row["total"]) * 100, 2)
        if pass_rate_row and pass_rate_row["total"] > 0 else 0.0
    )

    # 资质到期预警分级
    credential_alerts = await db.fetchrow(
        f"""
        SELECT
            COALESCE(SUM(CASE WHEN expiry_date < CURRENT_DATE THEN 1 ELSE 0 END), 0) AS urgent,
            COALESCE(SUM(CASE WHEN expiry_date >= CURRENT_DATE
                AND expiry_date <= CURRENT_DATE + INTERVAL 30 DAY THEN 1 ELSE 0 END), 0) AS warning,
            COALESCE(SUM(CASE WHEN expiry_date > CURRENT_DATE + INTERVAL 30 DAY
                AND expiry_date <= CURRENT_DATE + INTERVAL 90 DAY THEN 1 ELSE 0 END), 0) AS notice
        FROM `admin`.t_admin_credential c
        WHERE c.status = 1 AND c.is_deleted = 0 AND c.expiry_date IS NOT NULL{cwhere}
        """,
        *cargs,
    )

    # 不良事件近6个月趋势
    iwhere, iargs = _org_where("ir", org_id, 1)
    incident_trend = await db.fetch(
        f"""
        SELECT
            CAST(DATE_FORMAT(occur_time, '%Y-%m-01') AS DATE) AS month,
            COUNT(*) AS count,
            COALESCE(SUM(CASE WHEN incident_level >= 3 THEN 1 ELSE 0 END), 0) AS severe_count
        FROM `admin`.t_admin_incident ir
        WHERE ir.is_deleted = 0
          AND occur_time >= CAST(DATE_FORMAT(CURRENT_DATE, '%Y-%m-01') AS DATE) - INTERVAL 5 MONTH{iwhere}
        GROUP BY CAST(DATE_FORMAT(occur_time, '%Y-%m-01') AS DATE)
        ORDER BY month ASC
        """,
        *iargs,
    )

    # 科室质量排名
    dept_ranking = await db.fetch(
        f"""
        SELECT
            d.id AS dept_id,
            d.dept_name,
            SUM(CASE WHEN sr.result IS NOT NULL THEN 1 ELSE 0 END) AS total_checks,
            SUM(CASE WHEN sr.result = 1 THEN 1 ELSE 0 END) AS passed_checks,
            CASE WHEN SUM(CASE WHEN sr.result IS NOT NULL THEN 1 ELSE 0 END) > 0
                 THEN ROUND(
                    SUM(CASE WHEN sr.result = 1 THEN 1 ELSE 0 END)
                    / SUM(CASE WHEN sr.result IS NOT NULL THEN 1 ELSE 0 END) * 100, 2
                 )
                 ELSE 0
            END AS pass_rate
        FROM department d
        LEFT JOIN `admin`.t_admin_superv_rec sr ON sr.dept_id = d.id AND sr.is_deleted = 0{swhere}
        WHERE d.is_deleted = 0 AND d.status = 1{owhere.replace('p.', 'd.')}
        GROUP BY d.id, d.dept_name
        HAVING SUM(CASE WHEN sr.result IS NOT NULL THEN 1 ELSE 0 END) > 0
        ORDER BY pass_rate DESC
        LIMIT 10
        """,
        *oargs,
    )

    # 核心制度执行趋势
    core_system_trend = await db.fetch(
        f"""
        SELECT
            CAST(DATE_FORMAT(check_date, '%Y-%m-01') AS DATE) AS month,
            sp.check_type,
            COUNT(*) AS count
        FROM `admin`.t_admin_superv_rec sr
        LEFT JOIN `admin`.t_admin_superv_plan sp ON sr.plan_id = sp.id
        WHERE sr.is_deleted = 0
          AND sr.check_date >= CAST(DATE_FORMAT(CURRENT_DATE, '%Y-%m-01') AS DATE) - INTERVAL 5 MONTH{swhere}
        GROUP BY CAST(DATE_FORMAT(check_date, '%Y-%m-01') AS DATE), sp.check_type
        ORDER BY month ASC, sp.check_type
        """,
        *sargs,
    )

    check_type_map = {
        "handover": "交接班制度",
        "rounds_tier3": "三级查房",
        "difficult_case": "疑难病例讨论",
        "preop_discussion": "术前讨论",
        "death_discussion": "死亡病例讨论",
    }
    core_trend_dict: dict[str, list[dict]] = {}
    months_set: list[str] = []
    for r in core_system_trend:
        month_str = r["month"].strftime("%Y-%m") if r["month"] else ""
        if month_str not in months_set:
            months_set.append(month_str)
        type_key = r["check_type"] or "other"
        if type_key not in core_trend_dict:
            core_trend_dict[type_key] = []
        core_trend_dict[type_key].append({"month": month_str, "count": r["count"]})

    core_system_data = [
        {
            "check_type": k,
            "check_type_name": check_type_map.get(k, k),
            "points": v,
        }
        for k, v in core_trend_dict.items()
    ]

    return {
        "kpi": {
            "total_physicians": total_physicians or 0,
            "credential_compliance_rate": compliance_rate,
            "supervision_pass_rate": supervision_pass_rate,
        },
        "credential_alerts": {
            "urgent": credential_alerts["urgent"] if credential_alerts else 0,
            "warning": credential_alerts["warning"] if credential_alerts else 0,
            "notice": credential_alerts["notice"] if credential_alerts else 0,
        },
        "incident_trend": [
            {
                "month": r["month"].strftime("%Y-%m") if r["month"] else "",
                "count": r["count"],
                "severe_count": r["severe_count"],
            }
            for r in incident_trend
        ],
        "dept_ranking": [
            {
                "dept_id": r["dept_id"],
                "dept_name": r["dept_name"],
                "total_checks": r["total_checks"],
                "passed_checks": r["passed_checks"],
                "pass_rate": float(r["pass_rate"]),
            }
            for r in dept_ranking
        ],
        "core_system_trend": {
            "months": months_set,
            "series": core_system_data,
        },
    }
