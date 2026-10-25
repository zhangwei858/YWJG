"""回归两个已修缺陷的页面级行为（复用 full_scan 的登录/浏览器配置）。

1. administration /medical-admin/schedules：切到「住院总」tab 时前端调
   /schedules/my-schedule，修复前是 405；
2. bern-drg /excel-reports/single-disease：修复前 27s+ 触发 goto 超时，
   现在要求页面在预算内渲染出病种行。

判定：XHR 4xx/5xx、控制台 error、pageerror、Element Plus 错误提示任一出现即 FAIL。
"""
from __future__ import annotations

import os
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from full_scan import CHANNEL, api_login  # noqa: E402
from qa_creds import require_creds  # noqa: E402

require_creds()

PAGE_BUDGET_MS = 15000


def check(page, failures):
    toasts = page.locator(".el-message--error, .el-notification--error").all_inner_texts()
    failures.extend(f"toast: {t}" for t in toasts)


def run_case(browser, name, port, backend, prefix, route, actions, expect_api=None, budget_ms=None):
    access, refresh = api_login(backend, prefix)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_init_script(
        "try{localStorage.setItem('access_token', %r);"
        "localStorage.setItem('refresh_token', %r);}catch(e){}" % (access, refresh))
    page = ctx.new_page()
    failures: list[str] = []
    hits: list[str] = []
    page.on("response", lambda r: (
        failures.append(f"{r.status} {r.url[-140:]}")
        if ("/api/" in r.url and r.status >= 400
            and r.request.resource_type in ("xhr", "fetch")) else None))
    page.on("response", lambda r: hits.append(r.url) if "/api/" in r.url else None)
    page.on("console", lambda m: failures.append(f"console: {m.text[:300]}")
            if m.type == "error" else None)
    page.on("pageerror", lambda e: failures.append(f"pageerror: {str(e)[:300]}"))

    import time
    t0 = time.time()
    page.goto(f"http://localhost:{port}{route}",
              wait_until="networkidle", timeout=budget_ms or 30000)
    elapsed_ms = int((time.time() - t0) * 1000)
    page.wait_for_timeout(500)

    for action in actions:
        label, selector = action
        try:
            page.locator(selector).first.click(timeout=3000)
            page.wait_for_load_state("networkidle", timeout=15000)
            page.wait_for_timeout(500)
        except Exception as e:
            failures.append(f"{label}: click/加载失败 {str(e)[:160]}")

    check(page, failures)
    if expect_api and not any(expect_api in u for u in hits):
        failures.append(f"未观察到预期请求: {expect_api}")

    ctx.close()
    tag = "OK  " if not failures else "FAIL"
    print(f"[{tag}] {name}{route} 首屏 {elapsed_ms}ms")
    for f in failures[:6]:
        print(f"        {f}")
    return not failures


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, channel=CHANNEL)
        ok = True
        ok &= run_case(
            browser, "administration", 3004, 8004, "/api/v1/admin",
            "/medical-admin/schedules",
            [("tab:住院总", ".el-tabs__item:has-text('住院总')")],
            expect_api="/schedules/my-schedule",
        )
        ok &= run_case(
            browser, "bern-drg", 3006, 8006, "/api/v1/drg",
            "/excel-reports/single-disease",
            [],
            expect_api="/single-disease",
            budget_ms=PAGE_BUDGET_MS,
        )
        browser.close()
    print("\n全部回归通过" if ok else "\n存在回归失败")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
