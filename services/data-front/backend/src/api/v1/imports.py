"""绩效回传文件导入 API（CMS_V_BRXX / CMS_V_KSZS 月度 xlsx/csv）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request, UploadFile

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import NotFoundError, ValidationError, success
from ...database import db
from ...engine.file_importer import import_file
from ...sql import imports as import_sql
from ...sql import views as view_sql

router = APIRouter(prefix="/imports", tags=["文件导入"])

_ALLOWED_EXT = (".xlsx", ".csv")  # P3-1：openpyxl 不支持 .xls，不再放行
_MAX_SIZE = 50 * 1024 * 1024  # 50MB
_FORM_OVERHEAD = 2 * 1024 * 1024  # multipart 边界等表单开销余量


@router.get("")
async def list_imports(
    view_def_id: int | None = None,
    _: CurrentUser = Depends(require_permission("df:import:write")),
):
    rows = await import_sql.list_import_files(db, view_def_id)
    return success(data=[dict(r) for r in rows])


@router.post("/{view_code}")
async def upload_import(
    view_code: str,
    request: Request,
    file: UploadFile,
    user: CurrentUser = Depends(require_permission("df:import:write")),
):
    v = await import_sql.get_view_for_import(db, view_code.upper())
    if v is None:
        raise NotFoundError(f"视图 {view_code} 不存在")
    if v["sync_mode"] != "file_import":
        raise ValidationError(f"{view_code} 不是文件导入型接口（{v['sync_mode']}）")
    name = file.filename or ""
    if not name.lower().endswith(_ALLOWED_EXT):
        raise ValidationError("仅支持 xlsx/csv 文件")
    # P2-4：先按 Content-Length / file.size 预校验，避免超大文件先读满内存
    cl = request.headers.get("content-length")
    if cl and cl.isdigit() and int(cl) > _MAX_SIZE + _FORM_OVERHEAD:
        raise ValidationError("文件超过 50MB 上限")
    if file.size and file.size > _MAX_SIZE:
        raise ValidationError("文件超过 50MB 上限")
    content = await file.read()
    if len(content) > _MAX_SIZE:
        raise ValidationError("文件超过 50MB 上限")
    result = await import_file(dict(v), name, content, user.user_id)
    return success(data=result, message=f"导入完成：{result['status']}")
