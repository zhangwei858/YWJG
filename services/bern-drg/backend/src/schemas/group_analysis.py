"""病组分析相关 Schema。"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class GroupAnalysisQuery(BaseModel):
    page: int = Field(default=1, ge=1, description="页码")
    page_size: int = Field(default=10, ge=1, le=100, description="每页条数")
    dept_id: Optional[int] = Field(default=None, description="科室ID")
    period: Optional[str] = Field(default=None, max_length=8, description="分析周期 YYYY-MM")
