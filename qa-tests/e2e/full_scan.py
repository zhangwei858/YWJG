"""全量页面扫描：遍历六个 SPA 的全部静态路由，捕获前端-后端交互故障。

判定口径（与 deep_scan 一致，覆盖更全）：
  1. 页面发出的 XHR/fetch 出现 4xx/5xx；
  2. 控制台 error / 未捕获异常；
  3. 页面主体几乎为空（渲染失败）。

浏览器通过 PW_CHANNEL 指定（默认 msedge；本机未下载 Playwright 自带 Chromium）。
结果写 reports/full-scan.json，失败页截图写 reports/full-scan-shots/。
"""
from __future__ import annotations

import json
import os
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS = os.path.join(ROOT, "reports")
SHOTS = os.path.join(REPORTS, "full-scan-shots")
os.makedirs(SHOTS, exist_ok=True)
sys.path.insert(0, ROOT)

from qa_creds import require_creds  # noqa: E402

QA_USER, QA_PASS = require_creds()
CHANNEL = os.environ.get("PW_CHANNEL", "msedge")

FRONTENDS = {
    "cooperation-main": {
        "port": 3001, "backend": 8001, "prefix": "/api/v1/cooperation",
        "routes": ["/", "/leader-dashboard"],
    },
    "uaca-pre": {
        "port": 3002, "backend": 8002, "prefix": "/api/v1/uaca",
        "routes": ["/", "/users", "/roles", "/change-password", "/dicts",
                   "/system-config", "/audit-logs"],
    },
    "quota": {
        "port": 3003, "backend": 8003, "prefix": "/api/v1/quota",
        "routes": ["/",
                   "/analytics/overview", "/analytics/dept", "/analytics/medical-service",
                   "/analytics/hqms-single-disease", "/analytics/guokao",
                   "/analytics/quality", "/analytics/single-disease", "/analytics/records",
                   "/analytics/assessment-overview", "/analytics/assessment-indicators",
                   "/analytics/accreditation", "/analytics/accreditation/indicators",
                   "/analytics/metrics/trend",
                   "/qc/homepage-qc", "/qc/homepage-qc/defects", "/qc/record-qc",
                   "/qc/record-qc/dimensions", "/qc/metrics/config", "/qc/metrics/dashboard"],
    },
    "administration": {
        "port": 3004, "backend": 8004, "prefix": "/api/v1/admin",
        "routes": ["/",
                   "/medical-admin/physicians", "/medical-admin/departments",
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
                   "/medical-quality/risks/rules", "/medical-quality/risks/alerts"],
    },
    "bern-drg": {
        "port": 3006, "backend": 8006, "prefix": "/api/v1/drg",
        "routes": ["/", "/drg-query", "/indicator-reports/drg-structure",
                   "/excel-reports/physician-capability", "/excel-reports/medical-safety",
                   "/excel-reports/medical-quality", "/excel-reports/single-disease",
                   "/excel-reports/surgery-analysis", "/quality-dashboard", "/anomalies",
                   "/groups/analysis", "/tools/drg2-vs-drg3"],
    },
    "data-front": {
        "port": 3007, "backend": 8007, "prefix": "/api/v1/df",
        # data-front 是 SSO 子服务，本身没有 /auth/login，令牌取自门户
        "login_port": 8001, "login_prefix": "/api/v1/cooperation",
        "routes": ["/", "/connections", "/views", "/tasks", "/batches", "/preview", "/imports"],
    },
}


def api_login(port: int, prefix: str) -> tuple[str, str]:
    import urllib.request
    body = json.dumps({"username": QA_USER, "password": QA_PASS}).encode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{prefix}/auth/login", data=body,
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        d = json.loads(resp.read())["data"]
    return d["access_token"], d["refresh_token"]


FILTER = set(x for x in os.environ.get("QA_FRONTENDS", "").split(",") if x)
SUFFIX = os.environ.get("QA_REPORT_SUFFIX", "")


def main() -> int:
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, channel=CHANNEL)
        for name, cfg in FRONTENDS.items():
            if FILTER and name not in FILTER:
                continue
            try:
                access, refresh = api_login(cfg.get("login_port", cfg["backend"]),
                                            cfg.get("login_prefix", cfg["prefix"]))
            except Exception as e:
                print(f"[FATAL] {name} 登录失败: {e}")
                results.append({"frontend": name, "route": "*", "ok": False,
                                "error": f"login: {e}"})
                continue

            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            ctx.add_init_script(
                "try{localStorage.setItem('access_token', %r);"
                "localStorage.setItem('refresh_token', %r);}catch(e){}" % (access, refresh))
            page = ctx.new_page()

            api_failures: list[str] = []
            console_errors: list[str] = []
            page_errors: list[str] = []

            def on_response(r):
                try:
                    if ("/api/" in r.url and r.status >= 400
                            and r.request.resource_type in ("xhr", "fetch")):
                        api_failures.append(f"{r.status} {r.request.method} {r.url[-150:]}")
                except Exception:
                    pass

            def on_console(m):
                if m.type == "error":
                    console_errors.append(m.text[:300])

            page.on("response", on_response)
            page.on("console", on_console)
            page.on("pageerror", lambda e: page_errors.append(str(e)[:300]))

            for route in cfg["routes"]:
                api_failures.clear()
                console_errors.clear()
                page_errors.clear()
                entry = {"frontend": name, "route": route}
                try:
                    page.goto(f"http://localhost:{cfg['port']}{route}",
                              wait_until="networkidle", timeout=30000)
                    page.wait_for_timeout(1500)

                    rows = page.locator(".el-table__body-wrapper .el-table__row").count()
                    charts = page.locator("canvas").count()
                    body_len = len(page.locator("body").inner_text(timeout=5000).strip())
                    url = page.url

                    ok = (not api_failures) and (not console_errors) and \
                         (not page_errors) and body_len > 20
                    entry.update({
                        "ok": ok, "final_url": url, "table_rows": rows,
                        "charts": charts, "body_len": body_len,
                        "api_failures": list(api_failures)[:20],
                        "console_errors": list(console_errors)[:10],
                        "page_errors": list(page_errors)[:5],
                    })
                    if not ok:
                        shot = os.path.join(SHOTS, f"{name}{route.replace('/', '_') or '_root'}.png")
                        page.screenshot(path=shot, full_page=True)
                        entry["screenshot"] = shot
                    tag = "OK  " if ok else "FAIL"
                    print(f"[{tag}] {name}{route} rows={rows} charts={charts} "
                          f"api={len(api_failures)} console={len(console_errors)} "
                          f"pageerr={len(page_errors)} body={body_len}")
                except Exception as e:
                    entry.update({"ok": False, "error": str(e)[:300]})
                    print(f"[FAIL] {name}{route}  异常: {str(e)[:140]}")
                results.append(entry)
            ctx.close()
        browser.close()

    failed = [r for r in results if not r.get("ok")]
    out = os.path.join(REPORTS, f"full-scan{SUFFIX}.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"scanned": len(results), "failed": len(failed), "detail": results},
                  f, ensure_ascii=False, indent=1)
    print(f"\n=== 全量扫描 {len(results)} 页，异常 {len(failed)} 页 ===")
    for r in failed:
        reasons = []
        if r.get("api_failures"):
            reasons.append(f"api={r['api_failures'][:3]}")
        if r.get("console_errors"):
            reasons.append(f"console={r['console_errors'][:2]}")
        if r.get("page_errors"):
            reasons.append(f"pageerr={r['page_errors'][:2]}")
        if r.get("error"):
            reasons.append(r["error"])
        print(f"  {r['frontend']}{r['route']}: {' | '.join(reasons)[:600]}")
    print(f"报告 → {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
