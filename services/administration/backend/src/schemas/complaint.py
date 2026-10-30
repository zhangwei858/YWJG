"""医疗纠纷管理 Schema。

对应数据库表 t_admin_complaint / t_admin_complaint_xfer。
"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class ComplaintCreate(BaseModel):
    """创建医疗纠纷记录。"""

    title: str = Field(..., max_length=255)
    complainant_name: Optional[str] = Field(None, max_length=128)
    # P2-5：敏感字段入参，服务层 AES 加密落 *_encrypted 列
    complainant_phone: Optional[str] = Field(None, max_length=20, description="投诉人手机号（加密存储）")
    patient_id_card: Optional[str] = Field(None, max_length=20, description="患者身份证号（加密存储）")
    complaint_type: str = Field("其他", max_length=64)
    dept_id: Optional[int] = None
    involved_physician_id: Optional[int] = None
    severity_level: int = Field(2, ge=1, le=3)
    description: Optional[str] = None


class ComplaintUpdate(BaseModel):
    """更新医疗纠纷记录。"""

    title: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    complainant_phone: Optional[str] = Field(None, max_length=20, description="投诉人手机号（加密存储）")
    patient_id_card: Optional[str] = Field(None, max_length=20, description="患者身份证号（加密存储）")
    status: Optional[int] = Field(None, ge=0, le=3)
    severity_level: Optional[int] = Field(None, ge=1, le=3)
    handler_id: Optional[int] = None


class ComplaintTransfer(BaseModel):
    """转办申请。"""

    to_dept_id: int
    to_handler_id: Optional[int] = None
    reason: Optional[str] = None


class ComplaintQuery(BaseModel):
    """列表查询参数。"""

    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    status: Optional[int] = None
    complaint_type: Optional[str] = None
    dept_id: Optional[int] = None
