"""bern-drg 质量分析模块 Pydantic 模型。"""
from __future__ import annotations
from datetime import date
from typing import Optional
from pydantic import BaseModel, Field

class QualityIndicatorQuery(BaseModel):
    category: Optional[str] = None
    is_active: Optional[int] = Field(None, ge=0, le=1)

class QualityDataQuery(BaseModel):
    indicator_code: Optional[str] = None
    dept_id: Optional[int] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None

class QualityTrendQuery(BaseModel):
    indicator_code: str
    dept_id: Optional[int] = None
    months: int = Field(6, ge=1, le=24)

class QualityDeptSummaryQuery(BaseModel):
    indicator_code: Optional[str] = None
    dept_id: Optional[int] = None
