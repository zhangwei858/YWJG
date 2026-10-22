"""uaca-pre 服务入口"""
from __future__ import annotations
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from ywjg_common import migration
from .config import get_settings
from .core.exceptions import register_exception_handlers
from .database import db
from .redis_client import redis_client
from .api.v1 import router as v1_router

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

_log_level = getattr(logging, str(_settings.log_level).upper(), logging.INFO)
logging.basicConfig(
    level=_log_level,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

_MIGRATION_DIR = Path(__file__).resolve().parent.parent / "db" / "migration"


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("=== 启动 %s ===", get_settings().app_name)
    # 结构迁移（自研 runner，见 docs/数据库Schema所有权与变更约定.md）
    # 已部署环境首次接入：设 MIGRATION_BASELINE=1，V1 只登记不重复执行
    await migration.run(
        "uaca-pre",
        _MIGRATION_DIR,
        baseline_version=migration.baseline_from_env(),
    )
    await db.connect()
    await redis_client.connect()
    yield
    await redis_client.disconnect()
    await db.disconnect()
    logger.info("=== 应用已停止 ===")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=get_app_version(),
        description="uaca-pre 服务 - 用户权限管理",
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

    # UACA-018：把客户端 IP / User-Agent 存入 contextvars，
    # 写库时由 core.audit_context.apply_audit_session 落入审计会话变量
    from .core.audit_context import client_ip_of, set_request_context

    @app.middleware("http")
    async def _audit_request_middleware(request: Request, call_next):
        try:
            set_request_context(
                client_ip_of(request),
                (request.headers.get("user-agent") or "")[:256],
            )
        except Exception:  # 审计上下文失败不影响请求
            pass
        return await call_next(request)

    register_exception_handlers(app)
    app.include_router(v1_router)

    @app.get("/health", tags=["系统"])
    async def health():
        return {"status": "ok", "app": settings.app_name, "env": settings.app_env, "version": get_app_version()}

    return app


app = create_app()
