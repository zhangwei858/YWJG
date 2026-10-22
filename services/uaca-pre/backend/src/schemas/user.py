"""用户 Schema。"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class UserBase(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    real_name: str = Field(..., min_length=1, max_length=64)
    role_id: int
    dept_id: Optional[int] = None
    phone: Optional[str] = Field(None, max_length=20)
    email: Optional[str] = Field(None, max_length=128)
    physician_id: Optional[int] = None


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=64)
    id_card: Optional[str] = Field(None, max_length=18)
    org_id: Optional[int] = Field(None, description="所属机构ID，缺省继承操作人机构")


class UserUpdate(BaseModel):
    real_name: Optional[str] = Field(None, max_length=64)
    role_id: Optional[int] = None
    dept_id: Optional[int] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    physician_id: Optional[int] = None


class UserStatusChange(BaseModel):
    status: int = Field(..., ge=0, le=1, description="1=启用 0=禁用（锁定由系统按失败次数自动管理）")


class UserOut(BaseModel):
    id: int
    username: str
    real_name: str
    role_id: int
    role_code: Optional[str] = None
    role_name: Optional[str] = None
    dept_id: Optional[int] = None
    dept_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    status: int
    last_login_at: Optional[datetime] = None
    password_expired_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
