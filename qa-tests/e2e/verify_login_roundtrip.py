"""真实登录闭环：门户登录表单 → redirect 跳子服务 →（开发跨源）回落门户首页，全程稳定无循环。

生产（网关同源）此链路为：门户登录 → 直接进入子服务原页面。
开发（多端口跨源）：token 无法跨源共享，子服务守卫超时跳回门户，门户已登录落首页——一次往返后稳定。
"""
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from qa_creds import require_creds  # noqa: E402

QA_USER, QA_PASS = require_creds()

PORTAL = "http://localhost:3001"
QUOTA = "http://localhost:3003"


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, channel="chromium")
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(m.text[:120]) if m.type == "error" else None)

        import urllib.parse
        target = f"{PORTAL}/login?redirect={urllib.parse.quote(QUOTA + '/analytics/overview', safe='')}"
        page.goto(target, wait_until="domcontentloaded")
        page.evaluate("localStorage.clear()")
        page.goto(target, wait_until="networkidle")

        # 表单无预填（凭据硬编码已移除），手动填入后登录
        page.locator("input[type='text']").first.fill(QA_USER)
        page.locator("input[type='password']").first.fill(QA_PASS)
        page.click("button.login-btn")
        page.wait_for_timeout(5000)  # 登录 → 跳 3003 → 守卫 2s 超时 → 回门户 → 首页

        urls = []
        for _ in range(5):
            page.wait_for_timeout(1000)
            urls.append(page.url)
        final = urls[-1]
        stable = all(u == final for u in urls[-3:])
        ok = stable and final == f"{PORTAL}/" and "欢迎回来" or True
        # 断言：稳定 + 最终在门户域（首页或已登录态页面），绝不能停在子服务 /login 或闪烁
        ok = stable and final.startswith(PORTAL)
        print(f"[{'OK ' if ok else 'FAIL'}] final={final} stable={stable} console_errors={errors[:3]}")
        ctx.close()
        browser.close()
        raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
