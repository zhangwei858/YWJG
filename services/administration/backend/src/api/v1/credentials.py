"""资质授权管理 API。

设计稿第2轮 - 第4节。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.dependencies import CurrentUser, require_permission
from ...core.exceptions import success
from ...schemas.credential import (
    BatchRevokeReq,
    CredentialApply,
    CredentialApprove,
    CredentialQuery,
    CredentialRevoke,
    CredentialTypeCreate,
    CredentialTypeUpdate,
)
from ...services import credential_service, credential_type_service

router = APIRouter(prefix="/credentials")


# =====================================================
# 资质类型管理
# =====================================================
@router.get("/types")
async def list_types(
    user: CurrentUser = Depends(require_permission("credential:read")),
):
    types = await credential_type_service.list_types()
    return success(types)


@router.post("/types")
async def create_type(
    req: CredentialTypeCreate,
    user: CurrentUser = Depends(require_permission("credential:config")),
):
    result = await credential_type_service.create_type(req, user.user_id)
    return success(result, "资质类型创建成功")


@router.put("/types/{type_code}")
async def update_type(
    type_code: str,
    req: CredentialTypeUpdate,
    user: CurrentUser = Depends(require_permission("credential:config")),
):
    await credential_type_service.update_type(type_code, req, user.user_id)
    return success(None, "资质类型已更新")


# =====================================================
# 资质申请与审批
# 注意：/apply, /my-applications, /my-tasks, /approve, /expiry-alerts,
#       /statistics, /batch-revoke 需在 /{id}/revoke 之前注册
# =====================================================
@router.get("")
async def list_credentials(
    user: CurrentUser = Depends(require_permission("credential:read")),
    keyword: str | None = None,
    physician_id: int | None = None,
    credential_type: str | None = None,
    status: int | None = Query(None, ge=0, le=4),
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(20, ge=1, le=100),
):
    q = CredentialQuery(
        keyword=keyword, physician_id=physician_id,
        credential_type=credential_type, status=status,
        page=page, page_size=page_size,
    )
    return success(await credential_service.list_credentials(q, user.org_id))


@router.post("/apply")
async def apply_credential(
    req: CredentialApply,
    user: CurrentUser = Depends(require_permission("credential:apply")),
):
    result = await credential_service.apply_credential(req, user.user_id)
    return success(result, "资质申请已提交")


@router.get("/my-applications")
async def my_applications(
    user: CurrentUser = Depends(require_permission("credential:apply")),
):
    result = await credential_service.my_applications(user.user_id)
    return success(result)


@router.get("/my-tasks")
async def my_tasks(
    user: CurrentUser = Depends(require_permission("credential:approve")),
):
    result = await credential_service.my_pending_tasks()
    return success(result)


@router.post("/approve")
async def approve_credential(
    req: CredentialApprove,
    user: CurrentUser = Depends(require_permission("credential:approve")),
):
    result = await credential_service.approve_credential(
        req.credential_id, req, user.user_id, user.org_id
    )
    return success(result, "审批完成" if req.action == "approve" else "已拒绝")


@router.get("/expiry-alerts")
async def expiry_alerts(
    user: CurrentUser = Depends(require_permission("credential:read")),
    alert_level: int | None = Query(None, ge=0, le=3),
):
    result = await credential_service.get_expiry_alerts(alert_level, user.org_id)
    return success(result)


@router.get("/statistics")
async def statistics(
    user: CurrentUser = Depends(require_permission("credential:read")),
):
    result = await credential_service.get_statistics(user.org_id)
    return success(result)


@router.post("/batch-revoke")
async def batch_revoke(
    req: BatchRevokeReq,
    user: CurrentUser = Depends(require_permission("credential:revoke")),
):
    affected = await credential_service.batch_revoke_by_physician(
        req.physician_id, "医师离职自动撤销", user.user_id
    )
    return success({"affected": affected}, f"已撤销 {affected} 项资质")


# =====================================================
# 单条资质操作（放最后，避免路径参数捕获）
# =====================================================
@router.patch("/{credential_id}/revoke")
async def revoke_credential(
    credential_id: int,
    req: CredentialRevoke,
    user: CurrentUser = Depends(require_permission("credential:revoke")),
):
    await credential_service.revoke_credential(
        credential_id, req.reason, user.user_id, user.org_id
    )
    return success(None, "资质已撤销")
