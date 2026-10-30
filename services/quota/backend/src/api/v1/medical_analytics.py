"""运营决策中心 API 路由。

设计稿 task-009~014。
鉴权统一 require_permission("analytics")。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import medical_analytics_service

router = APIRouter(prefix="/medical-analytics")


@router.get("/overview")
async def get_overview(
    month_start: str | None = Query(None, max_length=7, description="月份范围起始，如 2023-01"),
    month_end: str | None = Query(None, max_length=7, description="月份范围结束，如 2023-06"),
    dept_code: str | None = Query(None, max_length=16, description="科室编码（出院科别）"),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """全院监测总览：KPI + 月度趋势 + 付费/入院途径 + 性别年龄。"""
    result = await medical_analytics_service.get_overview(month_start, month_end, dept_code)
    return success(result)


@router.get("/filters")
async def get_filters(
    month_start: str | None = Query(None, max_length=7, description="月份范围起始，如 2023-01"),
    month_end: str | None = Query(None, max_length=7, description="月份范围结束，如 2023-06"),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """筛选字典：科室列表 + 月份列表。"""
    result = await medical_analytics_service.get_filters(month_start, month_end)
    return success(result)


# =====================================================
# task-010：DRG 病组分析 + 科室分析
# =====================================================


@router.get("/disease-groups")
async def get_disease_groups(
    month_key: str | None = Query(None, max_length=7, description="月份，如 2023-01"),
    dept_code: str | None = Query(None, max_length=16, description="科室编码"),
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=100),
    sort: str = Query("case_count", description="排序字段：case_count|avg_los|avg_cost|death_count"),
    order: str = Query("desc", description="排序方向：desc|asc"),
    keyword: str | None = Query(None, max_length=64, description="诊断名称模糊搜索"),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """病组/病种列表（分页 + 排序 + 筛选 + 关键词）。"""
    result = await medical_analytics_service.get_disease_groups(
        month_key, dept_code, page, page_size, sort, order, keyword,
    )
    return success(result)


@router.get("/dept-stats")
async def get_dept_stats(
    month_key: str | None = Query(None, max_length=7, description="月份，如 2023-01"),
    sort: str = Query("discharges", description="排序字段"),
    order: str = Query("desc", description="排序方向：desc|asc"),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """科室对比。"""
    result = await medical_analytics_service.get_dept_stats(month_key, sort, order)
    return success(result)


# =====================================================
# task-011: 国考指标监测
# =====================================================


@router.get("/guokao")
async def get_guokao(
    month_key: str | None = Query(None, max_length=7, description="月份，如 2023-01"),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """国考指标总览：55+1 指标定义 + 可计算指标实时计算。"""
    result = await medical_analytics_service.get_guokao(month_key)
    return success(result)


@router.get("/guokao/{indicator_code}")
async def get_guokao_detail(
    indicator_code: str,
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """国考指标详情：定义 + 月度趋势 + 科室分布。"""
    try:
        result = await medical_analytics_service.get_guokao_detail(indicator_code)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return success(result)


# =====================================================
# task-012: 医疗质量监测
# =====================================================


@router.get("/quality/summary")
async def get_quality_summary(
    month_key: str | None = Query(None, max_length=7, description="月份"),
    dept_code: str | None = Query(None, max_length=16, description="科室编码"),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """医疗质量KPI汇总。"""
    result = await medical_analytics_service.get_quality_summary(month_key, dept_code)
    return success(result)


@router.get("/quality/alerts")
async def get_quality_alerts(
    alert_type: str = Query("all", description="异常类型：death/noncompliant/long_stay/high_cost/replan/all"),
    month_key: str | None = Query(None, max_length=7),
    dept_code: str | None = Query(None, max_length=16),
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=100),
    keyword: str | None = Query(None, max_length=64),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """异常病例明细。"""
    result = await medical_analytics_service.get_quality_alerts(
        alert_type, month_key, dept_code, page, page_size, keyword,
    )
    return success(result)


@router.get("/quality/trends")
async def get_quality_trends(
    months: int = Query(6, ge=1, le=24, description="近几个月"),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """质量趋势。"""
    result = await medical_analytics_service.get_quality_trends(months)
    return success(result)


# =====================================================
# task-013: 单病种质量监测
# =====================================================


@router.get("/single-diseases")
async def get_single_diseases(
    system_name: str | None = Query(None, description="系统分类"),
    keyword: str | None = Query(None, max_length=64),
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=100),
    sort: str = Query("case_count", description="排序字段"),
    order: str = Query("desc", description="排序方向"),
    show_only_with_cases: bool = Query(False, description="仅显示有病例"),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """单病种列表。"""
    result = await medical_analytics_service.get_single_diseases(
        system_name, keyword, page, page_size, sort, order, show_only_with_cases,
    )
    return success(result)


@router.get("/single-diseases/{disease_code}")
async def get_single_disease_detail(
    disease_code: str,
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """单病种详情。"""
    try:
        result = await medical_analytics_service.get_single_disease_detail(disease_code)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return success(result)


# =====================================================
# task-014: 病案明细 + 导出
# =====================================================


@router.get("/records")
async def get_medical_records(
    month_key: str | None = Query(None, max_length=7),
    dept_code: str | None = Query(None, max_length=16),
    keyword: str | None = Query(None, max_length=64),
    has_surgery: int | None = Query(None, ge=0, le=1),
    discharge_way: str | None = Query(None, max_length=2),
    min_los: float | None = Query(None),
    max_los: float | None = Query(None),
    min_cost: float | None = Query(None),
    max_cost: float | None = Query(None),
    # P1-5：深分页防护——page 上限 10000、page_size 收紧 5000→1000；
    # 全量导出走 /records/export（服务端游标循环分批拉取），完整 keyset
    # 重构（WHERE (sort_col, id) > (last, last_id)）涉及前端翻页协议改造，本期不做。
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(15, ge=1, le=1000),
    sort: str = Query("discharge_date"),
    order: str = Query("desc"),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """病案明细分页查询。"""
    result = await medical_analytics_service.get_medical_records(
        month_key, dept_code, keyword, has_surgery, discharge_way,
        min_los, max_los, min_cost, max_cost, page, page_size, sort, order,
    )
    return success(result)


@router.get("/records/export")
async def export_medical_records(
    month_key: str | None = Query(None, max_length=7),
    dept_code: str | None = Query(None, max_length=16),
    keyword: str | None = Query(None, max_length=64),
    has_surgery: int | None = Query(None, ge=0, le=1),
    discharge_way: str | None = Query(None, max_length=2),
    min_los: float | None = Query(None),
    max_los: float | None = Query(None),
    min_cost: float | None = Query(None),
    max_cost: float | None = Query(None),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """病案明细全量导出。"""
    items = await medical_analytics_service.export_medical_records(
        month_key, dept_code, keyword, has_surgery, discharge_way,
        min_los, max_los, min_cost, max_cost,
    )
    return success({"total": len(items), "items": items})


# =====================================================
# 医务监管指标报表（费用控制/医疗服务/DRG结构）
# =====================================================


@router.get("/surgery-level-query")
async def get_surgery_level_query(
    keyword: str | None = Query(None, description="搜索关键词"),
    surgery_level: int | None = Query(None, ge=1, le=4, description="手术级别"),
    dept_code: str | None = Query(None, max_length=32, description="科室编码"),
    month_key: str | None = Query(None, max_length=8, description="月份 YYYY-MM"),
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(10, ge=1, le=100),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """手术级别查询（医疗服务分析子界面）。

    P1-1：surgery_level 条件下推 SQL（service get_records 过滤后再分页/计数），
    修复原「先取页再 Python 过滤」导致的翻页漏数与 total 跳变。
    """
    result = await medical_analytics_service.get_records(
        month_key=month_key,
        dept_code=dept_code,
        keyword=keyword,
        has_surgery=1,
        surgery_level=str(surgery_level) if surgery_level is not None else None,
        page=page,
        page_size=page_size,
        sort="surgery_level",
        order="asc",
    )
    return success(result)


@router.get("/indicator-reports/cost-control")
async def get_cost_control_report(
    month_key: str | None = Query(None, max_length=7, description="月份，如 2023-06"),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """费用控制指标报表：次均费用/药费/耗材费/占比 + 环比。"""
    result = await medical_analytics_service.get_cost_control_report(month_key)
    return success(result)


@router.get("/indicator-reports/medical-service")
async def get_medical_service_report(
    month_key: str | None = Query(None, max_length=7, description="月份，如 2023-06"),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """医疗服务与安全指标报表：病例数/微创占比/四级占比/I类切口感染率。"""
    result = await medical_analytics_service.get_medical_service_report(month_key)
    return success(result)


@router.get("/indicator-reports/drg-structure")
async def get_drg_structure_report(
    month_key: str | None = Query(None, max_length=7, description="月份，如 2023-06"),
    status: str = Query("active", description="active=已开展 inactive=未开展"),
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=100),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """DRG疾病结构报表：已开展/未开展DRG列表。"""
    result = await medical_analytics_service.get_drg_structure_report(
        month_key, status=status, page=page, page_size=page_size,
    )
    return success(result)


@router.get("/indicator-reports/export")
async def export_indicator_reports(
    report_type: str = Query(..., description="cost_control|medical_service|drg_active|drg_inactive|hqms_single_disease"),
    month_key: str | None = Query(None, max_length=7),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """导出指标报表数据（JSON格式）。"""
    items = await medical_analytics_service.export_indicators_report(report_type, month_key)
    return success({"total": len(items), "items": items})


@router.get("/hqms-single-disease")
async def get_hqms_single_disease_report(
    month_key: str | None = Query(None, max_length=7, description="月份，如 2023-06"),
    user: CurrentUser = Depends(require_permission("analytics")),
):
    """HQMS单病种质量报表：按 drg.t_drg_hqms_single_disease 目录规则计算。"""
    result = await medical_analytics_service.get_hqms_single_disease_report(month_key)
    return success(result)
