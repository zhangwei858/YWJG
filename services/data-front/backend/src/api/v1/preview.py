"""ods 数据预览 API（表白名单 + 列投影 + 敏感列脱敏）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import ValidationError, success
from ...database import db
from ...sql import preview as preview_sql

router = APIRouter(prefix="/preview", tags=["数据预览"])


@router.get("/tables")
async def list_tables(_: CurrentUser = Depends(require_permission("df:monitor:read"))):
    return success(data=[dict(r) for r in await preview_sql.list_preview_tables(db)])


@router.get("/{table_name}")
async def preview_table(
    table_name: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    _: CurrentUser = Depends(require_permission("df:monitor:read")),
):
    if table_name not in preview_sql.PREVIEWABLE:
        raise ValidationError("该表不在预览白名单内")
    offset = (page - 1) * page_size
    if offset > preview_sql.PREVIEW_MAX_OFFSET:
        raise ValidationError(
            f"预览最多翻到第 {preview_sql.PREVIEW_MAX_OFFSET} 行，更深的翻页没有排查价值"
        )

    columns, total_columns = await preview_sql.preview_columns(db, table_name)
    rows = await preview_sql.preview_rows(
        db, table_name, columns, offset=offset, limit=page_size
    )
    total = await preview_sql.count_rows(db, table_name)
    type_by_col = {c["column_name"]: c["data_type"] for c in columns}
    masked = [
        {k: preview_sql.mask_value(k, v, type_by_col.get(k)) for k, v in dict(r).items()}
        for r in rows
    ]
    return success(data={
        "total": total,
        "page": page,
        "page_size": page_size,
        "rows": masked,
        "columns": [c["column_name"] for c in columns],
        "total_columns": total_columns,
        "columns_truncated": total_columns > len(columns),
    })
