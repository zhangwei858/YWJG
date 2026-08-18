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
    """DRG 入组推理（建议，非精确分组器）。按诊断在 t_drg_cn_catalog 中模糊匹配候选组。"""
    result = await medical_analytics_service.get_drg_inference(
        diagnosis_code, diagnosis_name, limit,
    )
    return success(result)


@router.get("/query")
async def query_drg(
    patient_id: str | None = Query(None, max_length=64, description="病案号（模糊匹配）"),
    drg_code: str | None = Query(None, max_length=32, description="病组/诊断编码（前缀匹配）"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    result = await medical_analytics_service.query_drg_records(
        patient_id, drg_code, page, page_size,
    )
    return success(result)


@router.get("/statistics")
async def get_statistics(
    year: int | None = Query(None, description="出院年份，缺省为全量"),
    dept_code: str | None = Query(None, max_length=32, description="科室编码，缺省为全院"),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    statistics = await medical_analytics_service.get_drg_statistics(year, dept_code)
    return success({"statistics": statistics})


@router.get("/surgery-level-query")
async def get_surgery_level_query(
    keyword: str | None = Query(None, description="搜索关键词"),
    surgery_level: int | None = Query(None, ge=1, le=4, description="手术级别"),
    dept_code: str | None = Query(None, max_length=32, description="科室编码"),
    month_key: str | None = Query(None, max_length=8, description="月份 YYYY-MM"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """手术级别查询。"""
    result = await medical_analytics_service.get_records(
        month_key=month_key,
        dept_code=dept_code,
        keyword=keyword,
        has_surgery=1,
        page=page,
        page_size=page_size,
        sort="surgery_level",
        order="asc",
    )
    if surgery_level is not None:
        result["items"] = [i for i in result["items"] if i["surgery_level"] == str(surgery_level)]
        result["total"] = len(result["items"])
    return success(result)


# =====================================================
# 医务监管指标报表（委托quota服务的medical_analytics_service）
# =====================================================

# 直接从quota服务import（同一数据库，search_path含drg/quota/public）
from ...services import medical_analytics_service as _ma_svc


@router.get("/indicator-reports/cost-control")
async def get_cost_control_report(
    month_key: str | None = Query(None, max_length=7),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """费用控制指标报表。"""
    result = await _ma_svc.get_cost_control_report(month_key)
    return success(result)


@router.get("/indicator-reports/medical-service")
async def get_medical_service_report(
    month_key: str | None = Query(None, max_length=7),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """医疗服务与安全指标报表。"""
    result = await _ma_svc.get_medical_service_report(month_key)
    return success(result)


@router.get("/indicator-reports/drg-structure")
async def get_drg_structure_report(
    month_key: str | None = Query(None, max_length=7),
    status: str = Query("active", description="active=已开展 inactive=未开展"),
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=100),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """DRG疾病结构报表。"""
    result = await _ma_svc.get_drg_structure_report(month_key, status=status, page=page, page_size=page_size)
    return success(result)


@router.get("/indicator-reports/export")
async def export_indicator_reports(
    report_type: str = Query(...),
    month_key: str | None = Query(None, max_length=7),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """导出指标报表。"""
    items = await _ma_svc.export_indicators_report(report_type, month_key)
    return success({"total": len(items), "items": items})
