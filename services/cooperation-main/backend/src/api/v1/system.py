"""系统配置 API 路由（只读：配置修改统一走 uaca-pre 的 `/api/v1/uaca/system/configs`）。

cooperation-main 服务 - 系统配置查询
所有 SQL 走原生参数化查询，禁止 ORM。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...services import config_service

router = APIRouter(prefix="/system")


@router.get("/configs")
async def list_configs(
    category: str | None = Query(None, description="按类别筛选"),
    user: CurrentUser = Depends(require_permission("system:config:read")),
):
    """配置列表。"""
    result = await config_service.list_configs(category=category)
    return success(result)
