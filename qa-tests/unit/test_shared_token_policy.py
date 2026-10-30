"""CM-026 机器闸门：接口文档端点只在开发类环境暴露。

`/docs`、`/redoc`、`/openapi.json` 默认无鉴权，等于把全部接口与数据结构交给任何
能访问端口的人。策略收敛到 `ywjg_common.config.docs_urls()` 单一权威，六服务
`main.py` 一律 `**docs_urls(settings.app_env)` 展开——这里同时锁住策略本身与
"六份分发没有被改回硬编码"这两件事。
"""
from __future__ import annotations

from pathlib import Path

import pytest

from ywjg_common.config import docs_urls

SERVICES = ["cooperation-main", "uaca-pre", "quota", "administration", "bern-drg", "data-front"]
REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("env", ["development", "dev", "local", "test"])
def test_dev_envs_keep_docs(env: str):
    urls = docs_urls(env)
    assert urls == {"docs_url": "/docs", "redoc_url": "/redoc", "openapi_url": "/openapi.json"}


@pytest.mark.parametrize("env", ["production", "prod", "staging"])
def test_non_dev_envs_disable_docs(env: str):
    urls = docs_urls(env)
    assert urls == {"docs_url": None, "redoc_url": None, "openapi_url": None}
    # FastAPI 语义：None 才是不注册路由；空串/False 会得到 200 的空文档端点
    assert all(v is None for v in urls.values())


def test_empty_env_disables_docs():
    """APP_ENV 缺省值不得被当成开发环境放行文档。"""
    assert docs_urls("") == {"docs_url": None, "redoc_url": None, "openapi_url": None}


@pytest.mark.parametrize("service", SERVICES)
def test_service_main_uses_shared_docs_policy(service: str):
    src = (REPO_ROOT / "services" / service / "backend" / "src" / "main.py").read_text(encoding="utf-8")
    assert "**docs_urls(settings.app_env)" in src, f"{service} 未走共享文档暴露策略"
    for hard_coded in ('docs_url="/docs"', 'redoc_url="/redoc"', 'openapi_url="/openapi.json"'):
        assert hard_coded not in src, f"{service} 又把 {hard_coded} 写死了"
