"""入组异常 Service 层。"""
from __future__ import annotations

import logging

from ..core.exceptions import NotFoundError
from ..database import db
from ..sql.anomalies import get_anomaly, handle_anomaly, list_anomalies as list_anomalies_sql
from ..schemas.anomaly import AnomalyHandle, AnomalyQuery

logger = logging.getLogger(__name__)


async def list_anomalies(query: AnomalyQuery, reviewer_id: int | None = None) -> dict:
    """分页查询异常列表，支持按异常类型、状态、DRG分组、病案号/姓名关键词、入院日期筛选。"""
    return await list_anomalies_sql(
        anomaly_type=query.anomaly_type,
        status=query.status,
        drg_group=query.drg_group,
        page=query.page,
        page_size=query.page_size,
        keyword=query.keyword,
        start_date=query.start_date,
        end_date=query.end_date,
    )


async def get_anomaly_by_id(anomaly_id: int) -> dict:
    """获取单条异常详情。"""
    try:
        return await get_anomaly(anomaly_id)
    except ValueError:
        raise NotFoundError(f"异常记录不存在，ID: {anomaly_id}")


async def handle_anomaly_record(anomaly_id: int, payload: AnomalyHandle, reviewer_id: int) -> dict:
    """处理异常记录，更新状态和处理备注。"""
    try:
        return await handle_anomaly(anomaly_id, payload.status, payload.handle_remark, reviewer_id)
    except ValueError:
        raise NotFoundError(f"异常记录不存在，ID: {anomaly_id}")
