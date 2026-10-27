"""T1 复测：quota 首页瞬时网络错误确认（一次性诊断脚本）"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from qa_creds import require_creds  # noqa: E402

QA_USER, QA_PASS = require_creds()

BASE = "http://localhost:3003"
LOGIN = "http://localhost:8003/api/v1/quota/auth/login"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

    # API 登录拿 token
    import urllib.request
    req = urllib.request.Request(LOGIN, method="POST",
        data=json.dumps({"username": QA_USER, "password": QA_PASS}).encode(),
        headers={"Content-Type": "application/json"})
    body = json.load(urllib.request.urlopen(req, timeout=10))
    data = body.get("data", body)
    access = data.get("access_token") or data.get("tokens", {}).get("access_token")

    page.goto(BASE + "/login", wait_until="networkidle", timeout=20000)
    if access:
        page.evaluate(f"localStorage.setItem('access_token', {json.dumps(access)})")
    page.goto(BASE + "/", wait_until="networkidle", timeout=20000)
    page.wait_for_timeout(1500)
    ok = page.evaluate("document.querySelectorAll('.el-table__row, .el-card, canvas, svg').length > 0")
    print(json.dumps({"url": page.url, "has_content": ok, "console_errors": errors[:5]}, ensure_ascii=False))
    browser.close()
