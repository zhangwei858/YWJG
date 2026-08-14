"""委员会管理 Pydantic 模型。"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class CommitteeCreate(BaseModel):
    """创建委员会。"""
    committee_code: str = Field(..., max_length=32)
    committee_name: str = Field(..., max_length=128)
    committee_type: str = Field("学术", max_length=64, description="学术/伦理/药事/医疗质量/其他")
    description: Optional[str] = Field(None, description="委员会描述")
    chair_id: Optional[int] = Field(None, description="主任委员（医师）ID")
    meeting_cycle: str = Field("quarterly", max_length=32, description="monthly/quarterly/annual")
    quorum_count: int = Field(3, ge=1, description="法定人数")


class CommitteeUpdate(BaseModel):
    """更新委员会。"""
    committee_name: Optional[str] = Field(None, max_length=128)
    status: Optional[int] = Field(None, ge=0, le=1)
    chair_id: Optional[int] = None
    members: Optional[list[dict[str, Any]]] = None


class CommitteeQuery(BaseModel):
    """列表查询。"""
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    committee_type: Optional[str] = None
    keyword: Optional[str] = None


# =====================================================
# 委员会会议
# =====================================================
class CommitteeMeetingCreate(BaseModel):
    """创建会议记录。"""
    meeting_no: str = Field(..., max_length=32)
    title: str = Field(..., max_length=256)
    meeting_date: date = Field(...)
    meeting_type: str = Field("regular", max_length=32, description="regular/special")
    location: Optional[str] = Field(None, max_length=256)
    attendees: list[dict[str, Any]] = Field(default_factory=list)
    agenda: Optional[str] = Field(None, description="议程")
    minutes: Optional[str] = Field(None, description="会议纪要")
    decisions: Optional[str] = Field(None, description="决议事项")


class CommitteeMeetingQuery(BaseModel):
    """列表查询。"""
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    meeting_type: Optional[str] = None
    keyword: Optional[str] = None
