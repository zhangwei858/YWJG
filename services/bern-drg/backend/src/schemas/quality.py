"""bern-drg 质量分析模块 Pydantic 模型。"""
from __future__ import annotations
from datetime import date
from typing import Optional
from pydantic import BaseModel, Field

class QualityIndicatorQuery(BaseModel):
    category: Optional[str] = None
    is_active: Optional[int] = Field(None, ge=0, le=1)

class QualityDataQuery(BaseModel):
    indicator_code: Optional[str] = None
    dept_id: Optional[int] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None

class QualityTrendQuery(BaseModel):
    indicator_code: str
    dept_id: Optional[int] = None
    months: int = Field(6, ge=1, le=24)

class QualityDeptSummaryQuery(BaseModel):
    indicator_code: Optional[str] = None
    dept_id: Optional[int] = None


class QualityDataCreate(BaseModel):
    """质量指标数据录入（POST /quality/data，对齐前端 createQualityData 入参）。

    dept_id 为空表示全院；quota.t_quota_qc_data 的唯一键含 dept_id 且
    NULL 不参与去重，故落库用 0 作"全院"哨兵值（与 quota 服务口径一致）。
    """
    indicator_code: str = Field(..., min_length=1, max_length=32, description="指标编码")
    dept_id: Optional[int] = Field(None, ge=0, description="科室ID；空=全院(0)")
    period_start: date = Field(..., description="周期开始 YYYY-MM-DD")
    period_end: date = Field(..., description="周期结束 YYYY-MM-DD")
    value: float = Field(..., description="指标值")
    unit: Optional[str] = Field(None, max_length=16, description="单位")
    source_note: Optional[str] = Field(None, max_length=500, description="数据来源说明")
