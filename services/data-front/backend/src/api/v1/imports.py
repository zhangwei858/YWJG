"""绩效回传文件导入 API（CMS_V_BRXX / CMS_V_KSZS 月度 xlsx/csv）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, UploadFile

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import NotFoundError, ValidationError, success
from ...database import db
from ...engine.file_importer import import_file
from ...sql import views as view_sql

router = APIRouter(prefix="/imports", tags=["文件导入"])

_ALLOWED_EXT = (".xlsx", ".xls", ".csv")
_MAX_SIZE = 50 * 1024 * 1024  # 50MB


@router.get("")
async def list_imports(
    view_def_id: int | None = None,
    _: CurrentUser = Depends(require_permission("df:import:write")),
):
    rows = await db.fetch(
        """
        SELECT f.id, f.view_def_id, v.view_code, v.view_name, f.file_name,
               f.status, f.error_msg, f.batch_id, f.created_at
        FROM datafront.df_import_file f
        JOIN datafront.df_view_def v ON v.id = f.view_def_id
        WHERE ($1::bigint IS NULL OR f.view_def_id = $1)
        ORDER BY f.id DESC LIMIT 200
        """,
        view_def_id,
    )
    return success(data=[dict(r) for r in rows])


@router.post("/{view_code}")
async def upload_import(
    view_code: str,
    file: UploadFile,
    user: CurrentUser = Depends(require_permission("df:import:write")),
):
    v = await db.fetchrow(
        "SELECT id, view_code, view_name, sync_mode, uniq_field, target_table "
        "FROM datafront.df_view_def WHERE view_code=$1",
        view_code.upper(),
    )
    if v is None:
        raise NotFoundError(f"视图 {view_code} 不存在")
    if v["sync_mode"] != "file_import":
        raise ValidationError(f"{view_code} 不是文件导入型接口（{v['sync_mode']}）")
    name = file.filename or ""
    if not name.lower().endswith(_ALLOWED_EXT):
        raise ValidationError("仅支持 xlsx/xls/csv 文件")
    content = await file.read()
    if len(content) > _MAX_SIZE:
        raise ValidationError("文件超过 50MB 上限")
    result = await import_file(dict(v), name, content, user.user_id)
    return success(data=result, message=f"导入完成：{result['status']}")
