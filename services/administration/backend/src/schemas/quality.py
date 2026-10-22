"""质量安全模块 Pydantic 模型：督导检查 + 不良事件 + 医德医风。

设计稿第3轮 §三 API。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field


# =====================================================
# 督导检查
# =====================================================
class SupervisionPlanCreate(BaseModel):
    """创建督导计划。"""
    plan_name: str = Field(..., max_length=128, description="计划名称")
    check_type: str = Field(..., max_length=32, description="检查类型")
    frequency: str = Field("weekly", max_length=16, description="频次")
    start_date: date = Field(..., description="开始日期")
    end_date: Optional[date] = None
    target_dept_ids: Optional[list[int]] = Field(None, description="目标科室ID列表，空=全院")
    inspector_ids: Optional[list[int]] = Field(None, description="检查人ID列表")


class SupervisionRecordExecute(BaseModel):
    """执行督导检查。"""
    result: int = Field(..., ge=1, le=3, description="1合格 2不合格 3部分合格")
    issue_desc: Optional[str] = Field(None, description="问题描述")
    rectification_deadline: Optional[date] = None


class SupervisionRectification(BaseModel):
    """提交整改报告。"""
    rectification_result: str = Field(..., description="整改结果")
    rectification_file: Optional[str] = Field(None, max_length=128)


class SupervisionVerify(BaseModel):
    """整改复核。"""
    passed: bool = Field(..., description="复核是否通过")


class SupervisionRecordQuery(BaseModel):
    """督导记录查询。"""
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    plan_id: Optional[int] = None
    dept_id: Optional[int] = None
    check_type: Optional[str] = None
    status: Optional[int] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None


# =====================================================
# 不良事件
# =====================================================
class IncidentReport(BaseModel):
    """不良事件上报。"""
    physician_id: Optional[int] = Field(None, description="涉事医师ID")
    dept_id: int = Field(..., description="科室ID")
    incident_type: str = Field(..., max_length=32, description="事件类型")
    incident_level: int = Field(..., ge=1, le=4, description="1I级 2II级 3III级 4IV级")
    occur_time: datetime = Field(..., description="发生时间")
    description: str = Field(..., description="事件描述")
    patient_influence: Optional[str] = None
    immediate_measure: Optional[str] = None
    is_anonymous: int = Field(0, ge=0, le=1, description="0实名 1匿名")


class IncidentInvestigate(BaseModel):
    """启动调查。"""
    investigator_id: Optional[int] = None
    investigation_result: Optional[str] = None
    root_cause: Optional[str] = None


class IncidentRectify(BaseModel):
    """提交整改。"""
    rectification_plan: str = Field(..., description="整改方案")


class IncidentDispatch(BaseModel):
    """派发整改：调查中 → 待整改。"""
    rectification_plan: str | None = Field(None, description="整改要求（可先下发要求，后续 rectify 提交完整方案）")


class IncidentQuery(BaseModel):
    """不良事件查询。"""
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    dept_id: Optional[int] = None
    incident_type: Optional[str] = None
    incident_level: Optional[int] = None
    status: Optional[int] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    keyword: Optional[str] = None


# =====================================================
# 医德医风
# =====================================================
class VirtueCreate(BaseModel):
    """登记医德医风事件。"""
    physician_id: int = Field(..., description="医师ID")
    dept_id: Optional[int] = None
    event_type: str = Field(..., max_length=32, description="banner/thank_letter/refuse_red_envelope/t_admin_complaint")
    event_date: date = Field(..., description="事件日期")
    description: Optional[str] = None
    file_path: Optional[str] = Field(None, max_length=128)


class VirtueQuery(BaseModel):
    """医德医风查询。"""
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    physician_id: Optional[int] = None
    dept_id: Optional[int] = None
    event_type: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
