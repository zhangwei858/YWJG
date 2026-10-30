"""病历内涵质控 API 路由。

融合 hospital-quality-platform 的 record_qc 模块。
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, field_validator

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import record_qc_service

router = APIRouter(prefix="/record-qc")


def _qc_date_or_raise(v: str) -> str:
    """QUOTA-015：`t_quota_rec_qc.qc_date` 是 DATE NOT NULL，而请求体只声明了 str + 一句
    "格式: YYYY-MM-DD" 描述。'2026-13-45' 这类值一路走到 INSERT，撞 MySQL 1292 冒成 500
    并把数据库原文透出。在入参层按声明格式校验，非法直接 422。
    """
    try:
        datetime.strptime(v, "%Y-%m-%d")
    except ValueError:
        raise ValueError("qc_date 格式必须为 YYYY-MM-DD") from None
    return v


class CaseCreate(BaseModel):
    """创建内涵质控任务请求体。"""
    department_id: int = Field(..., ge=1)
    patient_name: str = Field(..., max_length=64)
    record_type: str = Field(..., max_length=32)
    qc_type: str = Field(..., max_length=32)
    score: float = Field(..., ge=0, le=100)
    diagnosis_logic: float = Field(..., ge=0, le=100)
    treatment_rationality: float = Field(..., ge=0, le=100)
    record_timeliness: float = Field(..., ge=0, le=100)
    logic_consistency: float = Field(..., ge=0, le=100)
    defect_count: int = Field(0, ge=0)
    defects: str | None = None
    qc_person_id: int | None = None
    qc_date: str = Field(..., description="格式: YYYY-MM-DD")

    @field_validator("qc_date")
    @classmethod
    def _check_qc_date(cls, v: str) -> str:
        return _qc_date_or_raise(v)


class CaseUpdate(BaseModel):
    """更新内涵质控任务请求体。"""
    # QUOTA-012：department_id 与创建侧同约束（ge=1），否则 0/负数可以绕过存在性校验写进悬空归属
    department_id: int | None = Field(None, ge=1)
    patient_name: str | None = Field(None, max_length=64)
    record_type: str | None = Field(None, max_length=32)
    qc_type: str | None = Field(None, max_length=32)
    score: float | None = Field(None, ge=0, le=100)
    diagnosis_logic: float | None = Field(None, ge=0, le=100)
    treatment_rationality: float | None = Field(None, ge=0, le=100)
    record_timeliness: float | None = Field(None, ge=0, le=100)
    logic_consistency: float | None = Field(None, ge=0, le=100)
    defect_count: int | None = Field(None, ge=0)
    defects: str | None = None
    qc_person_id: int | None = None
    qc_date: str | None = None

    @field_validator("qc_date")
    @classmethod
    def _check_qc_date(cls, v: str | None) -> str | None:
        return v if v is None else _qc_date_or_raise(v)


@router.get("/stats")
async def get_stats(
    dept_id: int | None = Query(None, ge=1),
    qc_type: str | None = Query(None, max_length=32),
    status: str | None = Query(None, max_length=16),
    user: CurrentUser = Depends(require_permission("record_qc:read")),
):
    """内涵质控统计概览。"""
    result = await record_qc_service.get_stats(
        dept_id=dept_id,
        qc_type=qc_type,
        status=status,
    )
    return success(result)


@router.get("/cases")
async def list_cases(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    dept_id: int | None = Query(None, ge=1),
    qc_type: str | None = Query(None, max_length=32),
    status: str | None = Query(None, max_length=16),
    sort_field: str = Query("qc_date", regex="^(qc_date|score|diagnosis_logic|treatment_rationality|record_timeliness|logic_consistency)$"),
    sort_order: str = Query("DESC", regex="^(ASC|DESC)$"),
    user: CurrentUser = Depends(require_permission("record_qc:read")),
):
    """内涵质控病例分页列表（P0-D：姓名加密后不再提供姓名关键词检索）。"""
    result = await record_qc_service.list_cases(
        page=page,
        page_size=page_size,
        dept_id=dept_id,
        qc_type=qc_type,
        status=status,
        sort_field=sort_field,
        sort_order=sort_order,
    )
    return success(result)


@router.post("/cases")
async def create_case(
    req: CaseCreate,
    user: CurrentUser = Depends(require_permission("record_qc:write")),
):
    """创建内涵质控任务记录。"""
    result = await record_qc_service.create_case(
        department_id=req.department_id,
        patient_name=req.patient_name,
        record_type=req.record_type,
        qc_type=req.qc_type,
        score=req.score,
        diagnosis_logic=req.diagnosis_logic,
        treatment_rationality=req.treatment_rationality,
        record_timeliness=req.record_timeliness,
        logic_consistency=req.logic_consistency,
        defect_count=req.defect_count,
        defects=req.defects,
        qc_person_id=req.qc_person_id,
        qc_date=req.qc_date,
        created_by=user.user_id,
        org_id=user.org_id,
    )
    return success(result, "内涵质控任务创建成功")


@router.put("/cases/{case_id}")
async def update_case(
    case_id: int,
    req: CaseUpdate,
    user: CurrentUser = Depends(require_permission("record_qc:write")),
):
    """更新内涵质控任务记录。"""
    result = await record_qc_service.update_case(
        case_id=case_id,
        department_id=req.department_id,
        patient_name=req.patient_name,
        record_type=req.record_type,
        qc_type=req.qc_type,
        score=req.score,
        diagnosis_logic=req.diagnosis_logic,
        treatment_rationality=req.treatment_rationality,
        record_timeliness=req.record_timeliness,
        logic_consistency=req.logic_consistency,
        defect_count=req.defect_count,
        defects=req.defects,
        qc_person_id=req.qc_person_id,
        qc_date=req.qc_date,
        updated_by=user.user_id,
    )
    if not result:
        from ...core.exceptions import NotFoundError
        raise NotFoundError(f"内涵质控任务 {case_id} 不存在")
    return success(result, "内涵质控任务更新成功")


@router.delete("/cases/{case_id}")
async def delete_case(
    case_id: int,
    user: CurrentUser = Depends(require_permission("record_qc:write")),
):
    """软删除内涵质控任务记录。"""
    deleted = await record_qc_service.delete_case(case_id)
    if not deleted:
        from ...core.exceptions import NotFoundError
        raise NotFoundError(f"内涵质控任务 {case_id} 不存在")
    return success(None, "内涵质控任务已删除")
