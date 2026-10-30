"""认证安全测试：登录、token 有效性、未授权访问拒绝（api-security-testing Phase 2）。

只测：认证正确性 + 拒绝行为。不做暴力破解、不做数据写入。
"""
import json
import re

import httpx
import pytest

from conftest import PUBLIC_PATH_KEYWORDS, SERVICES
from qa_creds import creds

COOP = SERVICES["cooperation-main"]
LOGIN = "/api/v1/cooperation/auth/login"

# 真实登录凭据只从 QA_USER/QA_PASS 取；未提供时整模块 skip（负向用例不依赖口令，但同模块一起跳过）
_CREDS = creds()
pytestmark = pytest.mark.skipif(_CREDS is None, reason="QA_USER/QA_PASS 未设置（测试实例凭据）")


# ---------- 登录接口 ----------

class TestLogin:
    def test_login_success_returns_jwt(self):
        r = httpx.post(f"{COOP}{LOGIN}", json={"username": _CREDS[0], "password": _CREDS[1]}, timeout=10)
        assert r.status_code == 200
        body = r.json()
        assert body["code"] == 200
        token = body["data"]["access_token"]
        assert token.count(".") == 2, "应为 JWT 三段式"
        header = json.loads(__import__("base64").urlsafe_b64decode(token.split(".")[0] + "==").decode())
        assert header["alg"] == "RS256", f"应使用 RS256，实际 {header['alg']}"

    def test_login_wrong_password_rejected(self):
        r = httpx.post(f"{COOP}{LOGIN}", json={"username": "user_admin", "password": "wrong-password"}, timeout=10)
        assert r.status_code in (400, 401, 403), f"错误密码应被拒绝，实际 {r.status_code}"
        assert "access_token" not in r.text

    def test_login_unknown_user_rejected(self):
        r = httpx.post(f"{COOP}{LOGIN}", json={"username": "no_such_user_xx", "password": "whatever"}, timeout=10)
        assert r.status_code in (400, 401, 403), f"不存在用户应被拒绝，实际 {r.status_code}"

    def test_login_empty_credentials_rejected(self):
        r = httpx.post(f"{COOP}{LOGIN}", json={"username": "", "password": ""}, timeout=10)
        assert r.status_code in (400, 401, 422), f"空凭证应被拒绝，实际 {r.status_code}"

    def test_login_missing_fields_rejected(self):
        r = httpx.post(f"{COOP}{LOGIN}", json={}, timeout=10)
        assert r.status_code in (400, 401, 422), f"缺字段应被拒绝，实际 {r.status_code}"

    def test_login_sql_injection_rejected(self):
        payloads = [
            {"username": "admin' OR '1'='1", "password": "x"},
            {"username": "user_admin'; --", "password": "x"},
            {"username": "user_admin", "password": "' OR 1=1 --"},
        ]
        for p in payloads:
            r = httpx.post(f"{COOP}{LOGIN}", json=p, timeout=10)
            assert r.status_code in (400, 401, 403, 422), f"注入串 {p} 应被拒绝，实际 {r.status_code}"
            assert "access_token" not in r.text, f"注入串 {p} 不应返回 token"

    def test_login_response_no_password_leak(self):
        r = httpx.post(f"{COOP}{LOGIN}", json={"username": _CREDS[0], "password": _CREDS[1]}, timeout=10)
        low = r.text.lower()
        assert "password_hash" not in low, "响应不应包含 password_hash"
        assert "hash" not in low, "响应不应包含 hash 字段"


# ---------- token 有效性 ----------

class TestToken:
    def test_forged_token_rejected(self, endpoints):
        forged = "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwidXNlcm5hbWUiOiJoYWNrZXIiLCJyb2xlIjoiYWRtaW4iLCJ0eXBlIjoiYWNjZXNzIn0.fake"
        svc = endpoints["administration"]
        r = httpx.get(f"{svc['base']}/api/v1/admin/physicians", headers={"Authorization": f"Bearer {forged}"}, timeout=10)
        assert r.status_code == 401, f"伪造 token 应 401，实际 {r.status_code}"

    def test_tampered_token_rejected(self, token, endpoints):
        svc = endpoints["administration"]
        tampered = token[:-6] + ("AAAAAA" if not token.endswith("AAAAAA") else "BBBBBB")
        r = httpx.get(f"{svc['base']}/api/v1/admin/physicians", headers={"Authorization": f"Bearer {tampered}"}, timeout=10)
        assert r.status_code == 401, f"篡改 token 应 401，实际 {r.status_code}"

    def test_malformed_auth_header_rejected(self, endpoints):
        svc = endpoints["administration"]
        bad_headers = [
            {"Authorization": "Bearer"},
            {"Authorization": "Basic dXNlcjpwYXNz"},
            {"Authorization": ""},
        ]
        for header in bad_headers:
            r = httpx.get(f"{svc['base']}/api/v1/admin/physicians", headers=header, timeout=10)
            assert r.status_code == 401, f"畸形头 {header} 应 401，实际 {r.status_code}"


# ---------- 未授权访问（全端点 401 抽查，每服务全部非公开 GET） ----------

class TestUnauthorizedAccess:
    def test_all_get_endpoints_require_auth(self, endpoints):
        no_auth_results = []
        for svc_name, svc in endpoints.items():
            for ep in svc["endpoints"]:
                if ep["method"] != "GET":
                    continue
                if any(k in ep["path"] for k in PUBLIC_PATH_KEYWORDS):
                    continue
                r = httpx.get(f"{svc['base']}{ep['path']}", timeout=15)
                # 语义（2026-10-31 整合）：未认证请求不得 200 出数据——
                # 401（正确拒绝）/403（网关口径）/404（路由已随功能裁剪不存在）均安全；
                # 2xx 与 3xx（跟随重定向后可能出数据）才算泄漏。
                if r.status_code < 400:
                    no_auth_results.append((svc_name, ep["path"], r.status_code))
        # 记录为发现：未带 token 却不返回 401 的端点
        import os
        os.makedirs("reports", exist_ok=True)
        with open("reports/unauth-scan.json", "w", encoding="utf-8") as f:
            json.dump(no_auth_results, f, ensure_ascii=False, indent=2)
        assert no_auth_results == [], f"以下端点未认证即可访问（越权风险）: {no_auth_results}"


# ---------- 跨服务 SSO（RS256 同密钥） ----------

class TestCrossServiceSSO:
    def test_coop_token_works_on_all_services(self, token, endpoints):
        probes = {
            "cooperation-main": "/api/v1/cooperation/auth/me",
            "uaca-pre": "/api/v1/uaca/users",
            "quota": "/api/v1/quota/departments",
            "administration": "/api/v1/admin/departments",
            "bern-drg": "/api/v1/drg/departments",
        }
        fails = []
        for svc_name, path in probes.items():
            base = endpoints[svc_name]["base"]
            r = httpx.get(f"{base}{path}", headers={"Authorization": f"Bearer {token}"}, timeout=15)
            if r.status_code != 200:
                fails.append((svc_name, path, r.status_code, r.text[:120]))
        assert fails == [], f"跨服务 token 失效: {fails}"


# ---------- 错误处理 ----------

class TestErrorHandling:
    def test_invalid_id_returns_not_500(self, token, endpoints):
        svc = endpoints["administration"]
        for path in ["/api/v1/admin/physicians/99999999", "/api/v1/admin/credentials/99999999"]:
            r = httpx.get(f"{svc['base']}{path}", headers={"Authorization": f"Bearer {token}"}, timeout=15)
            assert r.status_code < 500, f"{path} 不应 500（当前 {r.status_code}）: {r.text[:150]}"

    def test_error_response_no_stacktrace(self, token, endpoints):
        svc = endpoints["administration"]
        r = httpx.get(f"{svc['base']}/api/v1/admin/physicians/99999999", headers={"Authorization": f"Bearer {token}"}, timeout=15)
        low = r.text.lower()
        assert "traceback" not in low, "错误响应不应包含堆栈"
        assert "select " not in low or "from t_" not in low, "错误响应不应泄露 SQL"
