"""Excel 报表接口性能/契约。

回归缺陷：单病种质量页加载时后端 `excel-reports/single-disease` 需 27s+，
前端 axios 超时 30s，页面在 networkidle 等待中直接超时打不开。
口径：该接口是页面首屏唯一数据源，必须在 5s 内返回。
"""
import time

import httpx

BASE = "http://127.0.0.1:8006/api/v1/drg/excel-reports"
TIMEOUT_S = 60
BUDGET_S = 5.0


def test_single_disease_returns_within_budget(token):
    started = time.perf_counter()
    r = httpx.get(
        f"{BASE}/single-disease",
        headers={"Authorization": f"Bearer {token}"},
        timeout=TIMEOUT_S,
    )
    elapsed = time.perf_counter() - started

    assert r.status_code == 200, r.text
    body = r.json()
    assert body["code"] == 200
    data = body["data"]
    assert isinstance(data["items"], list)
    assert isinstance(data["total_cases"], int)
    assert elapsed < BUDGET_S, (
        f"single-disease 耗时 {elapsed:.1f}s，超过 {BUDGET_S}s 预算"
        "（前端 axios timeout=30s，页面会直接打不开）"
    )


def test_medical_safety_returns_within_budget(token):
    """医疗安全报表首屏同样只有一个数据源：46 项指标逐病案扫 40 列其他诊断。

    改前实测 13.5s（55 前缀 × 40 列 × 5.8 万病案），页面长时间白屏。
    口径不变的前提下把「逐列 LIKE」压成「整行拼串一次匹配」。
    """
    started = time.perf_counter()
    r = httpx.get(
        f"{BASE}/medical-safety",
        headers={"Authorization": f"Bearer {token}"},
        timeout=TIMEOUT_S,
    )
    elapsed = time.perf_counter() - started

    assert r.status_code == 200, r.text
    body = r.json()
    assert body["code"] == 200
    data = body["data"]
    assert len(data["indicators"]) == 48
    assert isinstance(data["items"], list) and data["items"]
    assert "dept" in data["items"][0]
    assert elapsed < 6.0, (
        f"medical-safety 耗时 {elapsed:.1f}s，超过 6s 预算（前端首屏唯一数据源）"
    )
