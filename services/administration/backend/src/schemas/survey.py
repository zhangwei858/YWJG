"""满意度调查模块 Pydantic 模型。"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class SurveyQuestion(BaseModel):
    """问卷题目。"""
    question_text: str = Field(..., description="题目内容")
    question_type: str = Field(..., description="radio/slider/textarea")
    options: Optional[list[str]] = Field(None, description="radio 选项")
    required: bool = True
    weight: float = Field(1.0, gt=0, description="权重（>0）")


class SatisfactionSurveyCreate(BaseModel):
    """创建问卷。"""
    title: str = Field(..., max_length=255)
    survey_type: str = Field(..., description="outpatient/inpatient/staff")
    description: Optional[str] = None
    questions: list[SurveyQuestion] = Field(..., min_length=1)
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    target_dept_id: Optional[int] = None
    target_physician_id: Optional[int] = None
    anonymity: int = Field(1, ge=0, le=1, description="1=匿名 0=实名")


class SatisfactionResponseSubmit(BaseModel):
    """提交答卷。"""
    respondent_name: Optional[str] = None
    respondent_dept_id: Optional[int] = None
    respondent_physician_id: Optional[int] = None
    answers: dict = Field(..., description="{question_index: value}")
    overall_rating: Optional[int] = Field(None, ge=1, le=5)
    comment: Optional[str] = None
