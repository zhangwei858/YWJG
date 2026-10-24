"""T3 数据盘点：逐板块核心列表端点统计 total（API 视角，只读）
结果写 reports/data-census.json
"""
import json
import os
import sys
import urllib.request

REPORTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "reports")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from qa_creds import require_creds  # noqa: E402

QA_USER, QA_PASS = require_creds()

# 每板块核心列表端点（对应该板块首页/核心列表页依赖）
CENSUS = {
    "cooperation-main": (8001, "/api/v1/cooperation", [
        "/dashboard/overview", "/dashboard/pending-tasks", "/dashboard/alerts?limit=5",
        "/dashboard/leader", "/institutions?page=1&page_size=1", "/audit-logs?page=1&page_size=1",
    ]),
    "uaca-pre": (8002, "/api/v1/uaca", [
        "/users?page=1&page_size=1", "/roles?page=1&page_size=1", "/dicts?page=1&page_size=1",
        "/system/configs?page=1&page_size=1", "/audit-logs?page=1&page_size=1",
    ]),
    "quota": (8003, "/api/v1/quota", [
        "/analytics/overview", "/qc/homepage-qc", "/qc/metrics/dashboard",
        "/analytics/accreditation?page=1&page_size=1", "/analytics/records?page=1&page_size=1",
        "/qc/metrics?page=1&page_size=1", "/qc/record-qc?page=1&page_size=1",
    ]),
    "administration": (8004, "/api/v1/admin", [
        "/physicians?page=1&page_size=1", "/credentials?page=1&page_size=1",
        "/committees?page=1&page_size=1", "/assessments?page=1&page_size=1",
        "/mdt?page=1&page_size=1", "/new-tech?page=1&page_size=1",
        "/complaints?page=1&page_size=1", "/risk-rules?page=1&page_size=1",
        "/risk-alerts?page=1&page_size=1", "/trainings/courses?page=1&page_size=1",
        "/trainings/exams?page=1&page_size=1", "/incidents?page=1&page_size=1",
        "/surgeries?page=1&page_size=1", "/notices?page=1&page_size=1",
    ]),
    "bern-drg": (8006, "/api/v1/drg", [
        "/quality/dashboard", "/anomalies?page=1&page_size=1",
        "/groups/analysis?page=1&page_size=1", "/cases?page=1&page_size=1",
    ]),
}


def login(port, prefix):
    req = urllib.request.Request(f"http://localhost:{port}{prefix}/auth/login", method="POST",
        data=json.dumps({"username": QA_USER, "password": QA_PASS}).encode(),
        headers={"Content-Type": "application/json"})
    body = json.load(urllib.request.urlopen(req, timeout=10))
    d = body.get("data", body)
    return d.get("access_token") or d.get("tokens", {}).get("access_token")


def probe(port, prefix, path, tok):
    req = urllib.request.Request(f"http://localhost:{port}{prefix}{path}",
                                 headers={"Authorization": f"Bearer {tok}"})
    try:
        body = json.load(urllib.request.urlopen(req, timeout=10))
        d = body.get("data", body) if isinstance(body, dict) else body
        total = d.get("total") if isinstance(d, dict) else None
        if total is None and isinstance(d, dict):
            for v in d.values():
                if isinstance(v, dict) and "total" in v:
                    total = v["total"]; break
        if total is None and isinstance(d, list):
            total = len(d)
        # 非列表型（dashboard 聚合）：统计非空键数
        nonzero = None
        if isinstance(d, dict) and total is None:
            nonzero = sum(1 for v in d.values() if v not in (None, 0, [], {}, ""))
        return {"path": path, "http": 200, "total": total, "nonzero_keys": nonzero,
                "keys": list(d.keys())[:8] if isinstance(d, dict) else "list"}
    except urllib.error.HTTPError as e:
        return {"path": path, "http": e.code, "error": e.read().decode()[:120]}
    except Exception as e:
        return {"path": path, "http": -1, "error": str(e)[:120]}


out = {}
for svc, (port, prefix, paths) in CENSUS.items():
    try:
        tok = login(port, prefix)
    except Exception as e:
        out[svc] = [{"path": "LOGIN", "http": -1, "error": str(e)[:120]}]
        continue
    out[svc] = [probe(port, prefix, p, tok) for p in paths]
    print(f"[{svc}] done")

with open(os.path.join(REPORTS, "data-census.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)

for svc, rows in out.items():
    print(f"\n== {svc} ==")
    for r in rows:
        if "error" in r:
            print(f"  {r['http']} {r['path']}  ERR {r['error'][:60]}")
        else:
            t = r["total"]
            tag = "EMPTY" if t == 0 or r.get("nonzero_keys") == 0 else "ok"
            print(f"  {r['http']} {r['path']:<45} total={t} nz_keys={r.get('nonzero_keys')} [{tag}]")
