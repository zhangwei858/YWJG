"""字典管理和系统配置 Pydantic 模型。

设计稿第6轮 §三 API。
"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


# =====================================================
# 字典管理
# =====================================================
class DictItemCreate(BaseModel):
    """新增字典项。"""
    dict_code: str = Field(..., max_length=64)
    dict_value: str = Field(..., max_length=64)
    dict_label: str = Field(..., max_length=128)
    parent_code: Optional[str] = Field(None, max_length=64)
    sort_order: int = Field(0, ge=0)
    remark: Optional[str] = Field(None, max_length=256)


class DictItemUpdate(BaseModel):
    """更新字典项。"""
    dict_label: Optional[str] = Field(None, max_length=128)
    parent_code: Optional[str] = Field(None, max_length=64)
    sort_order: Optional[int] = Field(None, ge=0)
    remark: Optional[str] = Field(None, max_length=256)
    is_active: Optional[int] = Field(None, ge=0, le=1)


class DictItemOut(BaseModel):
    """字典项输出。"""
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
