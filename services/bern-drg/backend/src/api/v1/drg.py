"""DRG API 路由。"""
from __future__ import annotations
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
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
    """DRG 入组推理（建议，非精确分组器）。按诊断在 `drg.t_drg_cn_drg` 现行目录中模糊匹配候选组。"""
    result = await medical_analytics_service.get_drg_inference(
        diagnosis_code, diagnosis_name, limit,
    )
    return success(result)


@router.get("/analytics-filters")
async def get_analytics_filters(
    month_start: str | None = Query(None, max_length=7, description="月份范围起始，如 2023-01"),
    month_end: str | None = Query(None, max_length=7, description="月份范围结束，如 2023-06"),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """筛选字典：科室列表 + 月份列表（诊断分析 tab 使用）。"""
    result = await medical_analytics_service.get_filters(month_start, month_end)
    return success(result)


@router.get("/disease-groups")
async def get_disease_groups(
    month_key: str | None = Query(None, max_length=7, description="月份，如 2023-01"),
    dept_code: str | None = Query(None, max_length=16, description="科室编码"),
    # P2-9：深分页上限（page ≤ 10000、page_size ≤ 500；现有前端调用 page_size ≤ 20）
    # 后续大表迁移 keyset 分页后可移除
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(15, ge=1, le=500),
    sort: str = Query("case_count", description="排序字段：case_count|avg_los|avg_cost|death_count"),
    order: str = Query("desc", description="排序方向：desc|asc"),
    keyword: str | None = Query(None, max_length=64, description="诊断名称模糊搜索"),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """诊断分析：病组/病种列表（分页 + 排序 + 筛选 + 关键词）。"""
    result = await medical_analytics_service.get_disease_groups(
        month_key, dept_code, page, page_size, sort, order, keyword,
    )
    return success(result)


@router.get("/disease-groups/{dx_code}")
async def get_disease_group_detail(
    dx_code: str,
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """诊断分析：病组详情（基本信息 + 月度趋势 + 科室分布 + 费用构成）。"""
    try:
        result = await medical_analytics_service.get_disease_group_detail(dx_code)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return success(result)


@router.get("/query")
async def query_drg(
    patient_id: str | None = Query(None, max_length=64, description="病案号（模糊匹配）"),
    drg_code: str | None = Query(None, max_length=32, description="病组/诊断编码（前缀匹配）"),
    # P2-9：深分页上限（page ≤ 10000、page_size ≤ 500；现有前端调用 page_size ≤ 20）
    # 后续大表迁移 keyset 分页后可移除
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(20, ge=1, le=500),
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


# =====================================================
# 医务监管指标报表
# =====================================================

# 注：本服务的 `services/medical_analytics_service` 是 bern-drg 自己的模块（读 `drg` 库），
# 不是 quota 服务的同名文件；跨域表在 SQL 内显式带 `drg.` / `quota.` 库名前缀。
# 费用控制/医疗服务/手术级别查询另有一套已整体迁移至 quota 服务（医疗服务分析）。
from ...services import medical_analytics_service as _ma_svc


@router.get("/indicator-reports/drg-structure")
async def get_drg_structure_report(
    month_key: str | None = Query(None, max_length=7),
    # BERNDRG-013：改前是裸 `str`，live `?status=BDhack` 返回 200 且把非法值原样回显在
    # status 字段上，同时落进 else 分支被当成"未开展"。枚举化后由 FastAPI 直接 422。
    # P2-9：深分页上限（page ≤ 10000；导出走 service 全量不经此校验）
    status: Literal["active", "inactive"] = Query("active", description="active=已开展 inactive=未开展"),
    page: int = Query(1, ge=1, le=10000),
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
