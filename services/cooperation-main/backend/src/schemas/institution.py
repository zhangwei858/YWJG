"""机构相关 Schema。"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class InstitutionBase(BaseModel):
    org_code: str = Field(..., min_length=1, max_length=32)
    org_name: str = Field(..., min_length=1, max_length=128)
    org_level: Optional[str] = Field(None, max_length=32)
    org_type: str = Field("hospital", max_length=32)
    bed_count: int = Field(0, ge=0)
    contact_phone: Optional[str] = Field(None, max_length=32)
    address: Optional[str] = Field(None, max_length=256)
    logo_url: Optional[str] = Field(None, max_length=256)
    status: int = Field(1, ge=0, le=1)


class InstitutionCreate(InstitutionBase):
    pass


class InstitutionUpdate(BaseModel):
    org_name: Optional[str] = Field(None, max_length=128)
    org_level: Optional[str] = Field(None, max_length=32)
    org_type: Optional[str] = Field(None, max_length=32)
    bed_count: Optional[int] = Field(None, ge=0)
    contact_phone: Optional[str] = Field(None, max_length=32)
    address: Optional[str] = Field(None, max_length=256)
    logo_url: Optional[str] = Field(None, max_length=256)
    status: Optional[int] = Field(None, ge=0, le=1)


class InstitutionInfo(InstitutionBase):
    id: int
    user_count: int = 0
    created_at: str
    updated_at: str

    model_config = {"from_attributes": True}
