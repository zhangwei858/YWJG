from __future__ import annotations
from fastapi import APIRouter
from . import login, medical_analytics, quality, record_qc, homepage_qc, accreditation, departments, assessment, metrics

router = APIRouter(prefix="/api/v1/quota")
router.include_router(login.router)
router.include_router(medical_analytics.router)
router.include_router(quality.router)
router.include_router(record_qc.router)
router.include_router(homepage_qc.router)
router.include_router(accreditation.router)
router.include_router(assessment.router)
router.include_router(departments.router)
router.include_router(metrics.router)
