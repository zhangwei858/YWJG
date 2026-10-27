"""前端逐页深度扫描：每页真实登录后访问，校验三层。

1. API 层：监听页面发出的全部 XHR/fetch，任何 4xx/5xx 均记录（401 为登录态丢失）
2. 渲染层：el-table 是否有行数据 / 图表容器是否非空 / 明确空态文案
3. 控制台：error 级日志

与 run_e2e.py（路由可达性）互补，本脚本聚焦"页面活着但数据挂了"的静默故障。
结果写 reports/deep-scan.json。
"""
from __future__ import annotations

import json
import os
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
REPORTS = os.path.join(ROOT, "..", "reports")
os.makedirs(REPORTS, exist_ok=True)

sys.path.insert(0, os.path.dirname(ROOT))
from qa_creds import require_creds  # noqa: E402

QA_USER, QA_PASS = require_creds()

FRONTENDS = {
    "cooperation-main": {"port": 3001, "backend": 8001, "prefix": "/api/v1/cooperation",
                         "routes": ["/", "/leader-dashboard"]},
    "uaca-pre": {"port": 3002, "backend": 8002, "prefix": "/api/v1/uaca",
                 "routes": ["/", "/users", "/roles", "/dicts", "/system-config", "/audit-logs"]},
    "quota": {"port": 3003, "backend": 8003, "prefix": "/api/v1/quota",
              "routes": ["/", "/analytics/overview", "/analytics/records",
                         "/analytics/accreditation", "/analytics/assessment-overview",
                         "/qc/homepage-qc", "/qc/record-qc", "/qc/metrics/dashboard",
                         "/qc/metrics/config"]},
    "administration": {"port": 3004, "backend": 8004, "prefix": "/api/v1/admin",
                       "routes": ["/", "/medical-admin/physicians", "/medical-admin/departments",
                                  "/medical-admin/credentials", "/medical-admin/credentials/approval",
                                  "/medical-admin/credentials/expiry", "/medical-admin/committees",
                                  "/medical-admin/assessments", "/medical-admin/virtues",
                                  "/medical-admin/training/courses", "/medical-admin/training/exams",
                                  "/medical-admin/training/scores", "/medical-admin/schedules",
                                  "/medical-admin/notices", "/medical-admin/policies",
                                  "/medical-admin/surveys", "/medical-admin/med-admin",
                                  "/medical-admin/supervisions", "/medical-admin/consultations",
                                  "/medical-admin/surgery-reports", "/medical-admin/core-systems",
                                  "/medical-quality/ward-rounds", "/medical-quality/drug-usage",
                                  "/medical-quality/mdt", "/medical-quality/new-tech",
                                  "/medical-quality/incidents", "/medical-quality/complaints",
                                  "/medical-quality/risks/rules", "/medical-quality/risks/alerts"]},
    "bern-drg": {"port": 3006, "backend": 8006, "prefix": "/api/v1/drg",
                 "routes": ["/", "/drg-query", "/surgery-level-query", "/quality-dashboard",
                            "/anomalies", "/groups/analysis"]},
}


def api_login(port: int, prefix: str) -> tuple[str, str]:
    import urllib.request
    body = json.dumps({"username": QA_USER, "password": QA_PASS}).encode()
    req = urllib.request.Request(
        f"http://localhost:{port}{prefix}/auth/login", data=body,
        headers={"Content-Type": "application/json"})
    d = json.loads(urllib.request.urlopen(req, timeout=10).read())["data"]
    return d["access_token"], d["refresh_token"]


def main():
    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, channel="chromium")
        for name, cfg in FRONTENDS.items():
            try:
                access, refresh = api_login(cfg["backend"], cfg["prefix"])
            except Exception as e:
                print(f"[FATAL] {name} 登录失败: {e}")
                continue

            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            ctx.add_init_script(
                "try{localStorage.setItem('access_token', %r);"
                "localStorage.setItem('refresh_token', %r);}catch(e){}" % (access, refresh))
            page = ctx.new_page()

            api_failures, console_errors = [], []
            page.on("response", lambda r: (
                api_failures.append(f"{r.status} {r.url[-110:]}")
                if (("/api/" in r.url) and r.status >= 400 and r.request.resource_type in ("xhr", "fetch"))
                else None))
            page.on("console", lambda m: console_errors.append(m.text[:150]) if m.type == "error" else None)

            for route in cfg["routes"]:
                api_failures.clear(); console_errors.clear()
                entry = {"frontend": name, "route": route}
                try:
                    page.goto(f"http://localhost:{cfg['port']}{route}",
                              wait_until="networkidle", timeout=25000)
                    page.wait_for_timeout(1200)  # 图表动画/懒加载

                    # 渲染层：表格行数（≥1 即有数据）、空态提示、图表画布
                    rows = page.locator(".el-table__body-wrapper .el-table__row").count()
                    charts = page.locator("canvas").count()
                    empty = page.locator(".el-table__empty-text, .el-empty__description").count()
                    body_len = len(page.locator("body").inner_text(timeout=5000).strip())

                    ok = (not api_failures) and (not console_errors) and body_len > 20
                    entry.update({
                        "ok": ok, "table_rows": rows, "charts": charts,
                        "empty_hint": empty, "body_len": body_len,
                        "api_failures": list(api_failures)[:6],
                        "console_errors": list(console_errors)[:4],
                    })
                    tag = "OK " if ok else "FAIL"
                    extra = f" rows={rows} charts={charts} api_err={len(api_failures)} console_err={len(console_errors)}"
                    print(f"[{tag}] {name}{route}{extra}")
                except Exception as e:
                    entry.update({"ok": False, "error": str(e)[:200]})
                    print(f"[FAIL] {name}{route}  {str(e)[:100]}")
                results.append(entry)
            ctx.close()
        browser.close()

    failed = [r for r in results if not r.get("ok")]
    out = os.path.join(REPORTS, "deep-scan.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"scanned": len(results), "failed": len(failed), "detail": results},
                  f, ensure_ascii=False, indent=1)
    print(f"\n=== 深扫 {len(results)} 页，异常 {len(failed)} 页 ===")
    for r in failed:
        print(f"  {r['frontend']}{r['route']}: api={r.get('api_failures', [])[:2]} console={r.get('console_errors', [])[:2]}")
    print(f"报告 → {out}")


if __name__ == "__main__":
    main()
