"""医师 Schema。"""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field


class EducationBase(BaseModel):
    education_level: str = Field(..., max_length=32, description="学历")
    school: str = Field(..., max_length=128, description="学校")
    major: Optional[str] = Field(None, max_length=128)
    degree: Optional[str] = Field(None, max_length=32)
    start_date: Optional[date] = None
    graduate_date: Optional[date] = None
    is_primary: int = Field(0, ge=0, le=1, description="是否最高学历 1=是 0=否")


class EducationCreate(EducationBase):
    pass


class EducationUpdate(EducationBase):
    pass


class EducationOut(EducationBase):
    id: int
    physician_id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class PhysicianBase(BaseModel):
    practitioner_no: str = Field(..., max_length=32, description="执业证号")
    name: str = Field(..., min_length=1, max_length=64)
    gender: int = Field(..., ge=1, le=2, description="1=男 2=女")
    birth_date: Optional[date] = None
    dept_id: int
    title_code: Optional[str] = Field(None, max_length=16)
    title_name: Optional[str] = Field(None, max_length=64)
    practice_category: Optional[str] = Field(None, max_length=16)
    practice_scope: Optional[str] = Field(None, max_length=256)
    practice_location: Optional[str] = Field(None, max_length=128)
    photo_url: Optional[str] = Field(None, max_length=256)
    hire_date: date
    phone: Optional[str] = Field(None, max_length=20)
    id_card: Optional[str] = Field(None, max_length=18)


class PhysicianCreate(PhysicianBase):
    physician_code: Optional[str] = Field(None, max_length=32, description="留空则自动生成")
    education: Optional[list[EducationCreate]] = None


class PhysicianUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=64)
    gender: Optional[int] = Field(None, ge=1, le=2)
    birth_date: Optional[date] = None
    dept_id: Optional[int] = None
    title_code: Optional[str] = None
    title_name: Optional[str] = None
    practice_category: Optional[str] = None
    practice_scope: Optional[str] = None
    practice_location: Optional[str] = None
    photo_url: Optional[str] = None
    hire_date: Optional[date] = None
    # P3-07: 补长度上限，防止超长明文进入 AES 加密列（口径与 PhysicianCreate 一致）
    phone: Optional[str] = Field(None, max_length=16)
    id_card: Optional[str] = Field(None, max_length=20)


class PhysicianStatusChange(BaseModel):
    new_status: int = Field(..., ge=1, le=4, description="1=在职 2=离职 3=休假 4=停职")
    reason: Optional[str] = Field(None, max_length=256)


class TitleChangeCreate(BaseModel):
    """职称变更申请。"""
    new_title_code: str = Field(..., max_length=16, description="新职称代码")
    new_title_name: str = Field(..., max_length=64, description="新职称名称")
    change_reason: Optional[str] = Field(None, max_length=256, description="变更原因")


class PhysicianOut(BaseModel):
    id: int
    physician_code: str
    practitioner_no: str
    name: str
    gender: int
    gender_text: Optional[str] = None
    birth_date: Optional[date] = None
    dept_id: Optional[int] = None
    dept_code: Optional[str] = None
    dept_name: Optional[str] = None
    title_code: Optional[str] = None
    title_name: Optional[str] = None
    practice_category: Optional[str] = None
    practice_scope: Optional[str] = None
    practice_location: Optional[str] = None
    photo_url: Optional[str] = None
    status: int
    status_text: Optional[str] = None
    hire_date: Optional[date] = None
    leave_date: Optional[date] = None
    phone: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class PhysicianDetail(PhysicianOut):
    education: list[EducationOut] = []
    title_change_count_this_year: int = 0


class PhysicianListQuery(BaseModel):
    keyword: Optional[str] = Field(None, description="姓名/工号/执业证号模糊")
    dept_id: Optional[int] = None
    title_code: Optional[str] = None
    status: Optional[int] = Field(None, ge=1, le=4)
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=500)
