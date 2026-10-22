"""Dashboard 模块 Pydantic 模型：工作台概览/待办/预警/快捷入口。

设计稿第5轮 §三 Dashboard API。
"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class DashboardOverviewQuery(BaseModel):
    """工作台概览查询。"""
    dept_id: Optional[int] = None


class PendingTaskQuery(BaseModel):
    """待办事项查询。"""
    task_type: Optional[str] = Field(None, description="approval/supervision/incident/credential")
    status: Optional[int] = None
    limit: int = Field(10, ge=1, le=50)


class AlertQuery(BaseModel):
    """预警通知查询。"""
    alert_type: Optional[str] = Field(None, description="credential/incident/supervision")
    severity: Optional[str] = Field(None, description="expired/urgent/warning/notice")
    limit: int = Field(10, ge=1, le=50)


class GlobalSearchQuery(BaseModel):
    """全局搜索查询。"""
    keyword: str = Field(..., min_length=1, max_length=64, description="搜索关键词")
    category: Optional[str] = Field(None, description="physician/department/policy/all")
    limit: int = Field(10, ge=1, le=50)
