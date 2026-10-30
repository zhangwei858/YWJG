"""全量 API 逐条测试：280 端点 × 认证矩阵 + 参数校验 + 5xx 扫描。

对每个端点执行三类探测：
1. no_auth   —— 无 token 访问：受保护端点必须 401/403（开放端点白名单除外）
2. bad_auth  —— 伪造/篡改 token：必须 401（不能 200/500）
3. good_auth —— 有效 admin token：
   - GET：真实调用，期望 2xx/4xx（400/404 属业务正常，500 即 bug）
   - POST/PUT/PATCH：无效 body 探测（422 = pydantic 校验正常拦截，未触达 DB；500 即 bug）
   - DELETE：不真实删除（认证层验证已足够），仅 no_auth/bad_auth

不写库、不删数据，全只读探测。结果写 reports/api-matrix.json。
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
REPORTS = os.path.join(ROOT, "..", "reports")
os.makedirs(REPORTS, exist_ok=True)

sys.path.insert(0, os.path.dirname(ROOT))
from qa_creds import require_creds  # noqa: E402

QA_USER, QA_PASS = require_creds()

SVCS = {
    "cooperation-main": {"port": 8001, "prefix": "/api/v1/cooperation"},
    "uaca-pre": {"port": 8002, "prefix": "/api/v1/uaca"},
    "quota": {"port": 8003, "prefix": "/api/v1/quota"},
    "administration": {"port": 8004, "prefix": "/api/v1/admin"},
    "bern-drg": {"port": 8006, "prefix": "/api/v1/drg"},
}

# 认证豁免（无 token 也应 200/405，不要求 401）
# /auth/logout 用 body 中的 refresh_token 吊销（无 Bearer 依赖），缺 body 时 422 属正常
OPEN_PATTERNS = ("/health", "/docs", "/openapi.json", "/redoc", "/auth/login", "/auth/refresh", "/auth/logout")


def http(method: str, url: str, token: str | None, body: dict | None = None):
    """返回 (status, resp_snippet)。异常统一转状态码。"""
    data = json.dumps(body).encode() if body is not None else None
    # HTTP 方法必须大写（h11 对小写方法返回 400 Invalid HTTP request）
    req = urllib.request.Request(url, data=data, method=method.upper())
    if data:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, r.read()[:200].decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:200].decode("utf-8", "replace")
    except Exception as e:  # 连接层异常
        return -1, str(e)[:200]


def api_login(port: int, prefix: str) -> str:
    body = json.dumps({"username": QA_USER, "password": QA_PASS}).encode()
    req = urllib.request.Request(
        f"http://localhost:{port}{prefix}/auth/login", data=body,
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())["data"]["access_token"]


def is_open(path: str) -> bool:
    return any(p in path for p in OPEN_PATTERNS)


def main():
    results = []
    bugs = []

    for svc, cfg in SVCS.items():
        port, prefix = cfg["port"], cfg["prefix"]
        base = f"http://localhost:{port}"
        try:
            token = api_login(port, prefix)
        except Exception as e:
            print(f"[FATAL] {svc} 登录失败: {e}")
            continue
        bad_token = token[:-8] + "tampered" if token.endswith("==") else "fake." + token[10:-5] + ".x"

        with urllib.request.urlopen(f"{base}/openapi.json", timeout=10) as r:
            spec = json.loads(r.read())

        for path, methods in spec.get("paths", {}).items():
            # openapi path 参数（{id}）→ 用合法探测值替换
            probe_path = path
            for pname in ["id", "user_id", "dept_id", "record_id", "code", "key"]:
                probe_path = probe_path.replace(f"{{{pname}}}", "1")
            probe_path = __import__("re").sub(r"\{[^}]+\}", "1", probe_path)
            url = base + probe_path

            for m, op in methods.items():
                if m not in ("get", "post", "put", "patch", "delete"):
                    continue
                entry = {"svc": svc, "method": m.upper(), "path": path}

                # 1) 无 token
                s1, _ = http(m, url, None)
                entry["no_auth"] = s1
                if not is_open(path) and s1 not in (401, 403):
                    bugs.append({**entry, "issue": f"无 token 返回 {s1}（应 401/403）"})

                # 2) 伪造 token
                if not is_open(path):
                    s2, _ = http(m, url, bad_token)
                    entry["bad_auth"] = s2
                    if s2 != 401:
                        bugs.append({**entry, "issue": f"伪造 token 返回 {s2}（应 401）"})

                # 3) 有效 token
                if m in ("get",):
                    s3, body3 = http(m, url, token)
                elif m in ("post", "put", "patch"):
                    s3, body3 = http(m, url, token, body={"__invalid_probe__": True})
                else:  # delete 不真实执行
                    s3, body3 = None, None
                entry["good_auth"] = s3
                if s3 is not None and s3 == 500:
                    bugs.append({**entry, "issue": f"500: {body3[:120]}"})
                if s3 == -1:
                    bugs.append({**entry, "issue": f"连接异常: {body3[:80]}"})

                results.append(entry)
        print(f"[{svc}] 完成")

    out = os.path.join(REPORTS, "api-matrix.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"probed": len(results), "bugs": bugs, "detail": results},
                  f, ensure_ascii=False, indent=1)

    print(f"\n=== 探测 {len(results)} 次，疑似 bug {len(bugs)} 个 ===")
    for b in bugs:
        print(f"  [{b['svc']}] {b['method']:6} {b['path']}  → {b['issue']}")
    print(f"报告 → {out}")


if __name__ == "__main__":
    main()
