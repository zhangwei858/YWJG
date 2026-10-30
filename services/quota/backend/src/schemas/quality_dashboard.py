"""质量分析模块 Pydantic 模型：指标定义、指标数据、趋势查询。

设计稿第5轮 §三 API。
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


# =====================================================
# 质量指标
# =====================================================
class QualityIndicatorQuery(BaseModel):
    """指标列表查询。"""
    category: Optional[str] = None
    is_active: Optional[int] = Field(None, ge=0, le=1)


class QualityDataQuery(BaseModel):
    """指标数据查询。

    P2-7：补分页（LIMIT 防全表拖取）；响应保持数组形状以兼容现有前端 api 定义。
    """
    indicator_code: Optional[str] = None
    dept_id: Optional[int] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)


class QualityDataCreate(BaseModel):
    """录入指标数据。"""
    indicator_code: str = Field(..., max_length=32)
    dept_id: Optional[int] = None
    period_start: date = Field(...)
    period_end: date = Field(...)
    value: float = Field(..., description="指标值")
    unit: Optional[str] = Field(None, max_length=16)
    source_note: Optional[str] = None


class QualityTrendQuery(BaseModel):
    """趋势查询。"""
    indicator_code: Optional[str] = None
    dept_id: Optional[int] = None
    months: int = Field(6, ge=1, le=24, description="查询近N个月")


class QualityDeptSummaryQuery(BaseModel):
    """科室质量汇总查询。"""
    indicator_code: Optional[str] = None
    dept_id: Optional[int] = None
