"""quota 服务入口"""
from __future__ import annotations
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import get_settings
from .core.exceptions import register_exception_handlers
from .database import db
from .redis_client import redis_client
from .api.v1 import router as v1_router

_settings = get_settings()
_log_level = getattr(logging, str(_settings.log_level).upper(), logging.INFO)
logging.basicConfig(
    level=_log_level,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def _init_tables():
    """执行 SQL 迁移文件，确保表结构存在。"""
    migrations_dir = Path(__file__).parent / "sql" / "migrations"
    if not migrations_dir.exists():
        return
    for f in sorted(migrations_dir.glob("*.sql")):
        sql = f.read_text(encoding="utf-8")
        if sql.strip():
            await db.execute(sql)
            logger.info("  已执行迁移: %s", f.name)


async def _seed_if_needed():
    """按需注入种子数据。"""
    from .services import seed_assessment
    await seed_assessment.seed_ph_assessment()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("=== 启动 %s ===", get_settings().app_name)
    await db.connect()
    await redis_client.connect()
    logger.info("初始化数据库表结构...")
    await _init_tables()
    await _seed_if_needed()
    yield
    await redis_client.disconnect()
    await db.disconnect()
    logger.info("=== 应用已停止 ===")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="quota 服务 - 运营决策中心",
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

    register_exception_handlers(app)
    app.include_router(v1_router)

    @app.get("/health", tags=["系统"])
    async def health():
        return {"status": "ok", "app": settings.app_name, "env": settings.app_env}

    return app


app = create_app()
