"""风险预警模块 Pydantic 模型。"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


# =====================================================
# 预警规则
# =====================================================
class RiskRuleCreate(BaseModel):
    """创建预警规则。"""
    rule_code: str = Field(..., max_length=32, description="规则唯一编码")
    rule_name: str = Field(..., max_length=128, description="规则名称")
    rule_category: str = Field("quality", max_length=32, description="规则类别")
    trigger_condition: dict = Field(..., description="触发条件(JSONB)")
    alert_level: int = Field(1, ge=1, le=3, description="预警级别:1低 2中 3高")
    notify_roles: list[str] = Field(default_factory=lambda: ["admin"], description="通知角色列表")
    is_active: int = Field(1, ge=0, le=1, description="1启用 0禁用")


class RiskRuleUpdate(BaseModel):
    """更新预警规则。"""
    rule_name: Optional[str] = Field(None, max_length=128)
    trigger_condition: Optional[dict] = None
    alert_level: Optional[int] = Field(None, ge=1, le=3)
    notify_roles: Optional[list[str]] = None
    is_active: Optional[int] = Field(None, ge=0, le=1)


class RiskRuleQuery(BaseModel):
    """规则列表查询。"""
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=500)
    rule_category: Optional[str] = None
    is_active: Optional[int] = None


# =====================================================
# 预警记录
# =====================================================
class RiskAlertQuery(BaseModel):
    """预警记录查询。"""
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=500)
    rule_id: Optional[int] = None
    status: Optional[int] = None
    alert_level: Optional[int] = None


class RiskAlertHandle(BaseModel):
    """处理预警记录。"""
    handle_note: str = Field("", max_length=512, description="处理备注")
