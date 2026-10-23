"""绩效回传文件导入 API（CMS_V_BRXX / CMS_V_KSZS 月度 xlsx/csv）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, UploadFile

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import NotFoundError, ValidationError, success
from ...database import db
from ...engine.file_importer import import_file
from ...sql import views as view_sql

router = APIRouter(prefix="/imports", tags=["文件导入"])

# DF-016：`.xls`（BIFF 老格式）openpyxl 读不了、仓库也没有 xlrd，原先挂在白名单里
# 等于"允许上传、必然失败"。需要导入请在 Excel 里另存为 xlsx。
_ALLOWED_EXT = (".xlsx", ".csv")
_MAX_SIZE = 50 * 1024 * 1024  # 50MB
_READ_CHUNK = 1024 * 1024


@router.get("")
async def list_imports(
    view_def_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    _: CurrentUser = Depends(require_permission("df:import:write")),
):
    # DF-025：改前硬编码 LIMIT 200，第 201 条导入记录在界面上永远看不到，
    # 也不告诉用户被截断了；现 offset + total 与批次列表同款契约
    total = await db.fetchval(
        """
        SELECT COUNT(*) FROM datafront.df_import_file f
        WHERE ($1 IS NULL OR f.view_def_id = $1)
        """,
        view_def_id,
    )
    rows = await db.fetch(
        """
        SELECT f.id, f.view_def_id, v.view_code, v.view_name, f.file_name,
               f.status, f.error_msg, f.batch_id, f.created_at
        FROM datafront.df_import_file f
        JOIN datafront.df_view_def v ON v.id = f.view_def_id
        WHERE ($1 IS NULL OR f.view_def_id = $1)
        ORDER BY f.id DESC LIMIT $2 OFFSET $3
        """,
        view_def_id, page_size, (page - 1) * page_size,
    )
    return success(data={
        "total": int(total or 0), "page": page, "page_size": page_size,
        "items": [dict(r) for r in rows],
    })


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
        raise ValidationError("仅支持 xlsx / csv 文件（.xls 老格式请另存为 xlsx）")
    # DF-009：改前先 `await file.read()` 把整份文件吃进内存，再判 50MB 上限——
    # 超限请求已经打满内存了才被告知拒绝。边读边判，超限立即断开。
    if (file.size or 0) > _MAX_SIZE:
        raise ValidationError("文件超过 50MB 上限")
    content = await _read_capped(file)
    result = await import_file(dict(v), name, content, user.user_id)
    return success(data=result, message=f"导入完成：{result['status']}")


async def _read_capped(file: UploadFile) -> bytes:
    buf = bytearray()
    while True:
        piece = await file.read(_READ_CHUNK)
        if not piece:
            break
        buf += piece
        if len(buf) > _MAX_SIZE:
            raise ValidationError("文件超过 50MB 上限")
    return bytes(buf)
