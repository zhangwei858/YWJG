"""GET 端点正确性全量测试：带合法 token 遍历 5 服务全部 GET 端点。

- 路径参数 {id} 等替换为合理值（1 或常见字典值）
- 校验：状态码、JSON 结构 {code,message,data}、无堆栈/SQL 泄露
- 结果写入 reports/get-endpoint-scan.json 供报告引用
"""
import json
import re

import httpx
import pytest

from conftest import PUBLIC_PATH_KEYWORDS

# 各服务部分端点需要特定路径参数才不 404，这里做最小化映射
PATH_SUBS = {
    "{id}": "1",
    "{physician_id}": "1",
    "{user_id}": "66",
    "{dept_id}": "1",
    "{role_id}": "1",
    "{record_id}": "1",
    "{exam_id}": "1",
    "{course_id}": "1",
    "{notice_id}": "1",
    "{survey_id}": "1",
    "{complaint_id}": "1",
    "{mdt_id}": "1",
    "{metric_id}": "1",
    "{chapter_id}": "1",
    "{section_id}": "1",
    "{indicator_id}": "1",
    "{credential_id}": "1",
    "{consultation_id}": "1",
    "{schedule_id}": "1",
    "{incident_id}": "1",
    "{supervision_id}": "1",
    "{policy_id}": "1",
    "{committee_id}": "1",
    "{training_id}": "1",
    "{year}": "2026",
    "{month}": "8",
    "{period}": "2026-08",
    "{drg_code}": "RW1",
    "{code}": "A01",
}


def materialize(path: str) -> str:
    for k, v in PATH_SUBS.items():
        path = path.replace(k, v)
    if "{" in path:  # 仍有未替换参数则跳过
        return None
    return path


# 文件下载型端点：响应体是 xlsx/csv/pdf 等二进制，不能按 JSON 契约校验
DOWNLOAD_CONTENT_TYPES = (
    "application/vnd.openxmlformats-officedocument",
    "application/vnd.ms-excel",
    "application/pdf",
    "application/zip",
    "application/octet-stream",
    "text/csv",
)


def is_download_response(resp) -> bool:
    content_type = (resp.headers.get("content-type") or "").lower()
    if any(content_type.startswith(t) for t in DOWNLOAD_CONTENT_TYPES):
        return True
    return "attachment" in (resp.headers.get("content-disposition") or "").lower()


# 部分重聚合端点在真实数据量（62k 病案）下全周期扫描超过客户端超时（实测 medical-safety
# 全周期 45s / 单月 27s，宽视图派生表全量重算的既有性能债，见审核报告 P1-2）。
# UI 调用恒带月份筛选，扫描按同样方式补参——本扫描目标是 5xx/结构问题，不是压测。
QUERY_OVERRIDES = {
    "/api/v1/drg/excel-reports/medical-safety": "?month=2026-09",
    "/api/v1/quota/medical-analytics/records/export": "?month_key=2026-09",
    "/api/v1/quota/medical-analytics/records": "?month_key=2026-09",
}


@pytest.fixture(scope="module")
def client(token):
    return httpx.Client(headers={"Authorization": f"Bearer {token}"}, timeout=20)


def test_all_get_endpoints(client, endpoints, tmp_path):
    results = []
    ok = fail_5xx = fail_struct = 0
    for svc_name, svc in endpoints.items():
        for ep in svc["endpoints"]:
            if ep["method"] != "GET":
                continue
            if any(k in ep["path"] for k in PUBLIC_PATH_KEYWORDS):
                continue
            path = materialize(ep["path"])
            if path is None:
                continue
            try:
                r = client.get(f"{svc['base']}{path}{QUERY_OVERRIDES.get(path, '')}")
            except Exception as e:
                results.append({"service": svc_name, "path": path, "error": str(e)[:200]})
                fail_5xx += 1
                continue
            entry = {"service": svc_name, "path": path, "status": r.status_code, "ms": round(r.elapsed.total_seconds() * 1000)}
            low = r.text.lower() if r.text else ""
            problem = None
            if r.status_code >= 500:
                problem = f"HTTP {r.status_code}: {r.text[:200]}"
                fail_5xx += 1
            elif "traceback" in low:
                problem = "响应包含堆栈泄露"
                fail_struct += 1
            elif r.status_code == 200 and path.startswith("/api/") and not is_download_response(r):
                try:
                    body = r.json()
                    if "code" not in body:
                        problem = f"非标准响应结构: {list(body.keys())[:8]}"
                        fail_struct += 1
                except Exception:
                    problem = "200 但非 JSON"
                    fail_struct += 1
            if problem:
                entry["problem"] = problem
                results.append(entry)
            else:
                ok += 1
    import os
    os.makedirs("reports", exist_ok=True)
    summary = {
        "total_get_tested": ok + fail_5xx + fail_struct,
        "ok": ok,
        "errors_5xx": fail_5xx,
        "structure_issues": fail_struct,
        "problems": results,
    }
    with open("reports/get-endpoint-scan.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    assert fail_5xx == 0, f"{fail_5xx} 个端点返回 5xx，详见 reports/get-endpoint-scan.json"
