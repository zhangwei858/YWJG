"""认证相关 Schema。"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64, description="用户名")
    password: str = Field(..., min_length=1, max_length=128, description="密码")


class UserInfo(BaseModel):
    id: int
    username: str
    real_name: str
    role_code: str
    role_name: str
    permissions: list[str]
    dept_id: Optional[int] = None
    dept_name: Optional[str] = None
    need_change_password: bool = False
    # 多机构支持
    org_id: Optional[int] = None
    org_name: Optional[str] = None
    org_level: Optional[str] = None
    org_type: Optional[str] = None
    org_bed_count: Optional[int] = None
    org_logo_url: Optional[str] = None


class LoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int
    user: UserInfo


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., description="刷新令牌")


class RefreshResponse(BaseModel):
    access_token: str
    refresh_token: str = Field(..., description="轮换后的新刷新令牌（旧 token 立即作废）")
    token_type: str = "Bearer"
    expires_in: int
