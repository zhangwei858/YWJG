"""QA 凭据统一入口（INFRA-025）。

源码里不再内置"可登录的账号 + 口令"：
  - 账号/口令只从 QA_USER / QA_PASS 读取，缺失时 pytest 用例 skip、独立脚本退出 2；
  - 数据库直连同理，只认 DB_DEFAULTS_FILE 或 DB_USER + DB_PASSWORD，**不回落 root/空口令**。

种子账号（qa-tests/seed_test_data.sql 的 0b 段）只属于测试实例；把口令写进源码，
等于把测试后门连同口令一起提交到仓库。生产库不得存在该账号。
"""
from __future__ import annotations

import os
import sys


def creds() -> tuple[str, str] | None:
    """返回 (username, password)；任一缺失返回 None（不提供默认值）。"""
    user = (os.environ.get("QA_USER") or "").strip()
    pwd = os.environ.get("QA_PASS") or ""
    if not user or not pwd:
        return None
    return user, pwd


def require_creds() -> tuple[str, str]:
    """独立脚本入口：缺凭据直接退出 2，避免带着空口令去打真实服务。"""
    c = creds()
    if c is None:
        print(
            "缺少 QA 凭据：请设置环境变量 QA_USER / QA_PASS（账号需存在于被测的测试实例；"
            "先执行 qa-tests/seed_test_data.sql 建种子账号）",
            file=sys.stderr,
        )
        sys.exit(2)
    return c


def pytest_creds():
    """pytest 用例入口：缺凭据 skip 而不是失败。"""
    import pytest

    c = creds()
    if c is None:
        pytest.skip("QA_USER/QA_PASS 未设置，跳过需要真实登录的用例")
    return c


def db_config() -> dict | None:
    """pymysql 连接参数（不含 host/port/database）。

    只接受显式配置：DB_DEFAULTS_FILE（或 ~/.ywjg/mysql-client.cnf）做凭据文件，
    否则要求 DB_USER 与 DB_PASSWORD 同时存在。返回 None 表示未配置，调用方应 skip。
    """
    defaults = (os.environ.get("DB_DEFAULTS_FILE") or "").strip()
    if not defaults:
        cnf = os.path.expanduser("~/.ywjg/mysql-client.cnf")
        defaults = cnf if os.path.exists(cnf) else ""
    if defaults:
        return {"read_default_file": defaults}
    user = (os.environ.get("DB_USER") or "").strip()
    pwd = os.environ.get("DB_PASSWORD") or ""
    if user and pwd:
        return {"user": user, "password": pwd}
    return None
