"""科室 Schema。"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class DepartmentBase(BaseModel):
    dept_code: str = Field(..., max_length=32)
    dept_name: str = Field(..., max_length=128)
    parent_id: Optional[int] = None
    category: str = Field("clinical", max_length=32, description="clinical/admin")
    sort_order: int = Field(0, ge=0)
    contact_phone: Optional[str] = Field(None, max_length=32)
    contact_person: Optional[str] = Field(None, max_length=64)
    status: int = Field(1, ge=0, le=2)


class DepartmentCreate(DepartmentBase):
    pass


class DepartmentUpdate(BaseModel):
    dept_name: Optional[str] = None
    parent_id: Optional[int] = None
    category: Optional[str] = None
    sort_order: Optional[int] = None
    contact_phone: Optional[str] = None
    contact_person: Optional[str] = None
    status: Optional[int] = Field(None, ge=0, le=2)


class DepartmentOut(DepartmentBase):
    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class DepartmentTreeNode(DepartmentOut):
    """科室树节点。"""

    children: list["DepartmentTreeNode"] = []
    physician_count: int = 0


class DepartmentPhysicianSummary(BaseModel):
    """科室医师统计。"""

    dept_id: int
    dept_code: str
    dept_name: str
    active_physician_count: int
    director_count: int
    attending_count: int
    resident_count: int
