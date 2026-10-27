"""方案 B 验证：门户唯一登录页（子服务无 /login）。

A 子服务无 token 直达 → 跳门户登录页（带 redirect）且稳定，无循环
B 子服务预置有效 token 直达 → 直接进入目标页（登录态免跳）
C 模拟门户窗口（opener）+ 等待中注入有效 token → 守卫恢复进入目标页
D 门户已登录时访问 /login?redirect=子服务URL → 落门户首页（开发环境跨源防死循环）
E 子服务 /login 路由已不存在（404 兜底页），未残留旧登录页
"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from qa_creds import require_creds  # noqa: E402

QA_USER, QA_PASS = require_creds()

PORTAL = "http://localhost:3001"
QUOTA = "http://localhost:3003"
BACKEND = "http://localhost:8003/api/v1/quota"


def real_token() -> tuple[str, str]:
    body = json.dumps({"username": QA_USER, "password": QA_PASS}).encode()
    req = urllib.request.Request(f"{BACKEND}/auth/login", data=body,
                                 headers={"Content-Type": "application/json"})
    d = json.loads(urllib.request.urlopen(req, timeout=10).read())["data"]
    return d["access_token"], d["refresh_token"]


def stable_urls(page, rounds: int, interval_ms: int = 1000):
    urls = []
    for _ in range(rounds):
        page.wait_for_timeout(interval_ms)
        urls.append(page.url)
    tail = urls[-3:]
    return urls, all(u == tail[-1] for u in tail)


def main():
    access, refresh = real_token()
    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, channel="chromium")

        # ── A：无 token 直达 → 门户登录页收敛 ──
        ctx = browser.new_context()
        page = ctx.new_page()
        page.goto(f"{QUOTA}/login", wait_until="domcontentloaded")  # 清存储用旧地址
        page.evaluate("localStorage.clear()")
        page.goto(f"{QUOTA}/", wait_until="domcontentloaded")
        urls, stable = stable_urls(page, 8)  # 2s 守卫等待 + 跳转缓冲
        final = urls[-1] if urls else ""
        ok = final.startswith(f"{PORTAL}/login?redirect=") and stable
        results.append({"case": "A-no-token→portal", "ok": ok, "final": final[:120], "stable": stable})
        ctx.close()

        # ── B：预置有效 token 直达 → 免跳直接进入 ──
        ctx = browser.new_context()
        page = ctx.new_page()
        page.goto(f"{QUOTA}/", wait_until="domcontentloaded")
        page.evaluate("([a, r]) => {localStorage.setItem('access_token', a); localStorage.setItem('refresh_token', r)}",
                      [access, refresh])
        page.goto(f"{QUOTA}/analytics/overview", wait_until="domcontentloaded")
        page.wait_for_timeout(3000)
        ok = "/login" not in page.url and "analytics/overview" in page.url
        results.append({"case": "B-valid-token-direct", "ok": ok, "final": page.url})
        ctx.close()

        # ── C：模拟门户 opener + 延迟注入有效 token → 守卫恢复 ──
        ctx = browser.new_context()
        page = ctx.new_page()
        page.add_init_script("try{window.opener = {postMessage(){}}}catch(e){}")
        page.goto(f"{QUOTA}/", wait_until="domcontentloaded")
        page.evaluate("localStorage.clear()")
        page.goto(f"{QUOTA}/qc/homepage-qc", wait_until="domcontentloaded")
        page.wait_for_timeout(1200)  # 守卫等待窗口内注入
        page.evaluate("([a, r, u]) => window.postMessage({type:'SSO_AUTH', token:a, refresh_token:r,"
                      " username:u, real_name:'管理员'}, '*')", [access, refresh, QA_USER])
        page.wait_for_timeout(4000)
        ok = "homepage-qc" in page.url and "/login" not in page.url
        results.append({"case": "C-sso-inject-recover", "ok": ok, "final": page.url})
        ctx.close()

        # ── D：门户已登录 + /login?redirect=子服务 → 落门户首页（防死循环） ──
        ctx = browser.new_context()
        page = ctx.new_page()
        page.goto(f"{PORTAL}/login", wait_until="domcontentloaded")
        page.evaluate("([a, r]) => {localStorage.setItem('access_token', a); localStorage.setItem('refresh_token', r)}",
                      [access, refresh])
        target = f"{PORTAL}/login?redirect={urllib.request.quote(QUOTA + '/analytics/overview', safe='')}"
        page.goto(target, wait_until="domcontentloaded")
        urls, stable = stable_urls(page, 5)
        final = urls[-1] if urls else ""
        ok = final == f"{PORTAL}/" and stable
        results.append({"case": "D-portal-login-redirect-guard", "ok": ok, "final": final, "stable": stable})
        ctx.close()

        # ── E：子服务 /login 路由已移除 ──
        ctx = browser.new_context()
        page = ctx.new_page()
        page.goto(f"{QUOTA}/", wait_until="domcontentloaded")
        page.evaluate("([a, r]) => {localStorage.setItem('access_token', a); localStorage.setItem('refresh_token', r)}",
                      [access, refresh])
        page.goto(f"{QUOTA}/login", wait_until="domcontentloaded")
        page.wait_for_timeout(1500)
        body = page.content()
        # 旧登录页有"欢迎登录"文案；404 兜底则无。且带 token 不会被弹走
        has_old_login = "欢迎登录" in body
        results.append({"case": "E-login-route-removed", "ok": not has_old_login})
        ctx.close()

        browser.close()

    all_ok = all(r["ok"] for r in results)
    for r in results:
        print(f"[{'OK ' if r['ok'] else 'FAIL'}] {json.dumps(r, ensure_ascii=False)}")
    print(f"\n=== 门户唯一登录验证 {'全部通过' if all_ok else '存在失败'} ===")
    raise SystemExit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
