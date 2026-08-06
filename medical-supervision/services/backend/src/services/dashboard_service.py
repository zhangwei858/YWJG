"""Dashboard 服务：工作台概览、待办事项、预警通知、快捷入口、全局搜索。

设计稿第5轮 §三 Dashboard API + §五 全局搜索。
所有 SQL 走原生参数化查询，禁止 ORM。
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


async def get_overview(req: DashboardOverviewQuery, user_id: int, role_code: str, dept_id: int | None) -> dict:
    """工作台概览：统计卡片 + 待办数 + 预警数。

    聚合查询：
    - 待审批资质数（status=0）
    - 即将过期资质数（30天内）
    - 待整改督导记录数（status=2）
    - 待处理不良事件数（status IN (0,1)）
    """
    dept_filter = "AND c.dept_id = $1" if req.dept_id else ""
    args: list[Any] = []
    idx = 1
    if req.dept_id:
        args.append(req.dept_id)

    # 待审批资质数
    pending_approvals = await db.fetchval(
        f"""
        SELECT COUNT(*) FROM credential c
        WHERE c.status = 0 AND c.is_deleted = 0 {dept_filter}
        """.replace("$1", f"${idx}") if req.dept_id else
        "SELECT COUNT(*) FROM credential WHERE status = 0 AND is_deleted = 0",
        *args,
    )

    # 即将过期资质数（30天内）
    expiring_soon = await db.fetchval(
        f"""
        SELECT COUNT(*) FROM credential
        WHERE status = 1 AND is_deleted = 0
          AND expiry_date IS NOT NULL
          AND expiry_date BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL '30 days'
        """
    )

    # 待整改督导记录
    pending_rectification = await db.fetchval(
        "SELECT COUNT(*) FROM supervision_record WHERE status = 2 AND is_deleted = 0"
    )

    # 待处理不良事件
    pending_incidents = await db.fetchval(
        "SELECT COUNT(*) FROM incident_report WHERE status IN (0, 1) AND is_deleted = 0"
    )

    # 在职医师数
    active_physicians = await db.fetchval(
        "SELECT COUNT(*) FROM physician WHERE status = 1 AND is_deleted = 0"
    )

    # 本月新增不良事件数
    monthly_incidents = await db.fetchval(
        """
        SELECT COUNT(*) FROM incident_report
        WHERE is_deleted = 0
          AND DATE_TRUNC('month', created_at) = DATE_TRUNC('month', CURRENT_DATE)
        """
    )

    # 本月督导检查合格率
    pass_rate_row = await db.fetchrow(
        """
        SELECT
            COUNT(*) FILTER (WHERE result IS NOT NULL) AS total,
            COUNT(*) FILTER (WHERE result = 1) AS passed
        FROM supervision_record
        WHERE is_deleted = 0
          AND DATE_TRUNC('month', check_date) = DATE_TRUNC('month', CURRENT_DATE)
        """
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
        },
    }


async def list_pending_tasks(req: PendingTaskQuery, user_id: int, role_code: str, dept_id: int | None) -> list[dict]:
    """待办事项列表。

    汇总各类待办：
    - approval: 资质审批（admin/med_admin）
    - supervision: 督导整改（admin/med_admin/inspector）
    - incident: 不良事件处理（admin/med_admin）
    - credential: 我的资质申请（physician）
    """
    limit = req.limit
    tasks: list[dict] = []

    # 资质审批待办（仅管理员和医务专员）
    if role_code in ("admin", "med_admin") and (not req.task_type or req.task_type == "approval"):
        rows = await db.fetch(
            """
            SELECT c.id, c.physician_id, p.name, p.physician_code,
                   ct.type_name AS credential_type_name,
                   c.apply_date, c.status
            FROM credential c
            LEFT JOIN physician p ON c.physician_id = p.id
            LEFT JOIN credential_type ct ON c.credential_type = ct.type_code
            WHERE c.status = 0 AND c.is_deleted = 0
            ORDER BY c.apply_date ASC
            LIMIT $1
            """,
            limit,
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

    # 督导整改待办
    if role_code in ("admin", "med_admin") and (not req.task_type or req.task_type == "supervision"):
        rows = await db.fetch(
            """
            SELECT sr.id, sr.plan_id, sp.plan_name, p.name,
                   sr.check_date, sr.rectification_deadline,
                   CASE WHEN sr.rectification_deadline IS NOT NULL
                        AND sr.rectification_deadline < CURRENT_DATE THEN 1 ELSE 0 END AS is_overdue
            FROM supervision_record sr
            LEFT JOIN supervision_plan sp ON sr.plan_id = sp.id
            LEFT JOIN physician p ON sr.physician_id = p.id
            WHERE sr.status = 2 AND sr.is_deleted = 0
            ORDER BY sr.rectification_deadline ASC NULLS LAST
            LIMIT $1
            """,
            limit,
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

    # 不良事件处理待办
    if role_code in ("admin", "med_admin") and (not req.task_type or req.task_type == "incident"):
        rows = await db.fetch(
            """
            SELECT id, report_no, incident_type, incident_level, occur_time, created_at
            FROM incident_report
            WHERE status IN (0, 1) AND is_deleted = 0
            ORDER BY incident_level DESC, created_at ASC
            LIMIT $1
            """,
            limit,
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

    # 我的资质申请待办（医师角色）
    if role_code == "physician" and (not req.task_type or req.task_type == "credential"):
        rows = await db.fetch(
            """
            SELECT c.id, ct.type_name, c.apply_date, c.status, c.status AS status_code
            FROM credential c
            LEFT JOIN credential_type ct ON c.credential_type = ct.type_code
            WHERE c.created_by = $1 AND c.is_deleted = 0
            ORDER BY c.apply_date DESC
            LIMIT $2
            """,
            user_id, limit,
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


async def list_alerts(req: AlertQuery, user_id: int, role_code: str) -> list[dict]:
    """预警通知列表。

    聚合：
    - credential: 资质过期预警（30/60/90天）
    - incident: 不良事件等级预警
    - supervision: 督导逾期预警
    """
    limit = req.limit
    alerts: list[dict] = []

    # 资质过期预警
    if not req.alert_type or req.alert_type == "credential":
        rows = await db.fetch(
            """
            SELECT c.id, c.physician_id, p.name, p.physician_code,
                   ct.type_name AS credential_type_name,
                   c.expiry_date,
                   CASE
                       WHEN c.expiry_date < CURRENT_DATE THEN 'expired'
                       WHEN c.expiry_date <= CURRENT_DATE + INTERVAL '7 days' THEN 'urgent'
                       WHEN c.expiry_date <= CURRENT_DATE + INTERVAL '30 days' THEN 'warning'
                       ELSE 'notice'
                   END AS severity
            FROM credential c
            LEFT JOIN physician p ON c.physician_id = p.id
            LEFT JOIN credential_type ct ON c.credential_type = ct.type_code
            WHERE c.status = 1 AND c.is_deleted = 0
              AND c.expiry_date IS NOT NULL
              AND c.expiry_date <= CURRENT_DATE + INTERVAL '90 days'
            ORDER BY c.expiry_date ASC
            LIMIT $1
            """,
            limit,
        )
        for r in rows:
            severity = r["severity"]
            if req.severity and severity != req.severity:
                continue
            alerts.append({
                "alert_type": "credential",
                "alert_id": r["id"],
                "title": f"{r['name'] or ''} - {r['credential_type_name'] or '资质'} 即将到期",
                "detail": f"到期日: {r['expiry_date'].isoformat() if r['expiry_date'] else '未知'}",
                "severity": severity,
                "link": "/credentials/expiry",
                "created_at": r["expiry_date"].isoformat() if r["expiry_date"] else None,
            })

    # 督导逾期预警
    if not req.alert_type or req.alert_type == "supervision":
        rows = await db.fetch(
            """
            SELECT sr.id, sp.plan_name, p.name,
                   sr.rectification_deadline, sr.check_date
            FROM supervision_record sr
            LEFT JOIN supervision_plan sp ON sr.plan_id = sp.id
            LEFT JOIN physician p ON sr.physician_id = p.id
            WHERE sr.status = 2 AND sr.is_deleted = 0
              AND sr.rectification_deadline IS NOT NULL
              AND sr.rectification_deadline < CURRENT_DATE
            ORDER BY sr.rectification_deadline ASC
            LIMIT $1
            """,
            limit,
        )
        for r in rows:
            alerts.append({
                "alert_type": "supervision",
                "alert_id": r["id"],
                "title": f"{r['plan_name'] or '督导'} - {r['name'] or ''} 整改逾期",
                "detail": f"截止日: {r['rectification_deadline'].isoformat() if r['rectification_deadline'] else ''}",
                "severity": "urgent",
                "link": "/supervisions",
                "created_at": r["rectification_deadline"].isoformat() if r["rectification_deadline"] else None,
            })

    # 不良事件等级预警
    if not req.alert_type or req.alert_type == "incident":
        rows = await db.fetch(
            """
            SELECT id, report_no, incident_type, incident_level, occur_time, created_at
            FROM incident_report
            WHERE status IN (0, 1) AND is_deleted = 0 AND incident_level >= 2
            ORDER BY incident_level DESC, created_at DESC
            LIMIT $1
            """,
            limit,
        )
        for r in rows:
            alerts.append({
                "alert_type": "incident",
                "alert_id": r["id"],
                "title": f"不良事件 {r['report_no']} (等级{r['incident_level']}) 待处理",
                "detail": f"发生时间: {r['occur_time'].isoformat() if r['occur_time'] else ''}",
                "severity": "urgent" if r["incident_level"] >= 3 else "warning",
                "link": "/incidents",
                "created_at": r["created_at"].isoformat() if r["created_at"] else None,
            })

    severity_order = {"urgent": 0, "warning": 1, "notice": 2}
    alerts.sort(key=lambda a: (severity_order.get(a["severity"], 99), a.get("created_at") or ""))
    return alerts[:limit]


async def get_quick_actions(role_code: str, permissions: list[str]) -> list[dict]:
    """快捷入口配置：按角色返回常用操作。"""
    actions = QUICK_ACTIONS_BY_ROLE.get(role_code, DEFAULT_QUICK_ACTIONS)
    # 简单权限过滤：基于 path 推断权限码
    perm_map = {
        "/physicians": "physician:read",
        "/credentials/approval": "credential:approve",
        "/credentials/apply": "credential:apply",
        "/supervisions": "supervision:read",
        "/incidents": "incident:read",
        "/consultations/apply": "consultation:apply",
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
    """全局搜索：医师/科室/制度文档。

    设计稿第5轮 §五 全局搜索。
    关键词使用参数化 LIKE 查询。
    """
    keyword = f"%{req.keyword}%"
    limit = req.limit
    results: dict[str, list[dict]] = {
        "physicians": [],
        "departments": [],
        "policies": [],
    }

    # 医师搜索：姓名/工号/执业证号
    if not req.category or req.category in ("physician", "all"):
        rows = await db.fetch(
            """
            SELECT p.id, p.name, p.physician_code,
                   p.title_code, p.status, d.dept_name
            FROM physician p
            LEFT JOIN department d ON p.dept_id = d.id
            WHERE p.is_deleted = 0
              AND (p.name ILIKE $1 OR p.physician_code ILIKE $1)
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
              AND (dept_name ILIKE $1 OR dept_code ILIKE $1)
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
            SELECT id, title, doc_no, category, version, status
            FROM policy_doc
            WHERE is_deleted = 0 AND is_active = 1
              AND (title ILIKE $1 OR doc_no ILIKE $1 OR content ILIKE $1)
            ORDER BY updated_at DESC
            LIMIT $2
            """,
            keyword, limit,
        )
        results["policies"] = [
            {
                "id": r["id"],
                "title": r["title"],
                "doc_no": r["doc_no"] or "",
                "category": r["category"],
                "version": r["version"],
                "link": "/policies",
            }
            for r in rows
        ]

    total = sum(len(v) for v in results.values())
    return {"keyword": req.keyword, "total": total, "results": results}


async def get_leader_dashboard() -> dict:
    """院领导驾驶舱：大屏数据聚合。

    设计稿第5轮 §六 院领导驾驶舱。
    全院级 KPI 汇总，无需细粒度权限过滤（admin/leader 才能访问）。
    """
    # 在职医师总数
    total_physicians = await db.fetchval(
        "SELECT COUNT(*) FROM physician WHERE status = 1 AND is_deleted = 0"
    )

    # 资质合规率 = (1 - 过期资质数/有效资质数) * 100
    credential_row = await db.fetchrow(
        """
        SELECT
            COUNT(*) FILTER (WHERE status = 1 AND is_deleted = 0) AS total_valid,
            COUNT(*) FILTER (WHERE status = 1 AND is_deleted = 0
                AND expiry_date IS NOT NULL AND expiry_date < CURRENT_DATE) AS expired
        FROM credential
        """
    )
    if credential_row and credential_row["total_valid"] > 0:
        compliance_rate = round(
            (1 - float(credential_row["expired"]) / float(credential_row["total_valid"])) * 100, 2
        )
    else:
        compliance_rate = 100.0

    # 本月督导检查合格率
    pass_rate_row = await db.fetchrow(
        """
        SELECT
            COUNT(*) FILTER (WHERE result IS NOT NULL) AS total,
            COUNT(*) FILTER (WHERE result = 1) AS passed
        FROM supervision_record
        WHERE is_deleted = 0
          AND DATE_TRUNC('month', check_date) = DATE_TRUNC('month', CURRENT_DATE)
        """
    )
    supervision_pass_rate = (
        round(float(pass_rate_row["passed"]) / float(pass_rate_row["total"]) * 100, 2)
        if pass_rate_row and pass_rate_row["total"] > 0 else 0.0
    )

    # 资质到期预警分级
    credential_alerts = await db.fetchrow(
        """
        SELECT
            COUNT(*) FILTER (WHERE expiry_date < CURRENT_DATE) AS urgent,
            COUNT(*) FILTER (WHERE expiry_date >= CURRENT_DATE
                AND expiry_date <= CURRENT_DATE + INTERVAL '30 days') AS warning,
            COUNT(*) FILTER (WHERE expiry_date > CURRENT_DATE + INTERVAL '30 days'
                AND expiry_date <= CURRENT_DATE + INTERVAL '90 days') AS notice
        FROM credential
        WHERE status = 1 AND is_deleted = 0 AND expiry_date IS NOT NULL
        """
    )

    # 不良事件近6个月趋势
    incident_trend = await db.fetch(
        """
        SELECT
            DATE_TRUNC('month', occur_time) AS month,
            COUNT(*) AS count,
            COUNT(*) FILTER (WHERE incident_level >= 3) AS severe_count
        FROM incident_report
        WHERE is_deleted = 0
          AND occur_time >= DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '5 months'
        GROUP BY DATE_TRUNC('month', occur_time)
        ORDER BY month ASC
        """
    )

    # 科室质量排名（按督导合格率）
    dept_ranking = await db.fetch(
        """
        SELECT
            d.id AS dept_id,
            d.dept_name,
            COUNT(sr.id) FILTER (WHERE sr.result IS NOT NULL) AS total_checks,
            COUNT(sr.id) FILTER (WHERE sr.result = 1) AS passed_checks,
            CASE WHEN COUNT(sr.id) FILTER (WHERE sr.result IS NOT NULL) > 0
                 THEN ROUND(
                    COUNT(sr.id) FILTER (WHERE sr.result = 1)::NUMERIC
                    / COUNT(sr.id) FILTER (WHERE sr.result IS NOT NULL) * 100, 2
                 )
                 ELSE 0
            END AS pass_rate
        FROM department d
        LEFT JOIN supervision_record sr ON sr.dept_id = d.id AND sr.is_deleted = 0
        WHERE d.is_deleted = 0 AND d.status = 1
        GROUP BY d.id, d.dept_name
        HAVING COUNT(sr.id) FILTER (WHERE sr.result IS NOT NULL) > 0
        ORDER BY pass_rate DESC
        LIMIT 10
        """
    )

    # 核心制度执行趋势（近6个月督导记录数）
    core_system_trend = await db.fetch(
        """
        SELECT
            DATE_TRUNC('month', check_date) AS month,
            sp.check_type,
            COUNT(*) AS count
        FROM supervision_record sr
        LEFT JOIN supervision_plan sp ON sr.plan_id = sp.id
        WHERE sr.is_deleted = 0
          AND sr.check_date >= DATE_TRUNC('month', CURRENT_DATE) - INTERVAL '5 months'
        GROUP BY DATE_TRUNC('month', check_date), sp.check_type
        ORDER BY month ASC, sp.check_type
        """
    )

    # 整理核心制度趋势数据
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
