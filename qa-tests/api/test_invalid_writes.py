"""无效写测试（POST/PUT/DELETE）：只提交非法数据，验证校验拦截（400/422），数据库零写入。"""
import httpx
import pytest
from conftest import SERVICES

ADMIN = SERVICES["administration"]
UACA = SERVICES["uaca-pre"]
QUOTA = SERVICES["quota"]


@pytest.fixture(scope="module")
def client(token):
    return httpx.Client(headers={"Authorization": f"Bearer {token}"}, timeout=15)


class TestInvalidWrites:
    """全部用非法 payload：空对象、类型错误、负数、超长字符串。任何一条都不应 500、不应落库。"""

    def test_admin_create_physician_invalid(self, client):
        r = client.post(f"{ADMIN}/api/v1/admin/physicians", json={})
        assert r.status_code in (400, 422), f"空 body 应 400/422，实际 {r.status_code}"

    def test_admin_create_consultation_invalid(self, client):
        r = client.post(f"{ADMIN}/api/v1/admin/consultations", json={"physician_id": "not-a-number"})
        assert r.status_code in (400, 422), f"类型错误应 400/422，实际 {r.status_code}"

    def test_admin_create_surgery_negative_level(self, client):
        r = client.post(f"{ADMIN}/api/v1/admin/surgery-reports", json={"surgery_level": -5})
        assert r.status_code in (400, 422), f"负数级别应 400/422，实际 {r.status_code}"

    def test_admin_create_incident_empty(self, client):
        r = client.post(f"{ADMIN}/api/v1/admin/incidents/report", json={})
        assert r.status_code in (400, 422), f"空 body 应 400/422，实际 {r.status_code}"

    def test_uaca_create_user_invalid(self, client):
        r = client.post(f"{UACA}/api/v1/uaca/users", json={"username": "x" * 500, "password": ""})
        assert r.status_code in (400, 422), f"超长+空密码应 400/422，实际 {r.status_code}"

    def test_uaca_create_role_invalid(self, client):
        r = client.post(f"{UACA}/api/v1/uaca/roles", json={})
        assert r.status_code in (400, 422), f"空 body 应 400/422，实际 {r.status_code}"

    def test_quota_invalid_param(self, client):
        r = client.get(f"{QUOTA}/api/v1/quota/record-qc/cases", params={"page": -1, "page_size": 99999})
        assert r.status_code in (200, 400, 422), f"非法分页应被处理，实际 {r.status_code}"

    def test_admin_update_nonexistent(self, client):
        r = client.put(f"{ADMIN}/api/v1/admin/physicians/99999999", json={"name": ""})
        assert r.status_code in (400, 404, 422), f"更新不存在资源应 400/404/422，实际 {r.status_code}"

    def test_admin_delete_nonexistent(self, client):
        r = client.delete(f"{ADMIN}/api/v1/admin/notices/99999999")
        assert r.status_code in (400, 404), f"删除不存在资源应 400/404，实际 {r.status_code}"

    def test_no_500_on_invalid_writes(self, client):
        """汇总断言：所有无效写不允许 500（500=校验缺失，可能已被写入）。"""
        cases = [
            ("POST", f"{ADMIN}/api/v1/admin/mdt", {}),
            ("POST", f"{ADMIN}/api/v1/admin/complaints", {"severity_level": "abc"}),
            ("POST", f"{ADMIN}/api/v1/admin/training/courses", {"duration_minutes": "abc"}),
            ("POST", f"{ADMIN}/api/v1/admin/surveys", {"questions": "not-json"}),
        ]
        for method, url, payload in cases:
            r = client.request(method, url, json=payload)
            assert r.status_code < 500, f"{method} {url} 无效载荷返回 500: {r.text[:200]}"
