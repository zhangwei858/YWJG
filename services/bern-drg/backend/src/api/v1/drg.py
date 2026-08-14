"""DRG API 路由。"""
from __future__ import annotations
from fastapi import APIRouter, Depends, Query
from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import medical_analytics_service

router = APIRouter(prefix="")


@router.get("/inference")
async def drg_inference(
    diagnosis_code: str | None = Query(None, max_length=32, description="诊断编码"),
    diagnosis_name: str | None = Query(None, max_length=128, description="诊断名称"),
    limit: int = Query(10, ge=1, le=50),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """DRG 入组推理（建议，非精确分组器）。按诊断在 cn_drg_catalog 中模糊匹配候选组。"""
    result = await medical_analytics_service.get_drg_inference(
        diagnosis_code, diagnosis_name, limit,
    )
    return success(result)


@router.get("/query")
async def query_drg(
    patient_id: str | None = None,
    drg_code: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    return success({"records": [], "total": 0})


@router.get("/statistics")
async def get_statistics(
    year: int | None = None,
    dept_id: int | None = None,
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    return success({"statistics": {}})
