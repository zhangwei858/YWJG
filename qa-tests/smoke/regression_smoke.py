"""全面回归冒烟：6 后端登录 + 核心只读接口。

只读不写库；任何接口非 HTTP 200 或业务 code 非 0 即 FAIL。
退出码 0=全过 / 1=有失败。
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from qa_creds import require_creds  # noqa: E402

QA_USER, QA_PASS = require_creds()

# (服务名, 后端前缀, [只读接口路径, ...])
SERVICES = [
    ("cooperation-main", "http://localhost:8001/api/v1/cooperation", [
        "/auth/me",
    ]),
    ("uaca-pre", "http://localhost:8002/api/v1/uaca", [
        "/auth/me",
        "/users?pageSize=1",
        "/roles?pageSize=1",
        "/dicts?type=org_type",
    ]),
    ("quota", "http://localhost:8003/api/v1/quota", [
        "/auth/me",
        "/medical-analytics/overview",
        "/medical-analytics/filters",
        "/accreditation/overview",
    ]),
    ("administration", "http://localhost:8004/api/v1/admin", [
        "/auth/me",
        "/physicians?page=1&pageSize=1",
        "/departments?page=1&pageSize=1",
    ]),
    ("bern-drg", "http://localhost:8006/api/v1/drg", [
        "/auth/me",
        "/quality/indicators",
        "/groups/analysis",
    ]),
    ("data-front", "http://localhost:8007/api/v1/df", [
        "/auth/me",
        "/connections",
        "/views",
        "/tasks/sync",
        "/tasks/consume",
        "/batches",
        "/preview/tables",
    ]),
]

# 登录端点（data-front 复用 uaca 全局 token）
LOGIN_BASE = {
    "data-front": "http://localhost:8002/api/v1/uaca",
}


def call(method: str, url: str, token: str | None = None, body: dict | None = None):
    req = urllib.request.Request(url, method=method)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data=data, timeout=15) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        raw = e.read()[:200]
        raise RuntimeError(f"HTTP {e.code}: {raw.decode(errors='replace')}") from None


def main() -> int:
    total = ok = 0
    failures: list[str] = []

    for name, base, endpoints in SERVICES:
        login_base = LOGIN_BASE.get(name, base)
        total += 1
        try:
            _, d = call("POST", f"{login_base}/auth/login",
                        body={"username": QA_USER, "password": QA_PASS})
            token = d["data"]["access_token"]
            ok += 1
            print(f"[OK ] {name:18s} login")
        except Exception as e:
            failures.append(f"{name} login: {e}")
            print(f"[FAIL] {name:18s} login: {e}")
            continue

        for path in endpoints:
            total += 1
            label = f"{name} GET {path.split('?')[0]}"
            try:
                status, d = call("GET", f"{base}{path}", token)
                code = d.get("code", 0)
                if status == 200 and code in (0, 200):
                    ok += 1
                    data_part = d.get("data")
                    size = (len(data_part) if isinstance(data_part, list)
                            else len(str(data_part or "")))
                    print(f"[OK ] {name:18s} {path.split('?')[0]}  (data~{size})")
                else:
                    msg = f"HTTP {status} code={code} msg={d.get('message', '')[:80]}"
                    failures.append(f"{label}: {msg}")
                    print(f"[FAIL] {name:18s} {path.split('?')[0]}  {msg}")
            except Exception as e:
                failures.append(f"{label}: {e}")
                print(f"[FAIL] {name:18s} {path.split('?')[0]}  {e}")

    print(f"\n冒烟合计: {ok}/{total} 通过")
    if failures:
        print("失败明细:")
        for f in failures:
            print(f"  - {f}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
