"""指标监控中心 Pydantic 模型：指标配置、指标数据、指标目标。"""
from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


# =====================================================
# 指标配置
# =====================================================
class MetricCreate(BaseModel):
    """创建指标配置。"""
    metric_code: str = Field(..., max_length=32, description="指标编码，唯一")
    metric_name: str = Field(..., max_length=128, description="指标名称")
    category: str = Field(..., description="分类：效率/质量/安全/药事/护理/服务")
    unit: str = Field(..., max_length=16, description="单位")
    direction: str = Field(..., description="导向：越高越好/越低越好/适中")
    description: Optional[str] = None
    data_source: Optional[str] = Field(None, max_length=128)


class MetricUpdate(BaseModel):
    """更新指标配置。

    P2-2：补 target_value/warning_low/warning_high（原 schema 缺失导致
    service 硬编码 None）；service 按 model_fields_set 精确更新，未传不动。
    """
    metric_name: Optional[str] = Field(None, max_length=128)
    category: Optional[str] = None
    unit: Optional[str] = Field(None, max_length=16)
    direction: Optional[str] = None
    description: Optional[str] = None
    target_value: Optional[float] = None
    warning_low: Optional[float] = None
    warning_high: Optional[float] = None
    is_active: Optional[int] = Field(None, ge=0, le=1)


# =====================================================
# 指标数据
# =====================================================
class MetricDataCreate(BaseModel):
    """录入指标数据。"""
    metric_code: str = Field(..., max_length=32)
    dept_id: Optional[int] = Field(None, description="科室ID，null表示全院")
    period_start: date = Field(..., description="周期开始日期")
    period_end: date = Field(..., description="周期结束日期")
    value: float = Field(..., description="指标值")
    source: Optional[str] = Field(None, max_length=64)
    remark: Optional[str] = None


class MetricDataQuery(BaseModel):
    """指标数据查询。"""
    metric_code: Optional[str] = None
    dept_id: Optional[int] = None
    category: Optional[str] = None
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)


# =====================================================
# 指标目标
# =====================================================
class MetricTargetCreate(BaseModel):
    """创建指标目标。"""
    metric_code: str = Field(..., max_length=32)
    dept_id: Optional[int] = Field(None, description="科室ID，null表示全院")
    year: int = Field(..., ge=2000, le=2100, description="目标年份")
    target_value: float = Field(..., description="目标值")
    warning_low: Optional[float] = Field(None, description="预警下限")
    warning_high: Optional[float] = Field(None, description="预警上限")
    is_national: bool = Field(False, description="是否国考指标")


class MetricTargetUpdate(BaseModel):
    """更新指标目标。"""
    target_value: Optional[float] = None
    warning_low: Optional[float] = None
    warning_high: Optional[float] = None
    is_national: Optional[bool] = None


# =====================================================
# 看板
# =====================================================
class DashboardQuery(BaseModel):
    """看板查询。"""
    dept_id: Optional[int] = None
