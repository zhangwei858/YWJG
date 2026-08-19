"""API v1 路由聚合（/api/v1/df/*）。"""
from fastapi import APIRouter

from . import auth, batches, connections, imports, preview, tasks, views

router = APIRouter(prefix="/api/v1/df")
router.include_router(auth.router)
router.include_router(connections.router)
router.include_router(views.router)
router.include_router(tasks.router)
router.include_router(batches.router)
router.include_router(preview.router)
router.include_router(imports.router)
