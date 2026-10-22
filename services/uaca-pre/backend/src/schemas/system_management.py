"""字典管理和系统配置 Pydantic 模型。"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class DictItemCreate(BaseModel):
    dict_code: str = Field(..., min_length=1, max_length=64)
    dict_value: str = Field(..., min_length=1, max_length=64)
    dict_label: str = Field(..., min_length=1, max_length=128)
    parent_code: Optional[str] = Field(None, max_length=64)
    sort_order: int = Field(0, ge=0)
    remark: Optional[str] = Field(None, max_length=256)


class DictItemUpdate(BaseModel):
    dict_label: Optional[str] = Field(None, max_length=128)
    # UACA-023：前端编辑态允许修改字典值，后端补齐契约（更新时校验唯一性）
    dict_value: Optional[str] = Field(None, min_length=1, max_length=64)
    parent_code: Optional[str] = Field(None, max_length=64)
    sort_order: Optional[int] = Field(None, ge=0)
    remark: Optional[str] = Field(None, max_length=256)
    is_active: Optional[int] = Field(None, ge=0, le=1)


class DictItemOut(BaseModel):
    id: int
    dict_code: str
    dict_value: str
    dict_label: str
    parent_code: Optional[str]
    sort_order: int
    is_active: int
    remark: Optional[str]
    created_at: Optional[str]
    updated_at: Optional[str]
