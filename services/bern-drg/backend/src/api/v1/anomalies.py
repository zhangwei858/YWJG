"""入组异常 API 路由。"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.anomaly import AnomalyHandle, AnomalyQuery
from ...services.anomaly_service import (
    get_anomaly_by_id,
    handle_anomaly_record,
    list_anomalies,
)

router = APIRouter(prefix="")
logger = logging.getLogger(__name__)


@router.get("/anomalies")
async def get_anomalies(
    anomaly_type: str | None = Query(None, description="异常类型"),
    status: int | None = Query(None, ge=0, le=3, description="状态"),
    drg_group: str | None = Query(None, description="DRG分组编码"),
    keyword: str | None = Query(None, max_length=64, description="病案号/患者姓名关键字"),
    discharge_from: str | None = Query(None, max_length=10, pattern=r"^\d{4}-\d{2}-\d{2}$", description="出院日期起（YYYY-MM-DD）"),
    discharge_to: str | None = Query(None, max_length=10, pattern=r"^\d{4}-\d{2}-\d{2}$", description="出院日期止（YYYY-MM-DD）"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(10, ge=1, le=100, description="每页条数"),
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """分页查询入组异常列表，支持按异常类型、状态、DRG分组、病案关键字、出院日期区间筛选。"""
    query = AnomalyQuery(
        page=page,
        page_size=page_size,
        anomaly_type=anomaly_type,
        status=status,
        drg_group=drg_group,
        keyword=keyword,
        discharge_from=discharge_from,
        discharge_to=discharge_to,
    )
    result = await list_anomalies(query)
    return success(result)


@router.get("/anomalies/{anomaly_id}")
async def get_anomaly(
    anomaly_id: int,
    user: CurrentUser = Depends(require_permission("drg:read")),
):
    """获取单条入组异常详情，含病例基本信息和处理记录。"""
    result = await get_anomaly_by_id(anomaly_id)
    return success(result)


@router.post("/anomalies/{anomaly_id}/handle")
async def post_handle_anomaly(
    anomaly_id: int,
    payload: AnomalyHandle,
    user: CurrentUser = Depends(require_permission("drg:write")),
):
    """处理入组异常：更新状态和处理备注。"""
    logger.info("处理异常 #%s by user=%s status=%s", anomaly_id, user.user_id, payload.status)
    result = await handle_anomaly_record(anomaly_id, payload, reviewer_id=user.user_id)
    return success(result, message="处理成功")
