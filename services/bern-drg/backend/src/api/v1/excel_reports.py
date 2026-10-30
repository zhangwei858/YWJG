"""病案分析报表 API：对齐 excel/ 目录 5 张报表样张。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import ValidationError, success
from ...services import excel_reports_service as svc

router = APIRouter(prefix="/excel-reports", tags=["病案分析报表"])


@router.get("/months")
async def list_months(user: CurrentUser = Depends(require_permission("drg:read"))):
    """可用月份列表（含病例数）。"""
    return success(await svc.get_report_months())


@router.get("/physician-capability")
async def physician_capability(
    month_key: str | None = Query(None, max_length=8, description="YYYY-MM，缺省为全部期间"),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """医师医疗服务能力分析（按科室）。"""
    return success(await svc.get_physician_capability(month_key))


@router.get("/medical-safety")
async def medical_safety(
    month_key: str | None = Query(None, max_length=8, description="YYYY-MM"),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """医疗安全指标（按科室，46 项例数/率）。"""
    return success(await svc.get_medical_safety(month_key))


@router.get("/medical-quality")
async def medical_quality(
    month_key: str | None = Query(None, max_length=8, description="YYYY-MM"),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """医疗质量（按科室）。"""
    return success(await svc.get_medical_quality(month_key))


@router.get("/single-disease")
async def single_disease(
    month_key: str | None = Query(None, max_length=8, description="YYYY-MM"),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """单病种质量（按病种）。"""
    return success(await svc.get_single_disease_quality(month_key))


@router.get("/surgery-analysis")
async def surgery_analysis(
    month_key: str | None = Query(None, max_length=8, description="YYYY-MM"),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """手术分析（按科室）。"""
    return success(await svc.get_surgery_analysis(month_key))


@router.get("/export")
async def export_report(
    report_type: str = Query(..., description="physician_capability|medical_safety|medical_quality|single_disease|surgery_analysis"),
    month_key: str | None = Query(None, max_length=8),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """导出全量行。"""
    try:
        return success(await svc.export_excel_report(report_type, month_key))
    except ValueError as e:
        # 非法 report_type 返回 422（此前引用不存在的 ParamError 触发 ImportError→500）
        raise ValidationError(str(e)) from e
