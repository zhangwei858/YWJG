"""病组分析 Service 层。"""
from __future__ import annotations

import logging

from ..core.exceptions import NotFoundError
from ..sql.group_analysis import get_detail, list_analyses
from ..schemas.group_analysis import GroupAnalysisQuery

logger = logging.getLogger(__name__)


async def list_analyses_service(query: GroupAnalysisQuery) -> dict:
    """分页查询病组分析列表，支持科室和周期筛选。"""
    return await list_analyses(
        dept_id=query.dept_id,
        period=query.period,
        page=query.page,
        page_size=query.page_size,
    )


async def get_analysis_detail(drg_code: str) -> dict:
    """获取指定 DRG 编码的分析详情。"""
    try:
        return await get_detail(drg_code)
    except ValueError:
        raise NotFoundError(f"病组分析不存在，DRG编码: {drg_code}")
