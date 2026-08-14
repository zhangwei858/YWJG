"""核心制度执行管理 Pydantic 模型。"""
from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


# =====================================================
# 执行记录
# =====================================================
class CoreSystemExecCreate(BaseModel):
    """创建核心制度执行记录。"""
    config_id: int = Field(..., description="core_system_config.id")
    dept_id: Optional[int] = None
    exec_date: date = Field(..., description="执行日期")
    executor_id: Optional[int] = None
    completion_rate: float = Field(0, ge=0, le=100, description="完成率（0-100）")
    issues: Optional[str] = None
    remark: Optional[str] = None


# =====================================================
# 配置更新
# =====================================================
class CoreSystemConfigUpdate(BaseModel):
    """更新核心制度配置。"""
    system_name: Optional[str] = None
    category: Optional[str] = None
    check_frequency: Optional[str] = None
    requirement: Optional[str] = None
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None


# =====================================================
# 查询参数
# =====================================================
class CoreSystemExecQuery(BaseModel):
    """执行记录查询。"""
    page: int = Field(1, ge=1)
    page_size: int = Field(10, ge=1, le=100)
    config_id: Optional[int] = None
    dept_id: Optional[int] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
