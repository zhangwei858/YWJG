"""跨应用 SSO 刷新竞态回归（真实浏览器）。

场景：门户已登录，经门户卡片打开 3 个子应用；三个子应用共用同一枚 refresh_token。
把门户与子应用的 access_token 同时改坏（模拟统一到期），各自重新拉数据时必须都能自愈。

修复前：每个子应用各拿同一 RT 调 /auth/refresh，后端轮换是单次消费 → 只有一个成功；
门户每 500ms 重发自己 localStorage 里的旧 token，会把胜出者的新 token 覆盖回旧值，
最终子应用 401 → 跳门户登录页（用户看到"很多界面数据报错/掉登录"）。

判定：三个子应用最终都不在 /login，且本地 access_token 不是被改坏的值、/auth/me 返回 200。
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from qa_creds import require_creds  # noqa: E402

QA_USER, QA_PASS = require_creds()
CHANNEL = os.environ.get("PW_CHANNEL", "msedge")
PORTAL = "http://localhost:3001"
BAD_AT = "expired.invalid.token.for.race-test"

APPS = [
    # 门户卡片标题, 期望 origin, 后端前缀
    ("宏观决策与绩效评审", "http://localhost:3003", "/api/v1/quota"),
    ("医务综合与人员管理", "http://localhost:3004", "/api/v1/admin"),
    ("DRG综合运行分析", "http://localhost:3006", "/api/v1/drg"),
]


def login() -> dict:
    body = json.dumps({"username": QA_USER, "password": QA_PASS}).encode()
    req = urllib.request.Request(
        "http://127.0.0.1:8001/api/v1/cooperation/auth/login",
        data=body, headers={"Content-Type": "application/json"}, method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())["data"]


def main() -> int:
    tokens = login()
    at, rt = tokens["access_token"], tokens["refresh_token"]
    failures: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(channel=CHANNEL, headless=True)
        ctx = browser.new_context()
        portal = ctx.new_page()
        portal.goto(f"{PORTAL}/login", wait_until="domcontentloaded")
        portal.evaluate(
            "([at, rt]) => { localStorage.setItem('access_token', at);"
            " localStorage.setItem('refresh_token', rt); }",
            [at, rt],
        )
        portal.goto(f"{PORTAL}/", wait_until="domcontentloaded")
        portal.wait_for_selector(".svc-card", timeout=15000)
        portal.wait_for_timeout(1500)  # 等门户首屏接口与 500ms 重发循环稳定

        children = []
        for title, origin, prefix in APPS:
            with ctx.expect_page(timeout=10000) as info:
                portal.locator(".svc-card", has_text=title).click()
            page = info.value
            page.wait_for_load_state("domcontentloaded")
            try:
                page.wait_for_function(
                    "() => !!localStorage.getItem('access_token')", timeout=15000
                )
            except Exception as e:
                failures.append(f"{title}: 未收到门户 SSO_AUTH（{e}）")
            children.append((title, origin, prefix, page))

        # 统一到期：AT 改坏、RT 保持有效（与真实 30 分钟过期后的状态一致）
        for _, _, _, page in children:
            page.evaluate("(bad) => localStorage.setItem('access_token', bad)", BAD_AT)
        portal.evaluate("(bad) => localStorage.setItem('access_token', bad)", BAD_AT)

        # 触发各应用重新拉数据（等价于用户切页/刷新）
        for _, _, _, page in children:
            try:
                page.evaluate("() => location.reload()")
            except Exception:
                pass

        deadline = time.time() + 20
        while time.time() < deadline:
            if all(page.url.startswith(origin) for _, origin, _, page in children):
                break
            time.sleep(0.5)
        portal.wait_for_timeout(3000)

        print("\n=== 结果 ===")
        for title, origin, prefix, page in children:
            url = page.url
            state = page.evaluate(
                "() => ({ at: localStorage.getItem('access_token') || '',"
                " rt: localStorage.getItem('refresh_token') || '' })"
            )
            me = page.evaluate(
                """async (prefix) => {
                    const at = localStorage.getItem('access_token') || '';
                    const r = await fetch(prefix + '/auth/me', {
                        headers: { Authorization: 'Bearer ' + at },
                    });
                    return r.status;
                }""",
                prefix,
            )
            ok = (
                url.startswith(origin)
                and "/login" not in url
                and state["at"] not in ("", BAD_AT)
                and me == 200
            )
            print(f"[{'OK  ' if ok else 'FAIL'}] {title} url={url} me={me} at={state['at'][:16]}...")
            if not ok:
                failures.append(f"{title}: url={url} me={me} at={state['at'][:20]}")

        browser.close()

    if failures:
        print("\n失败：")
        for f in failures:
            print("  -", f)
        return 1
    print("\n全部子应用自愈成功")
    return 0


if __name__ == "__main__":
    sys.exit(main())
