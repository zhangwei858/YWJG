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
