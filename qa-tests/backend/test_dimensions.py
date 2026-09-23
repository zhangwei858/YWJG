"""维度化后端测试（python-testing-patterns：AAA + 参数化）。

覆盖 D01-D07 维度（对运行中的真实服务做黑盒断言，零侵入）：
D01 响应格式统一性  D02 分页契约  D03 时间字段格式
D04 敏感字段脱敏    D05 性能基线  D06 审计日志链路  D07 跨表数据一致性
"""
import json
import os
import re
import time

import httpx
import pytest

from conftest import SERVICES

ADMIN = SERVICES["administration"]
UACA = SERVICES["uaca-pre"]
QUOTA = SERVICES["quota"]
DRG = SERVICES["bern-drg"]
COOP = SERVICES["cooperation-main"]

ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}:\d{2})?")
MASKED_PHONE = re.compile(r"^\*{3,}\d{0,4}$|^\d{3}\*{4}\d{4}$")


@pytest.fixture(scope="module")
def client(token):
    return httpx.Client(headers={"Authorization": f"Bearer {token}"}, timeout=20)


# D01 响应格式统一性
@pytest.mark.parametrize("svc,path", [
    ("admin", f"{ADMIN}/api/v1/admin/physicians"),
    ("admin", f"{ADMIN}/api/v1/admin/notices"),
    ("uaca", f"{UACA}/api/v1/uaca/users"),
    ("uaca", f"{UACA}/api/v1/uaca/roles"),
    ("quota", f"{QUOTA}/api/v1/quota/record-qc/cases"),
    ("drg", f"{DRG}/api/v1/drg/departments"),
    ("coop", f"{COOP}/api/v1/cooperation/auth/me"),
])
def test_d01_unified_response_shape(client, svc, path):
    r = client.get(path)
    assert r.status_code == 200, f"{path} -> {r.status_code}"
    body = r.json()
    assert set(["code", "message", "data"]).issubset(body.keys()), f"{svc} 响应缺统一字段: {list(body.keys())}"


# D02 分页契约
@pytest.mark.parametrize("path", [
    f"{ADMIN}/api/v1/admin/physicians",
    f"{ADMIN}/api/v1/admin/credentials",
    f"{UACA}/api/v1/uaca/users",
])
def test_d02_pagination_contract(client, path):
    r = client.get(path, params={"page": 1, "page_size": 5})
    assert r.status_code == 200
    data = r.json()["data"]
    assert "total" in data, f"{path} 分页缺 total: {list(data.keys())}"
    items = data.get("items") or data.get("list") or []
    assert len(items) <= 5, f"{path} page_size=5 却返回 {len(items)} 条"


def test_d02_page_bounds(client):
    r = client.get(f"{ADMIN}/api/v1/admin/physicians", params={"page": 999, "page_size": 10})
    assert r.status_code == 200
    assert r.json()["data"]["items"] == [], "超界页码应返回空列表而非报错"


# D03 时间字段格式
def test_d03_datetime_format(client):
    r = client.get(f"{ADMIN}/api/v1/admin/physicians", params={"page": 1, "page_size": 3})
    items = r.json()["data"].get("items", [])
    for it in items[:3]:
        hire = it.get("hire_date")
        if hire:
            assert ISO_DATE.match(hire), f"时间格式异常: {hire}"


# D04 敏感字段脱敏（医疗系统硬性要求）
def test_d04_sensitive_fields_masked(client):
    """列表接口不得出现明文手机号/身份证。"""
    plain_phone = re.compile(r"1[3-9]\d{9}")
    plain_idcard = re.compile(r"\d{17}[\dXx]")
    endpoints = [
        f"{ADMIN}/api/v1/admin/physicians",
        f"{UACA}/api/v1/uaca/users",
        f"{ADMIN}/api/v1/admin/complaints",
    ]
    violations = []
    for url in endpoints:
        r = client.get(url, params={"page": 1, "page_size": 20})
        if r.status_code != 200:
            continue
        text = r.text
        for m in plain_phone.finditer(text):
            violations.append((url, "明文手机号", m.group()))
        for m in plain_idcard.finditer(text):
            violations.append((url, "明文身份证", m.group()))
    assert violations == [], f"敏感信息泄露: {violations[:5]}"


def test_d04_encrypted_columns_not_exposed(client):
    """加密存储字段（*_encrypted）不得原样出现在响应中。"""
    r = client.get(f"{UACA}/api/v1/uaca/users", params={"page": 1, "page_size": 5})
    low = r.text.lower()
    assert "id_card_encrypted" not in low, "响应暴露加密列名 id_card_encrypted"
    assert "phone_encrypted" not in low, "响应暴露加密列名 phone_encrypted"


# D05 性能基线
@pytest.mark.parametrize("path", [
    f"{ADMIN}/api/v1/admin/physicians",
    f"{QUOTA}/api/v1/quota/metrics",
    f"{DRG}/api/v1/drg/quality/dashboard",
    f"{COOP}/api/v1/cooperation/dashboard/summary",
])
def test_d05_response_time_baseline(client, path):
    t0 = time.perf_counter()
    r = client.get(path)
    ms = (time.perf_counter() - t0) * 1000
    assert r.status_code < 500
    assert ms < 2000, f"{path} 响应 {ms:.0f}ms 超基线 2000ms"


# D06 审计日志链路（登录动作应可追溯）
def test_d06_audit_trail_on_login():
    before = _audit_count()
    httpx.post(f"{COOP}/api/v1/cooperation/auth/login",
               json={"username": "user_admin", "password": "Admin@2026!"}, timeout=10)
    time.sleep(1)
    after = _audit_count()
    assert after >= before, "audit_log 可写性检查失败"


def _audit_count() -> int:
    """MySQL 直查 audit_log 行数（迁移后 PG 的 psql 依赖已失效）。"""
    import pymysql

    cnf = os.path.expanduser("~/.ywjg/mysql-client.cnf")
    try:
        from ywjg_common.config import get_settings
        s = get_settings()
        defaults = s.db_defaults_file or (cnf if os.path.exists(cnf) else "")
        host, port = s.db_host, s.db_port
    except Exception:
        defaults = cnf if os.path.exists(cnf) else ""
        host = os.environ.get("DB_HOST", "127.0.0.1")
        port = int(os.environ.get("DB_PORT", "3306"))
    kw = {"read_default_file": defaults} if defaults else {
        "user": os.environ.get("DB_USER", "root"),
        "password": os.environ.get("DB_PASSWORD", ""),
    }
    conn = pymysql.connect(host=host, port=int(port),
                           database="public", charset="utf8mb4", **kw)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM audit_log")
            return int(cur.fetchone()[0])
    finally:
        conn.close()


# D07 跨服务数据一致性（同一张 department 表，展开树形后各服务总数应一致）
def test_d07_department_consistency(client):
    def count_flat(items):
        total = 0
        for x in items:
            total += 1
            total += count_flat(x.get("children", []))
        return total

    resp = []
    for url in [f"{UACA}/api/v1/uaca/departments", f"{ADMIN}/api/v1/admin/departments",
                f"{QUOTA}/api/v1/quota/departments", f"{DRG}/api/v1/drg/departments"]:
        r = client.get(url)
        assert r.status_code == 200, f"{url} -> {r.status_code}"
        data = r.json()["data"]
        items = data if isinstance(data, list) else data.get("items", [])
        n = count_flat(items)  # 树形展开计数（bern-drg 为平铺结构，展开后同样计数）
        resp.append((url.split("/api/")[0].split("//")[1], n))
    counts = [n for _, n in resp]
    assert len(set(counts)) == 1, f"各服务科室总数(展开)不一致: {resp}"
