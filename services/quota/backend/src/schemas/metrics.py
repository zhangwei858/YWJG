"""指标监控中心 Pydantic 模型：指标配置、指标数据、指标目标。"""
from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field

# 导向取值与前端 MetricsConfig.vue 的三选一下拉一致；落库列 t_quota_metric.direction
# （V5 迁移补列）。存量 NULL 由 metrics_service._direction() 按编码/名称推断兜底。
Direction = Literal["越高越好", "越低越好", "适中"]


# =====================================================
# 指标配置
# =====================================================
class MetricCreate(BaseModel):
    """创建指标配置。"""
    metric_code: str = Field(..., max_length=32, description="指标编码，唯一")
    metric_name: str = Field(..., max_length=128, description="指标名称")
    category: str = Field(..., description="分类：效率/质量/安全/药事/护理/服务")
    unit: str = Field(..., max_length=16, description="单位")
    direction: Direction = Field(..., description="导向：越高越好/越低越好/适中")
    description: Optional[str] = Field(None, description="指标说明（落 definition 列）")
    calculation_formula: Optional[str] = Field(None, description="计算公式（落 calculation_formula 列）")
    data_source: Optional[str] = Field(None, max_length=128)


class MetricUpdate(BaseModel):
    """更新指标配置（全部可选，只更新显式提交的字段）。"""
    metric_name: Optional[str] = Field(None, max_length=128)
    category: Optional[str] = None
    unit: Optional[str] = Field(None, max_length=16)
    direction: Optional[Direction] = None
    description: Optional[str] = Field(None, description="指标说明（落 definition 列）")
    calculation_formula: Optional[str] = None
    data_source: Optional[str] = Field(None, max_length=128)
    target_value: Optional[float] = Field(None, description="参考目标值（年度目标见 targets）")
    warning_low: Optional[float] = Field(None, description="预警带下限")
    warning_high: Optional[float] = Field(None, description="预警带上限")
    is_active: Optional[int] = Field(None, ge=0, le=1)



# =====================================================
# 指标数据
# =====================================================
class MetricDataCreate(BaseModel):
    """录入指标数据。"""
    metric_code: str = Field(..., max_length=32)
    dept_id: Optional[int] = Field(None, description="科室ID；不传=全院（落库哨兵 0）")
    period_start: date = Field(..., description="周期开始日期（须与 period_end 同属一个自然月）")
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
    dept_id: Optional[int] = Field(None, description="科室ID；不传=全院（落库哨兵 0）")
    year: int = Field(..., ge=2000, le=2100, description="目标年份")
    target_value: float = Field(..., description="目标值")
    warning_low: Optional[float] = Field(None, description="预警下限（落 passing_threshold）")
    warning_high: Optional[float] = Field(None, description="预警上限（落 excellent_threshold）")
    # is_national 已移除：t_quota_metric_tgt 无对应列（国考口径在 t_quota_ph_ind.is_national）


class MetricTargetUpdate(BaseModel):
    """更新指标目标。"""
    target_value: Optional[float] = None
    warning_low: Optional[float] = None
    warning_high: Optional[float] = None



# =====================================================
# 看板
# =====================================================
class DashboardQuery(BaseModel):
    """看板查询。"""
    dept_id: Optional[int] = None
