"""T3 深挖：捕获 3 个页面实际发出的 XHR 与响应体（定位页面空数据根因）"""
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
     ["/medical-admin/core-systems", "/medical-admin/training/courses"]),
    ("http://localhost:3006", "http://localhost:8006/api/v1/drg/auth/login",
     ["/quality-dashboard"]),
]

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    for base, login, routes in PAGES:
        req = urllib.request.Request(login, method="POST",
            data=json.dumps({"username": QA_USER, "password": QA_PASS}).encode(),
            headers={"Content-Type": "application/json"})
        d = json.load(urllib.request.urlopen(req, timeout=10))
        d = d.get("data", d)
        tok = d.get("access_token") or d.get("tokens", {}).get("access_token")
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        hits = []
        page.on("response", lambda r: hits.append(r) if "/api/" in r.url else None)
        page.goto(base + "/login", wait_until="networkidle", timeout=20000)
        page.evaluate(f"localStorage.setItem('access_token', {json.dumps(tok)})")
        for r in routes:
            hits.clear()
            page.goto(base + r, wait_until="networkidle", timeout=20000)
            page.wait_for_timeout(2000)
            print(f"\n===== {base}{r} =====")
            for h in hits:
                try:
                    body = h.text()[:220]
                except Exception:
                    body = "<binary>"
                print(f"  [{h.status}] {h.url.replace(base, '')[:100]}")
                print(f"       {body}")
        ctx.close()
    browser.close()
