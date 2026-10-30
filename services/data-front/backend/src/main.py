"""data-front 服务入口（数据接入 + 跑批调度中心，端口 8007）。"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ywjg_common import migration
from ywjg_common.config import validate_security_prerequisites
from ywjg_common.middleware import RequestIdMiddleware, setup_logging

from .api.v1 import router as v1_router
from .config import get_settings
from .core.exceptions import register_exception_handlers
from .database import db
from .redis_client import redis_client
from .scheduler import start_scheduler, stop_scheduler

_settings = get_settings()
# Runtime version: read from /app/VERSION (written by Dockerfile at build time).
# Falls back to "0.1.0" when running locally without container.
_app_version = type("_AppVersion", (), {"value": "0.1.0"})()
try:
    _version_file = Path("/app/VERSION")
    if _version_file.exists():
        _app_version.value = _version_file.read_text().strip() or "0.1.0"
except Exception:
    pass


def get_app_version() -> str:
    return _app_version.value

# S2：统一根日志格式并自动携带 request_id（规范 §6.2 链路追踪）
setup_logging(str(_settings.log_level))
logger = logging.getLogger(__name__)

_MIGRATION_DIR = Path(__file__).resolve().parent.parent / "db" / "migration"


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("=== 启动 %s ===", get_settings().app_name)
    # S4：安全前置条件 fail-fast 校验（迁移执行前，production 不满足即拒绝启动）
    validate_security_prerequisites(get_settings())
    # datafront schema 元数据表 + ods 贴源表（自研 runner，纪律见数据库Schema所有权约定）
    await migration.run(
        "data-front",
        _MIGRATION_DIR,
        baseline_version=migration.baseline_from_env(),
    )
    await db.connect()
    await redis_client.connect()
    start_scheduler()
    yield
    await stop_scheduler()
    await redis_client.disconnect()
    await db.disconnect()
    logger.info("=== 应用已停止 ===")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=get_app_version(),
        description="data-front 数据接入服务 - 连接管理/视图映射/跑批调度/运行监控",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # S2：X-Request-ID 链路追踪（入站取/生成，contextvars 绑定 + 响应头回写）
    app.add_middleware(RequestIdMiddleware)

    register_exception_handlers(app)
    app.include_router(v1_router)

    @app.get("/health", tags=["系统"])
    async def health():
        return {"status": "ok", "app": settings.app_name, "env": settings.app_env, "version": get_app_version()}

    return app


app = create_app()
