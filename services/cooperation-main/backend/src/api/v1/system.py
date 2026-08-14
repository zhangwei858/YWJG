"""系统配置 API 路由。

cooperation-main 服务 - 系统配置管理
所有 SQL 走原生参数化查询，禁止 ORM。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import config_service

router = APIRouter(prefix="/system")


class ConfigUpdateReq(BaseModel):
    """更新配置请求。"""
    config_value: str = Field(..., min_length=1, description="配置值")


@router.get("/configs")
async def list_configs(
    category: str | None = Query(None, description="按类别筛选"),
    user: CurrentUser = Depends(require_permission("system:config:read")),
):
    """配置列表。"""
    result = await config_service.list_configs(category=category)
    return success(result)


@router.put("/configs/{key}")
async def update_config(
    key: str,
    req: ConfigUpdateReq,
    user: CurrentUser = Depends(require_permission("system:config:write")),
):
    """更新配置。"""
    result = await config_service.update_config(key, req.config_value, user.user_id)
    return success(result, "配置已更新")
