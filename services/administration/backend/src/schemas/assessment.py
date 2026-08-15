"""医师考核模块 Pydantic 模型。"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


# =====================================================
# 考核记录
# =====================================================
class AssessmentCreate(BaseModel):
    """创建考核记录。"""
    physician_id: int = Field(..., description="医师ID")
    assessment_type: str = Field(..., max_length=32, description="annual/rotation/daily")
    assessment_period: str = Field(..., max_length=16, description="考核周期，如 2025-Q1")
    clinical_skills: Optional[int] = Field(None, ge=0, le=100)
    medical_quality: Optional[int] = Field(None, ge=0, le=100)
    teaching_score: Optional[int] = Field(None, ge=0, le=100)
    research_score: Optional[int] = Field(None, ge=0, le=100)
    ethics_score: Optional[int] = Field(None, ge=0, le=100)
    overall_score: Optional[int] = Field(None, ge=0, le=100)
    assessment_result: str = Field("合格", max_length=16, description="合格/不合格")
    comment: Optional[str] = Field(None, max_length=512)


class AssessmentQuery(BaseModel):
    """考核列表查询。"""
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=500)
    physician_id: Optional[int] = None
    assessment_type: Optional[str] = None


class AssessmentSummary(BaseModel):
    """医师考核汇总（按周期聚合）。"""
    physician_id: int
    assessment_type: str
    avg_overall_score: Optional[float] = None
    total_records: int = 0
