from __future__ import annotations
from fastapi import APIRouter
from . import login, users, roles, dicts, system, audit_logs, departments

router = APIRouter(prefix="/api/v1/uaca")
router.include_router(login.router)
router.include_router(users.router)
router.include_router(roles.router)
router.include_router(dicts.router)
router.include_router(system.router)
router.include_router(audit_logs.router)
router.include_router(departments.router)
