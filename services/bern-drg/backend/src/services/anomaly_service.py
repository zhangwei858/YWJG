"""入组异常 Service 层。"""
from __future__ import annotations

import logging

from ..core.exceptions import ConflictError
from ..database import db
from ..sql.anomalies import (
    ALLOWED_TRANSITIONS,
    STATUS_NAMES,
    apply_handle,
    get_anomaly,
    list_anomalies as list_anomalies_sql,
    lock_anomaly,
)
from ..schemas.anomaly import AnomalyHandle, AnomalyQuery

logger = logging.getLogger(__name__)


async def list_anomalies(query: AnomalyQuery, reviewer_id: int | None = None) -> dict:
    """分页查询异常列表，支持按异常类型、状态、DRG分组、病案关键字与出院日期区间筛选。"""
    return await list_anomalies_sql(
        anomaly_type=query.anomaly_type,
        status=query.status,
        drg_group=query.drg_group,
        page=query.page,
        page_size=query.page_size,
        keyword=query.keyword,
        discharge_from=query.discharge_from,
        discharge_to=query.discharge_to,
    )


async def get_anomaly_by_id(anomaly_id: int) -> dict:
    """获取单条异常详情。

    BERNDRG-011：改前这里 `except ValueError → NotFoundError`，把**任何** ValueError
    （脏文本 int() 崩溃、下游类型错误）都说成"记录不存在"，缺陷被伪装成 404。
    现在"不存在"由 SQL 层直接抛 `NotFoundError`，其余异常如实上抛给全局处理器。
    """
    return await get_anomaly(anomaly_id)


async def handle_anomaly_record(anomaly_id: int, payload: AnomalyHandle, reviewer_id: int) -> dict:
    """处理异常记录：整条路径一个事务（锁行 → 校验状态机 → 守卫写 → 读回）。

    BERNDRG-002：改前 UPDATE 先自动提交，提交后才读回校验，读侧一崩就被伪装成 404，
    而库里那行已经改完了——客户端看到"记录不存在"，数据却静默变更。
    BERNDRG-008：改前无前置状态约束，任何状态都能写任何状态，重复提交还会
    覆盖 reviewer/reviewed_at（留痕被抹掉）。
    """
    async with db.transaction():
        current = await lock_anomaly(anomaly_id)
        from_status = int(current["status"] or 0)

        if payload.status == from_status:
            # 幂等出口：同一状态重复提交不再落库，原始处理人与处理时间得以保留
            logger.info("异常 #%s 重复提交同状态 %s，按幂等处理", anomaly_id, from_status)
            return await get_anomaly(anomaly_id)

        if payload.status not in ALLOWED_TRANSITIONS.get(from_status, set()):
            raise ConflictError(
                f"不允许的状态转移：{STATUS_NAMES.get(from_status, from_status)}"
                f" → {STATUS_NAMES.get(payload.status, payload.status)}"
            )

        affected = await apply_handle(
            anomaly_id,
            payload.status,
            {from_status},  # 守卫写只认"我校验过的那个当前状态"，不是"允许去的状态集"
            payload.handle_remark,
            reviewer_id,
        )
        if affected == 0:
            # 锁行之后不该再发生，留作并发兜底；抛错即回滚，不产生半写
            raise ConflictError("异常状态已被其他请求更改，请刷新后重试")

        return await get_anomaly(anomaly_id)
