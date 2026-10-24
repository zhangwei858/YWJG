"""T1 验证：refresh token 轮换 + 吊销机制。

场景：
1. 登录 → 拿 refresh1
2. refresh1 刷新 → 拿 refresh2（轮换）
3. refresh1 再用 → 必须被拒（防重放）
4. refresh2 再用 → 成功
5. （可选）改密后 refresh 全部失效 —— 需真实改密，跳过避免改掉测试账号密码

用法：./qa-tests/.venv/bin/python qa-tests/api/test_refresh_rotation.py
"""
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from qa_creds import require_creds  # noqa: E402

BASE = "http://localhost:8001/api/v1/cooperation"


def post(path: str, body: dict, token: str | None = None) -> tuple[int, dict]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(
        f"{BASE}{path}", data=json.dumps(body).encode(), headers=headers, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def main():
    ok = True

    # 1. 登录
    user, pwd = require_creds()
    status, data = post("/auth/login", {"username": user, "password": pwd})
    assert status == 200, f"登录失败: {status} {data}"
    rt1 = data["data"]["refresh_token"]
    print(f"[1] 登录 OK，refresh1={rt1[:20]}...")

    # 2. refresh1 → refresh2（轮换）
    status, data = post("/auth/refresh", {"refresh_token": rt1})
    assert status == 200, f"刷新失败: {status} {data}"
    assert "refresh_token" in data["data"], f"响应缺 refresh_token: {data}"
    rt2 = data["data"]["refresh_token"]
    at2 = data["data"]["access_token"]
    assert rt2 != rt1, "轮换失败：新旧 refresh_token 相同"
    print(f"[2] 轮换 OK，refresh2={rt2[:20]}...")

    # 3. refresh1 重放 → 必须被拒
    status, data = post("/auth/refresh", {"refresh_token": rt1})
    print(f"[3] 旧 token 重放 → {status}（期望 401）{'OK' if status == 401 else 'FAIL'}")
    ok = ok and status == 401

    # 4. refresh2 使用 → 成功（access token 可用）
    status, data = post("/auth/refresh", {"refresh_token": rt2})
    assert status == 200, f"refresh2 失败: {status} {data}"
    rt3 = data["data"]["refresh_token"]
    print(f"[3.1] refresh2 → refresh3 OK（链式轮换正常）")

    # 5. 登出吊销 refresh3
    status, _ = post("/auth/logout", {"refresh_token": rt3})
    assert status == 200
    status, _ = post("/auth/refresh", {"refresh_token": rt3})
    print(f"[4] 登出后 refresh3 → {status}（期望 401）{'OK' if status == 401 else 'FAIL'}")
    ok = ok and status == 401

    print("\n=== 结论 ===")
    print("PASS: 轮换+防重放+登出吊销 全部生效" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
