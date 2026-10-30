"""qa-tests 共享 fixtures：服务地址、登录 token、端点清单。"""
import json
import os
import urllib.request

import pytest

from qa_creds import creds

ROOT = os.path.dirname(os.path.abspath(__file__))

SERVICES = {
    # 127.0.0.1 显式 IPv4：服务监听 0.0.0.0，而 macOS 上 localhost 可能解析为
    # IPv6 ::1 导致连接被拒
    "cooperation-main": "http://127.0.0.1:8001",
    "uaca-pre": "http://127.0.0.1:8002",
    "quota": "http://127.0.0.1:8003",
    "administration": "http://127.0.0.1:8004",
    "bern-drg": "http://127.0.0.1:8006",
    "data-front": "http://127.0.0.1:8007",
}

# 公开端点（无需认证）：登录、健康检查、文档
PUBLIC_PATH_KEYWORDS = ("/auth/login", "/health", "/openapi", "/docs")

def login_token(base: str) -> str:
    TEST_USER, TEST_PASS = creds() or ("", "")
    body = json.dumps({"username": TEST_USER, "password": TEST_PASS}).encode()
    req = urllib.request.Request(
        f"{base}/api/v1/cooperation/auth/login"
        if "cooperation" in base or ":8001" in base
        else f"{SERVICES['cooperation-main']}/api/v1/cooperation/auth/login",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        data = json.loads(r.read())
    return data["data"]["access_token"]


@pytest.fixture(scope="session")
def token():
    if creds() is None:
        pytest.skip("QA_USER/QA_PASS 未设置，跳过需要真实登录的用例")
    return login_token(SERVICES["cooperation-main"])


@pytest.fixture(scope="session")
def endpoints():
    with open(os.path.join(ROOT, "api_endpoints.json"), encoding="utf-8") as f:
        return json.load(f)["services"]
