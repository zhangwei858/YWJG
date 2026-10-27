"""T3 终验：3 个此前空数据页面的渲染确认（截图 + 行数）"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from qa_creds import require_creds  # noqa: E402

QA_USER, QA_PASS = require_creds()

PAGES = [
    ("http://localhost:3004", "http://localhost:8004/api/v1/admin/auth/login",
     ["/medical-admin/core-systems", "/medical-admin/training/courses"], "admin"),
    ("http://localhost:3006", "http://localhost:8006/api/v1/drg/auth/login",
     ["/quality-dashboard"], "drg"),
]

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    for base, login, routes, tag in PAGES:
        req = urllib.request.Request(login, method="POST",
            data=json.dumps({"username": QA_USER, "password": QA_PASS}).encode(),
            headers={"Content-Type": "application/json"})
        d = json.load(urllib.request.urlopen(req, timeout=10))
        d = d.get("data", d)
        tok = d.get("access_token") or d.get("tokens", {}).get("access_token")
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.goto(base + "/login", wait_until="networkidle", timeout=20000)
        page.evaluate(f"localStorage.setItem('access_token', {json.dumps(tok)})")
        for r in routes:
            page.goto(base + r, wait_until="networkidle", timeout=20000)
            page.wait_for_timeout(1200)
            rows = page.evaluate("document.querySelectorAll('.el-table__row').length")
            cards = page.evaluate("document.querySelectorAll('.el-card').length")
            canvas = page.evaluate("document.querySelectorAll('canvas, svg.chart, [class*=chart]').length")
            body = page.evaluate("document.body.innerText.length")
            print(json.dumps({"route": r, "table_rows": rows, "cards": cards,
                              "charts": canvas, "text_len": body}, ensure_ascii=False))
            page.screenshot(path=f"reports/screenshots/final{r.replace('/', '_')}.png")
        ctx.close()
    browser.close()
