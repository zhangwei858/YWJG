"""新技术准入 Pydantic 模型。"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class NewTechCreate(BaseModel):
    """提交新技术准入申请。"""
    tech_name: str = Field(..., max_length=255, description="技术名称")
    tech_category: Optional[str] = Field(None, max_length=128, description="技术类别")
    applicant_id: int = Field(..., description="申请人（医师）ID")
    apply_dept_id: int = Field(..., description="申请科室 ID")
    application: str = Field(..., description="技术介绍")
    risk_assessment: Optional[str] = Field(None, description="风险评估")
    literature_ref: Optional[str] = Field(None, description="文献参考")
    expected_benefit: Optional[str] = Field(None, description="预期效益")


class NewTechUpdate(BaseModel):
    """审批流转。"""
    status: Optional[int] = Field(None, ge=0, le=6, description="目标状态")
    committee_id: Optional[int] = Field(None, description="委员会 ID")
    approved_by: Optional[int] = Field(None, description="审批人 ID")
    approval_remark: Optional[str] = Field(None, max_length=512, description="审批备注")


class NewTechQuery(BaseModel):
    """列表查询。"""
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    status: Optional[int] = Field(None, ge=0, le=6)
    tech_name: Optional[str] = None
    dept_id: Optional[int] = None
    org_id: Optional[int] = None
