from __future__ import annotations
from fastapi import APIRouter
from . import login, auth_org, institutions, dashboard, system, audit_logs

router = APIRouter(prefix="/api/v1/cooperation")
router.include_router(login.router)
router.include_router(auth_org.router)
router.include_router(institutions.router)
router.include_router(dashboard.router)
router.include_router(system.router)
router.include_router(audit_logs.router)
