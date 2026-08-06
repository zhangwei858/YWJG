"""资质授权 schemas。"""
from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


class CredentialTypeOut(BaseModel):
    id: int
    type_code: str
    type_name: str
    parent_code: Optional[str] = None
    required_title: Optional[str] = None
    need_training: int
    training_doc: Optional[str] = None
    validity_years: int
    auto_expire: int
    sort_order: int
    is_active: int


class CredentialTypeCreate(BaseModel):
    type_code: str = Field(..., max_length=32, description="类型代码")
    type_name: str = Field(..., max_length=64, description="类型名称")
    parent_code: Optional[str] = Field(None, max_length=32)
    required_title: Optional[str] = Field(None, max_length=16)
    need_training: int = Field(0, ge=0, le=1)
    training_doc: Optional[str] = Field(None, max_length=256)
    validity_years: int = Field(2, ge=1, le=10)
    auto_expire: int = Field(1, ge=0, le=1)
    sort_order: int = Field(0, ge=0)


class CredentialTypeUpdate(BaseModel):
    type_name: Optional[str] = Field(None, max_length=64)
    required_title: Optional[str] = Field(None, max_length=16)
    need_training: Optional[int] = Field(None, ge=0, le=1)
    training_doc: Optional[str] = Field(None, max_length=256)
    validity_years: Optional[int] = Field(None, ge=1, le=10)
    auto_expire: Optional[int] = Field(None, ge=0, le=1)
    sort_order: Optional[int] = Field(None, ge=0)
    is_active: Optional[int] = Field(None, ge=0, le=1)


class CredentialApply(BaseModel):
    """提交资质申请。"""
    physician_id: int = Field(..., description="医师ID")
    credential_type: str = Field(..., max_length=32, description="资质类型代码")
    credential_subtype: Optional[str] = Field(None, max_length=64)
    scope: Optional[str] = Field(None, max_length=256, description="授权范围")
    apply_reason: Optional[str] = Field(None, max_length=256)


class CredentialApprove(BaseModel):
    """审批处理。"""
    credential_id: int = Field(..., description="资质ID")
    action: str = Field(..., pattern="^(approve|reject)$", description="approve=通过 reject=拒绝")
    comment: Optional[str] = Field(None, max_length=256, description="审批意见")


class CredentialRevoke(BaseModel):
    """撤销资质。"""
    reason: str = Field(..., max_length=256, description="撤销原因")


class BatchRevokeReq(BaseModel):
    """批量撤销（离职联动）。"""
    physician_id: int = Field(..., description="医师ID")


class CredentialQuery(BaseModel):
    """资质列表查询。"""
    keyword: Optional[str] = None
    physician_id: Optional[int] = None
    credential_type: Optional[str] = None
    status: Optional[int] = Field(None, ge=0, le=4)
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)
