"""MDT 管理 Schema。"""
from __future__ import annotations

from datetime import datetime, date
from typing import Optional

from pydantic import BaseModel, Field


class MdtCreate(BaseModel):
    title: str = Field(..., max_length=255)
    disease_type: Optional[str] = Field(None, max_length=128)
    apply_dept_id: int
    apply_reason: str
    planned_time: Optional[datetime] = None
    location: Optional[str] = Field(None, max_length=255)


class MdtApprove(BaseModel):
    approved: bool
    comment: Optional[str] = None


class MdtMemberAdd(BaseModel):
    physician_id: int
    role: str = "专家"


class MdtComplete(BaseModel):
    conclusion: Optional[str] = None
    follow_up_date: Optional[date] = None
    follow_up_result: Optional[str] = None
