from __future__ import annotations
from fastapi import APIRouter
from . import (
    login, physicians, education, departments, credentials, residencies,
    schedules, supervisions, virtues, notices, policies, consultations,
    ward_rounds, drug_usage, qc_alerts, incidents, surgeries, med_admin,
    users, mdt, complaints, core_systems, training, risk_alerts, assessments,
    surveys, new_tech, committees,
)

router = APIRouter(prefix="/api/v1/admin")
router.include_router(login.router)
router.include_router(physicians.router)
router.include_router(education.router)
router.include_router(departments.router)
router.include_router(credentials.router)
router.include_router(residencies.router)
router.include_router(schedules.router)
router.include_router(supervisions.router)
router.include_router(virtues.router)
router.include_router(notices.router)
router.include_router(policies.router)
router.include_router(consultations.router)
router.include_router(ward_rounds.router)
router.include_router(drug_usage.router)
router.include_router(qc_alerts.router)
router.include_router(incidents.router)
router.include_router(surgeries.router)
router.include_router(med_admin.router)
router.include_router(users.router)
router.include_router(mdt.router)
router.include_router(complaints.router)
router.include_router(core_systems.router)
router.include_router(training.router)
router.include_router(risk_alerts.router)
router.include_router(assessments.router)
router.include_router(surveys.router)
router.include_router(new_tech.router)
router.include_router(committees.router)
