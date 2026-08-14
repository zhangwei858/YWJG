"""等级评审 API 路由。

融合 hospital-quality-platform 的 accreditation 模块。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import accreditation_service

router = APIRouter(prefix="/accreditation")


@router.get("/overview")
async def get_overview(
    user: CurrentUser = Depends(require_permission("accreditation:read")),
):
    """等级评审总览。"""
    result = await accreditation_service.get_overview()
    return success(result)


@router.get("/chapters")
async def get_chapters(
    user: CurrentUser = Depends(require_permission("accreditation:read")),
):
    """获取章节-小节-指标树。"""
    result = await accreditation_service.get_chapters()
    return success(result)


@router.get("/section/{section_id}")
async def get_section(
    section_id: int,
    user: CurrentUser = Depends(require_permission("accreditation:read")),
):
    """获取单个小节的指标详情。"""
    result = await accreditation_service.get_section_indicators(section_id)
    return success(result)


@router.put("/scores/{indicator_id}")
async def update_score(
    indicator_id: int,
    compliance_rate: float = Query(..., ge=0, le=100),
    status: str = Query(..., regex="^(符合|基本符合|不符合|不适用)$"),
    evaluator: str | None = Query(None, max_length=64),
    evidence: str | None = None,
    issues: str | None = None,
    user: CurrentUser = Depends(require_permission("accreditation:write")),
):
    """更新评审评分。"""
    updated = await accreditation_service.update_score(
        indicator_id=indicator_id,
        compliance_rate=compliance_rate,
        status=status,
        evaluator=evaluator,
        evidence=evidence,
        issues=issues,
        updated_by=user.user_id,
    )
    if not updated:
        from ...core.exceptions import NotFoundError
        raise NotFoundError(f"评审指标 {indicator_id} 不存在")
    return success(None, "评审评分更新成功")
