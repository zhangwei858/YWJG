"""核心制度+医政管理模块 Pydantic 模型：会诊/手术/排班/住院总/通知/制度。

设计稿第4轮 §三 API。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field


# =====================================================
# 会诊
# =====================================================
class ConsultationApply(BaseModel):
    """发起会诊申请。"""
    type: str = Field(..., max_length=32, description="internal/external/multidisciplinary")
    apply_dept_id: int = Field(..., description="申请科室ID")
    target_dept_id: Optional[int] = None
    target_physician_id: Optional[int] = None
    consult_reason: str = Field(..., description="会诊理由")
    consult_type: Optional[str] = Field(None, max_length=64, description="急会诊/普通会诊")
    required_time: Optional[datetime] = None


class ConsultationApprove(BaseModel):
    """审批会诊。"""
    approved: bool = Field(..., description="true=同意 false=拒绝")
    approve_comment: Optional[str] = None


class ConsultationComplete(BaseModel):
    """完成会诊。"""
    consult_opinion: str = Field(..., description="会诊意见")


class ConsultationQuery(BaseModel):
    """会诊查询。"""
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    status: Optional[int] = Field(None, ge=0, le=4)
    type: Optional[str] = None
    apply_dept_id: Optional[int] = None


# =====================================================
# 重大手术
# =====================================================
class SurgeryReportApply(BaseModel):
    """提交重大手术报告。"""
    physician_id: int = Field(..., description="主刀医师ID")
    dept_id: Optional[int] = None
    surgery_name: str = Field(..., max_length=128)
    surgery_level: int = Field(..., ge=1, le=4)
    surgery_date: date = Field(...)
    anesthesiologist_id: Optional[int] = None
    assistant_ids: Optional[list[int]] = None
    report_reason: Optional[str] = None


class SurgeryApprove(BaseModel):
    """审批手术报告。"""
    approved: bool = Field(...)
    approve_comment: Optional[str] = None


class SurgeryQuery(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    status: Optional[int] = Field(None, ge=0, le=3)
    physician_id: Optional[int] = None
    surgery_level: Optional[int] = Field(None, ge=1, le=4)
    org_id: Optional[int] = None


# =====================================================
# 排班
# =====================================================
class ScheduleCreate(BaseModel):
    """创建/更新排班。"""
    physician_id: int = Field(...)
    dept_id: Optional[int] = None
    schedule_date: date = Field(...)
    shift_type: str = Field(..., max_length=32, description="morning/afternoon/night/oncall")
    status: int = Field(1, ge=1, le=3, description="1正常 2替班 3请假")
    substitute_id: Optional[int] = None
    remark: Optional[str] = Field(None, max_length=256)


class ScheduleQuery(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(50, ge=1, le=200)
    dept_id: Optional[int] = None
    physician_id: Optional[int] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    shift_type: Optional[str] = None


# =====================================================
# 住院总
# =====================================================
class ResidencyApply(BaseModel):
    """提交住院总申请。"""
    physician_id: int = Field(...)
    dept_id: Optional[int] = None
    start_date: date = Field(...)
    end_date: date = Field(...)


class ResidencyApprove(BaseModel):
    approved: bool = Field(...)
    approve_comment: Optional[str] = None


class ResidencyQuery(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    status: Optional[int] = Field(None, ge=0, le=2)
    physician_id: Optional[int] = None


# =====================================================
# 通知公告
# =====================================================
class NoticeCreate(BaseModel):
    """创建通知。"""
    title: str = Field(..., max_length=256)
    content: str = Field(...)
    notice_type: str = Field("general", max_length=32, description="general/urgent/policy/red_header")
    target_scope: str = Field("all", max_length=32, description="all/department/role")
    target_dept_ids: Optional[list[int]] = None
    target_role_codes: Optional[list[str]] = None
    expire_date: Optional[date] = None
    publish: int = Field(1, ge=0, le=1, description="1=立即发布 0=保存草稿")


class NoticeQuery(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    notice_type: Optional[str] = None
    status: Optional[int] = Field(None, ge=1, le=3)
    keyword: Optional[str] = None


# =====================================================
# 制度文档
# =====================================================
class PolicyCreate(BaseModel):
    """发布/更新制度。"""
    doc_code: str = Field(..., max_length=32)
    category: str = Field(..., max_length=32)
    title: str = Field(..., max_length=256)
    version: str = Field("1.0", max_length=16)
    content: Optional[str] = None
    file_path: Optional[str] = Field(None, max_length=256)
    publish_date: Optional[date] = None
    expire_date: Optional[date] = None


class PolicyQuery(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    category: Optional[str] = None
    keyword: Optional[str] = None
    is_active: Optional[int] = Field(None, ge=0, le=1)
