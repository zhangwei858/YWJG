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


class UserUpdate(BaseModel):
    real_name: Optional[str] = Field(None, max_length=64)
    role_id: Optional[int] = None
    dept_id: Optional[int] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    physician_id: Optional[int] = None


class UserStatusChange(BaseModel):
    status: int = Field(..., ge=0, le=2, description="1=启用 0=禁用 2=锁定")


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


class PasswordChange(BaseModel):
    old_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=64)
