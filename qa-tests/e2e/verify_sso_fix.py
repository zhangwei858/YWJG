"""SSO 闪动死循环修复验证（NEW-7，方案 B 后行为更新）。

场景 A（用户报告的闪动）：子窗口带 opener，"门户"每 500ms 注入同一无效 token
  → 修复后：一轮尝试即收敛，稳定跳转门户登录页（不再闪动）

场景 B（正常 SSO 不回归）：等待窗口内注入有效 token → 守卫恢复进入目标页

场景 C（直接访问 + 残留无效 token，无 opener）：一轮校验后跳门户登录页，无循环
"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from qa_creds import require_creds  # noqa: E402

QA_USER, QA_PASS = require_creds()

QUOTA = "http://localhost:3003"
PORTAL = "http://localhost:3001"
BACKEND = "http://localhost:8003/api/v1/quota"

FAKE_TOKEN = "eyJhbGciOiJSUzI1NiJ9.invalid.invalid"


def real_token() -> tuple[str, str]:
    body = json.dumps({"username": QA_USER, "password": QA_PASS}).encode()
    req = urllib.request.Request(f"{BACKEND}/auth/login", data=body,
                                 headers={"Content-Type": "application/json"})
    d = json.loads(urllib.request.urlopen(req, timeout=10).read())["data"]
    return d["access_token"], d["refresh_token"]


# 在页面内伪造门户行为：opener 存在 + 周期 postMessage（同窗口 self-post 会触发 message 事件）
INJECT_PORTAL = """
([token, intervalMs, username]) => {
  window.__sent = 0;
  window.__stopPortal = setInterval(() => {
    window.__sent += 1;
    window.postMessage({ type: 'SSO_AUTH', token, refresh_token: 'rt-invalid',
                         username, real_name: '管理员' }, '*');
  }, intervalMs);
}
"""


def main():
    access, refresh = real_token()
    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, channel="chromium")

        # ── 场景 A：无效 token 循环注入（复现用户报告的闪动） ──────────
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.add_init_script("try{window.opener = {postMessage(){}}}catch(e){}")
        page.goto(f"{QUOTA}/", wait_until="domcontentloaded")
        page.evaluate("localStorage.clear()")
        page.goto(f"{QUOTA}/analytics/overview", wait_until="domcontentloaded")
        page.evaluate(INJECT_PORTAL, [FAKE_TOKEN, 500, QA_USER])
        urls = []
        for _ in range(12):
            page.wait_for_timeout(1000)
            try:
                urls.append(page.url)
            except Exception:
                break
        distinct = len(set(urls))
        final = urls[-1] if urls else ""
        stopped = urls and all(u == final for u in urls[-6:])  # 最后 6s 稳定
        # 收敛目标：门户登录页（子服务已无登录页）
        ok = stopped and final.startswith(f"{PORTAL}/login")
        results.append({
            "case": "A-invalid-token-loop", "ok": ok,
            "distinct_urls": distinct, "final_url": final[:120], "stable_last_6s": stopped,
        })
        try:
            page.evaluate("clearInterval(window.__stopPortal)")
        except Exception:
            pass
        ctx.close()

        # ── 场景 B：守卫等待窗口内注入有效 token → 恢复进入 ────────────
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.add_init_script("try{window.opener = {postMessage(){}}}catch(e){}")
        page.goto(f"{QUOTA}/", wait_until="domcontentloaded")
        page.evaluate("localStorage.clear()")
        page.goto(f"{QUOTA}/analytics/overview", wait_until="domcontentloaded")
        page.wait_for_timeout(1000)  # 守卫等待中
        page.evaluate(
            "([t, r, u]) => window.postMessage({type:'SSO_AUTH', token:t, refresh_token:r,"
            " username:u, real_name:'管理员'}, '*')", [access, refresh, QA_USER])
        page.wait_for_timeout(4000)
        in_app = "analytics/overview" in page.url and "/login" not in page.url
        results.append({
            "case": "B-valid-sso", "ok": in_app, "final_url": page.url,
        })
        ctx.close()

        # ── 场景 C：直接访问（无 opener）+ 残留无效 token ────────────
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        page.goto(f"{QUOTA}/", wait_until="domcontentloaded")
        page.evaluate(f"localStorage.setItem('access_token', {FAKE_TOKEN!r});"
                      "localStorage.setItem('refresh_token', 'rt-invalid')")
        page.goto(f"{QUOTA}/", wait_until="domcontentloaded")
        urls = []
        for _ in range(8):
            page.wait_for_timeout(1000)
            urls.append(page.url)
        final = urls[-1] if urls else ""
        stopped = all(u == final for u in urls[-4:])
        results.append({
            "case": "C-direct-invalid-token", "ok": stopped and final.startswith(f"{PORTAL}/login"),
            "final_url": final[:120], "stable": stopped,
        })
        ctx.close()
        browser.close()

    all_ok = all(r["ok"] for r in results)
    for r in results:
        print(f"[{'OK ' if r['ok'] else 'FAIL'}] {r['case']}: {json.dumps(r, ensure_ascii=False)}")
    print(f"\n=== SSO 修复验证 {'全部通过' if all_ok else '存在失败'} ===")
    raise SystemExit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
