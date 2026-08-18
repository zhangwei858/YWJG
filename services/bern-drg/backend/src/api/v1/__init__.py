from __future__ import annotations
from fastapi import APIRouter
from . import login, drg, anomalies, group_analysis, departments, quality, excel_reports

router = APIRouter(prefix="/api/v1/drg")
router.include_router(login.router)
router.include_router(drg.router)
router.include_router(anomalies.router)
router.include_router(group_analysis.router)
router.include_router(departments.router)
router.include_router(quality.router)
router.include_router(excel_reports.router)
