"""复现：门户首次打开子服务的 login 闪现问题，抓完整时序。

用法：./qa-tests/.venv/bin/python qa-tests/e2e/diag_sso_flash.py
"""
import os
import sys
import time

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from qa_creds import require_creds  # noqa: E402

QA_USER, QA_PASS = require_creds()

PORTAL = "http://localhost:3001"
TARGET_NAME = "医疗质控与安全预警"

timeline = []
T0 = time.time()


def log(ev: str, detail: str = ""):
    timeline.append((time.time(), ev, detail))
    print(f"[+{(time.time() - T0):6.2f}s] {ev} {detail}")


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    portal_ctx = browser.new_context()
    portal = portal_ctx.new_page()

    # 1. 门户登录（与 run_e2e.py 相同逻辑）
    portal.goto(f"{PORTAL}/login", wait_until="networkidle")
    inputs = portal.locator("input[placeholder*='账号'], input[placeholder*='用户名'], input[type='text']").all()
    portal.locator("input[type='password']").first.fill(QA_PASS)
    if inputs:
        inputs[0].fill(QA_USER)
    portal.locator("button:has-text('登 录'), button:has-text('登  录'), button:has-text('Login')").first.click()
    portal.wait_for_load_state("networkidle")
    portal.wait_for_timeout(1500)
    log("portal logged in", portal.url)
    assert "/login" not in portal.url, "门户登录失败"

    # 2. 点功能卡，抓新窗口
    with portal_ctx.expect_page(timeout=10000) as new_page_info:
        portal.locator(f"text={TARGET_NAME}").first.click()
    child = new_page_info.value
    log("child window opened")

    child.on("framenavigated", lambda frame: log("nav", frame.url) if frame == child.main_frame else None)
    child.on("console", lambda msg: log("console", f"{msg.type}: {msg.text[:120]}") if msg.type in ("error", "warning") else None)
    child.on("response", lambda resp: log(
        "http",
        f"{resp.status} {resp.url.replace('http://localhost:3004', '')[:80]}",
    ) if any(k in resp.url for k in ("/auth/", "/me")) else None)

    try:
        child.wait_for_url("**/medical-quality/**", timeout=15000)
        log("child settled on target route", child.url)
    except Exception:
        log("child did NOT reach target", child.url)
    child.wait_for_load_state("networkidle")
    child.wait_for_timeout(2000)

    token = child.evaluate("() => localStorage.getItem('access_token') ? 'HAS_TOKEN' : 'NO_TOKEN'")
    log("child localStorage", token)
    browser.close()

navs = [(t, d) for t, e, d in timeline if e == "nav"]
login_visits = [d for _, d in navs if "/login" in d]
print("\n=== 结论 ===")
print(f"导航次数: {len(navs)}, 途经 /login: {len(login_visits)} 次 {login_visits}")
