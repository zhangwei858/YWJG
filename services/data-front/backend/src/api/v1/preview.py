"""ods 数据预览 API（表白名单 + 敏感列脱敏）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import NotFoundError, ValidationError, success
from ...database import db
from ...sql import preview as preview_sql

router = APIRouter(prefix="/preview", tags=["数据预览"])


@router.get("/tables")
async def list_tables(_: CurrentUser = Depends(require_permission("df:monitor:read"))):
    return success(data=[dict(r) for r in await preview_sql.list_preview_tables(db)])


@router.get("/{table_name}")
async def preview_table(
    table_name: str,
    page: int = 1,
    page_size: int = 50,
    _: CurrentUser = Depends(require_permission("df:monitor:read")),
):
    if table_name not in preview_sql.PREVIEWABLE:
        raise ValidationError("该表不在预览白名单内")
    if page < 1 or page_size < 1 or page_size > 200:
        raise ValidationError("page/page_size 参数非法")
    rows = await preview_sql.preview_rows(
        db, table_name, page=page, page_size=page_size
    )
    total = await preview_sql.count_rows(db, table_name)
    masked = [
        {k: preview_sql.mask_value(k, v) for k, v in dict(r).items()} for r in rows
    ]
    return success(data={"total": total, "page": page, "rows": masked})
