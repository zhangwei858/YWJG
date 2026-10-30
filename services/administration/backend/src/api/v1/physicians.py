"""医师管理 API（含导入导出）。"""
from __future__ import annotations

import io

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import StreamingResponse

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.physician import (
    PhysicianCreate,
    PhysicianListQuery,
    PhysicianStatusChange,
    PhysicianUpdate,
    TitleChangeCreate,
)
from ...services import physician_service

router = APIRouter(prefix="/physicians")

# P2-2：导入大小限制（10MB）与扩展名白名单
MAX_IMPORT_BYTES = physician_service.MAX_IMPORT_BYTES
ALLOWED_IMPORT_SUFFIXES = physician_service.ALLOWED_IMPORT_SUFFIXES


@router.get("")
async def list_physicians(
    user: CurrentUser = Depends(require_permission("t_admin_physician:read")),
    keyword: str | None = None,
    dept_id: int | None = None,
    title_code: str | None = None,
    status: int | None = Query(None, ge=1, le=4),
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(20, ge=1, le=500),
):
    q = PhysicianListQuery(
        keyword=keyword, dept_id=dept_id, title_code=title_code,
        status=status, page=page, page_size=page_size,
    )
    return success(await physician_service.list_physicians(q, user.org_id))


@router.post("")
async def create_physician(
    req: PhysicianCreate,
    user: CurrentUser = Depends(require_permission("t_admin_physician:create")),
):
    result = await physician_service.create_physician(req, user.user_id, user.org_id)
    return success(result.model_dump(), "创建成功")


# =====================================================
# 导入导出（必须在 /{physician_id} 之前注册，避免被路径参数捕获）
# =====================================================
@router.post("/import")
async def import_physicians(
    file: UploadFile = File(..., description="Excel 文件（.xlsx，≤10MB）"),
    user: CurrentUser = Depends(require_permission("t_admin_physician:import")),
):
    """Excel 批量导入医师。"""
    # P2-2：大小与扩展名预校验（file.size 缺失时以读入后字节数兜底）
    filename = file.filename or ""
    suffix = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
    if suffix not in ALLOWED_IMPORT_SUFFIXES:
        from ...core.exceptions import ValidationError
        raise ValidationError("仅支持 .xlsx 文件导入")
    if file.size is not None and file.size > MAX_IMPORT_BYTES:
        from ...core.exceptions import ValidationError
        raise ValidationError("导入文件超过 10MB 限制")
    file_bytes = await file.read()
    if len(file_bytes) > MAX_IMPORT_BYTES:
        from ...core.exceptions import ValidationError
        raise ValidationError("导入文件超过 10MB 限制")
    result = await physician_service.import_physicians(file_bytes, user.user_id, user.org_id)
    return {"code": 200, "message": "导入完成", "data": result}


@router.get("/export")
async def export_physicians(
    user: CurrentUser = Depends(require_permission("t_admin_physician:export")),
    keyword: str | None = None,
    dept_id: int | None = None,
    title_code: str | None = None,
    status: int | None = Query(None, ge=1, le=4),
):
    """导出当前筛选的医师 Excel。"""
    q = PhysicianListQuery(
        keyword=keyword, dept_id=dept_id, title_code=title_code,
        status=status, page=1, page_size=100,
    )
    file_bytes = await physician_service.export_physicians(q, user.org_id)
    return StreamingResponse(
        io.BytesIO(file_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=physicians.xlsx"},
    )


# =====================================================
# 单医师操作
# =====================================================
@router.get("/{physician_id}")
async def get_physician(
    physician_id: int,
    user: CurrentUser = Depends(require_permission("t_admin_physician:read")),
):
    result = await physician_service.get_physician_detail(physician_id, user.org_id)
    return success(result.model_dump())


@router.put("/{physician_id}")
async def update_physician(
    physician_id: int,
    req: PhysicianUpdate,
    user: CurrentUser = Depends(require_permission("t_admin_physician:update")),
):
    result = await physician_service.update_physician(physician_id, req, user.user_id, user.org_id)
    return success(result.model_dump(), "更新成功")


@router.patch("/{physician_id}/status")
async def change_status(
    physician_id: int,
    req: PhysicianStatusChange,
    user: CurrentUser = Depends(require_permission("t_admin_physician:status:change")),
):
    await physician_service.change_physician_status(physician_id, req, user.user_id, user.org_id)
    return success(None, "状态已变更")


@router.delete("/{physician_id}")
async def delete_physician(
    physician_id: int,
    user: CurrentUser = Depends(require_permission("t_admin_physician:delete")),
):
    await physician_service.delete_physician(physician_id, user.user_id, user.org_id)
    return success(None, "已删除")


@router.post("/{physician_id}/title-change")
async def create_title_change(
    physician_id: int,
    req: TitleChangeCreate,
    user: CurrentUser = Depends(require_permission("t_admin_physician:title:change")),
):
    """提交职称变更申请（status=0 待审核）。"""
    log_id = await physician_service.create_title_change(
        physician_id, req, user.user_id, user.org_id
    )
    return success({"id": log_id}, "职称变更申请已提交")
