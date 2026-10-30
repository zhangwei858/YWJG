"""定点诊断：抓取 committees 与 training/courses 页面的全部失败请求与响应。"""
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from qa_creds import require_creds  # noqa: E402

QA_USER, QA_PASS = require_creds()

BASE = "http://localhost:3004"
TARGETS = ["/medical-admin/committees", "/medical-admin/training/courses"]


def login(page):
    page.goto("http://localhost:3001/login", wait_until="networkidle")
    inputs = page.locator("input[placeholder*='账号'], input[placeholder*='用户名'], input[type='text']").all()
    pwd = page.locator("input[type='password']").first
    if inputs:
        inputs[0].fill(QA_USER)
    pwd.fill(QA_PASS)
    page.locator("button:has-text('登'), button:has-text('Login'), button:has-text('登录')").first.click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(1200)


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, channel="chromium")
    page = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
    login(page)
    for route in TARGETS:
        print(f"\n===== {route} =====")
        failures = []

        def on_resp(resp, failures=failures):
            if "/api/" in resp.url:
                body = ""
                if resp.status >= 400:
                    try:
                        body = resp.text()[:150]
                    except Exception:
                        pass
                    failures.append(f"{resp.status} {resp.url.replace(BASE, '')}  body={body}")
                else:
                    try:
                        data = resp.json()
                        d = data.get("data")
                        shape = f"data={type(d).__name__}" + (f" keys={list(d.keys())[:6]}" if isinstance(d, dict) else "")
                        failures.append(f"{resp.status} {resp.url.replace(BASE, '').split('?')[0]}  {shape}")
                    except Exception:
                        failures.append(f"{resp.status} {resp.url.replace(BASE, '').split('?')[0]}  (non-json)")

        page.on("response", on_resp)
        page.goto(f"{BASE}{route}", wait_until="networkidle")
        page.wait_for_timeout(1500)
        page.remove_listener("response", on_resp)
        for f in failures[:12]:
            print(" ", f)
    browser.close()
