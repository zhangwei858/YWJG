"""v1 路由包初始化。"""
from fastapi import APIRouter

from . import (
    audit_logs,
    consultations,
    credentials,
    dashboard,
    departments,
    dicts,
    education,
    incidents,
    login,
    notices,
    physicians,
    policies,
    quality,
    residencies,
    roles,
    schedules,
    supervisions,
    surgeries,
    system,
    users,
    virtues,
)

router = APIRouter(prefix="/api/v1")
router.include_router(login.router, tags=["认证"])
router.include_router(roles.router, tags=["角色管理"])
router.include_router(physicians.router, tags=["医师管理"])
router.include_router(departments.router, tags=["科室管理"])
router.include_router(education.router, tags=["教育经历"])
router.include_router(credentials.router, tags=["资质授权"])
router.include_router(supervisions.router, tags=["督导检查"])
router.include_router(incidents.router, tags=["不良事件"])
router.include_router(virtues.router, tags=["医德医风"])
# 第4轮：核心制度+医政管理
router.include_router(consultations.router, tags=["会诊管理"])
router.include_router(surgeries.router, tags=["重大手术"])
router.include_router(schedules.router, tags=["排班管理"])
router.include_router(residencies.router, tags=["住院总医师"])
router.include_router(notices.router, tags=["通知公告"])
router.include_router(policies.router, tags=["制度文档"])
# 第5轮：质量分析+Dashboard
router.include_router(quality.router, tags=["质量分析"])
router.include_router(dashboard.router, tags=["工作台/Dashboard"])
# 第6轮：系统管理
router.include_router(dicts.router, tags=["字典管理"])
router.include_router(system.router, tags=["系统配置"])
router.include_router(audit_logs.router, tags=["审计日志"])
router.include_router(users.router, tags=["用户管理"])
