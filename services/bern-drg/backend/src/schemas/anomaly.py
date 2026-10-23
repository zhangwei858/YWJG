"""入组异常相关 Schema。"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class AnomalyQuery(BaseModel):
    page: int = Field(default=1, ge=1, description="页码")
    page_size: int = Field(default=10, ge=1, le=100, description="每页条数")
    anomaly_type: Optional[str] = Field(default=None, description="异常类型")
    status: Optional[int] = Field(default=None, ge=0, le=3, description="状态")
    drg_group: Optional[str] = Field(default=None, max_length=32, description="DRG分组编码")
    keyword: Optional[str] = Field(default=None, max_length=64, description="病案号/患者姓名关键字")
    discharge_from: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$", description="出院日期起（YYYY-MM-DD）")
    discharge_to: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$", description="出院日期止（YYYY-MM-DD）")


class AnomalyHandle(BaseModel):
    status: int = Field(..., ge=0, le=3, description="处理状态：0待处理 1处理中 2已解决 3关闭")
    handle_remark: Optional[str] = Field(default=None, max_length=500, description="处理备注")
