"""401 三层递进方案实测（临时脚本，用完即删）。

场景 A：access 过期/无效 + refresh 有效 → 静默刷新+重放，数据上屏，不跳转
场景 B：两 token 均死 → 跳门户登录页 3001/login?redirect=...
场景 C：门户自身会话死 → 跳门户自己的 /login
场景 D：错误密码登录 → 仍显示"用户名或密码错误"（认证接口不参与刷新重放）
"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from qa_creds import require_creds  # noqa: E402

QA_USER, QA_PASS = require_creds()

QUOTA_BACKEND = "http://localhost:8003/api/v1/quota"


def api_login():
    body = json.dumps({"username": QA_USER, "password": QA_PASS}).encode()
    req = urllib.request.Request(
        f"{QUOTA_BACKEND}/auth/login", data=body,
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        data = json.loads(r.read())
    return data["data"]["access_token"], data["data"]["refresh_token"]


def corrupt(token: str) -> str:
    """保持 JWT 三段结构，破坏签名尾部——模拟过期/无效 token。"""
    return token[:-4] + "zzzz"


def new_ctx(browser, access, refresh):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_init_script(
        "try{localStorage.setItem('access_token', %r);"
        "localStorage.setItem('refresh_token', %r);}catch(e){}" % (access, refresh)
    )
    return ctx


def main():
    access, refresh = api_login()
    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # ---- 场景 A：坏 access + 有效 refresh → 静默自愈 ----
        ctx = new_ctx(browser, corrupt(access), refresh)
        page = ctx.new_page()
        try:
            page.goto("http://localhost:3003/qc/homepage-qc",
                      wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(2000)
            rows = page.locator(".el-table__row").count()
            final_token = page.evaluate("localStorage.getItem('access_token')")
            stayed = page.url.startswith("http://localhost:3003/")
            recovered = rows > 0 and final_token and final_token != corrupt(access)
            results.append(("A 静默自愈", recovered,
                            f"rows={rows} url={page.url[:60]} token已轮换={final_token != corrupt(access)}"))
        except Exception as e:
            results.append(("A 静默自愈", False, str(e)[:150]))
        finally:
            ctx.close()

        # ---- 场景 B：双 token 死 → 跳门户登录页 ----
        ctx = new_ctx(browser, corrupt(access), corrupt(refresh))
        page = ctx.new_page()
        nav_urls = []
        page.on("request", lambda req: nav_urls.append(req.url)
                if ":3001/login" in req.url and req.is_navigation_request() else None)
        try:
            page.goto("http://localhost:3003/qc/homepage-qc",
                      wait_until="domcontentloaded", timeout=30000)
            try:
                # location.replace 导航会中断当前 frame（ERR_ABORTED 属预期），捕获后等落地
                page.wait_for_url("**/login**", timeout=15000)
            except Exception:
                pass
            page.wait_for_load_state("domcontentloaded", timeout=10000)
            page.wait_for_timeout(1200)
            url = page.url
            first_nav = nav_urls[0] if nav_urls else "(未捕获)"
            # 断言首跳 URL（真实用户所见）：跨域后 3001 的 localStorage 不受 3003 注入影响，
            # 落地 URL 的 redirect=/ 是测试注入副作用（3001 也被注入坏 token 导致二次跳转），非产品行为
            ok = (first_nav.startswith("http://localhost:3001/login")
                  and "redirect=http%3A%2F%2Flocalhost%3A3003" in first_nav)
            results.append(("B 死会话跳门户登录", ok,
                            f"首跳={first_nav[:130]}"))
        except Exception as e:
            results.append(("B 死会话跳门户登录", False,
                            f"url={page.url[:80]} err={str(e)[:80]}"))
        finally:
            ctx.close()

        # ---- 场景 C：门户自身会话死 → 跳门户 /login ----
        ctx = new_ctx(browser, corrupt(access), corrupt(refresh))
        page = ctx.new_page()
        try:
            page.goto("http://localhost:3001/",
                      wait_until="domcontentloaded", timeout=30000)
            page.wait_for_url("**/login**", timeout=15000)
            page.wait_for_timeout(800)
            url = page.url
            ok = url.startswith("http://localhost:3001/login")
            results.append(("C 门户自身跳登录", ok, f"url={url[:90]}"))
        except Exception as e:
            results.append(("C 门户自身跳登录", False,
                            f"url={page.url[:80]} err={str(e)[:80]}"))
        finally:
            ctx.close()

        # ---- 场景 D：错误密码 → 正常报错，不触发刷新/跳转 ----
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        try:
            page.goto("http://localhost:3001/login",
                      wait_until="networkidle", timeout=20000)
            page.locator('input[type="text"]').first.fill(QA_USER)
            page.locator('input[type="password"]').first.fill("WrongPass@999")
            page.locator(".login-btn").click()
            page.wait_for_timeout(1200)
            msg = page.locator(".el-message").first.inner_text(timeout=5000)
            stayed = page.url.rstrip("/").endswith("/login")
            ok = "错误" in msg and stayed
            results.append(("D 错误密码正常报错", ok, f"msg={msg!r} url={page.url[:60]}"))
        except Exception as e:
            results.append(("D 错误密码正常报错", False, str(e)[:150]))
        finally:
            ctx.close()
        browser.close()

    passed = sum(1 for _, ok, _ in results if ok)
    for name, ok, detail in results:
        print(f"[{'OK  ' if ok else 'FAIL'}] {name}: {detail}")
    print(f"\n合计: {passed}/{len(results)}")


if __name__ == "__main__":
    main()
