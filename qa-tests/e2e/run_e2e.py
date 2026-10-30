"""E2E 回归测试（webapp-testing skill）：5 个前端全路由遍历。

每页检查：加载无白屏、无 JS 控制台错误、无 5xx 网络请求、核心元素渲染。
认证方式：对每个服务的后端 API 登录拿 token，通过 add_init_script 注入
localStorage（前端已移除硬编码自动登录，测试不再依赖它）。
截图存 e2e/screenshots/。
结果写 reports/e2e-scan.json。
"""
import json
import os
import sys
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
SCREEN_DIR = os.path.join(ROOT, "screenshots")
os.makedirs(SCREEN_DIR, exist_ok=True)

sys.path.insert(0, os.path.dirname(ROOT))
from qa_creds import require_creds  # noqa: E402

QA_USER, QA_PASS = require_creds()
# 这对凭据由执行者按 qa-tests/seed_test_data.sql 建到"测试实例"（id 9002，角色 admin → is_admin 绕过权限点）；
# 生产库不存在此账号。源码不再内置口令（INFRA-025）。

# 5 个前端 × 主要路由（从各前端 src/router/index.ts 真实提取）
# backend: 该前端对应后端端口（API 登录用）
FRONTENDS = {
    "cooperation-main": {
        "base": "http://localhost:3001",
        "backend": "http://localhost:8001/api/v1/cooperation",
        "routes": ["/login", "/", "/leader-dashboard"],
    },
    "uaca-pre": {
        "base": "http://localhost:3002",
        "backend": "http://localhost:8002/api/v1/uaca",
        "routes": ["/", "/users", "/roles", "/dicts", "/system-config", "/audit-logs"],
    },
    "quota": {
        "base": "http://localhost:3003",
        "backend": "http://localhost:8003/api/v1/quota",
        "routes": ["/", "/analytics/overview", "/analytics/records",
                   "/analytics/accreditation", "/analytics/assessment-overview",
                   "/analytics/medical-service", "/analytics/hqms-single-disease",
                   "/qc/homepage-qc", "/qc/record-qc", "/qc/metrics/dashboard",
                   "/qc/metrics/config"],
    },
    "administration": {
        "base": "http://localhost:3004",
        "backend": "http://localhost:8004/api/v1/admin",
        "routes": ["/", "/medical-admin/physicians", "/medical-admin/departments",
                   "/medical-admin/credentials", "/medical-admin/credentials/approval",
                   "/medical-admin/credentials/expiry", "/medical-admin/committees",
                   "/medical-admin/assessments", "/medical-admin/virtues",
                   "/medical-admin/training/courses", "/medical-admin/training/exams",
                   "/medical-admin/training/scores", "/medical-admin/schedules",
                   "/medical-admin/notices", "/medical-admin/policies",
                   "/medical-admin/surveys", "/medical-admin/med-admin",
                   "/medical-admin/supervisions", "/medical-admin/consultations",
                   "/medical-admin/surgery-reports", "/medical-admin/core-systems",
                   "/medical-quality/ward-rounds", "/medical-quality/drug-usage",
                   "/medical-quality/mdt", "/medical-quality/new-tech",
                   "/medical-quality/incidents", "/medical-quality/complaints",
                   "/medical-quality/risks/rules", "/medical-quality/risks/alerts"],
    },
    "bern-drg": {
        "base": "http://localhost:3006",
        "backend": "http://localhost:8006/api/v1/drg",
        "routes": ["/", "/drg-query", "/quality-dashboard",
                   "/anomalies", "/groups/analysis",
                   "/indicator-reports/drg-structure",
                   "/excel-reports/physician-capability", "/excel-reports/medical-safety",
                   "/excel-reports/medical-quality", "/excel-reports/single-disease",
                   "/excel-reports/surgery-analysis",
                   "/tools/drg2-vs-drg3"],
    },
    "data-front": {
        "base": "http://localhost:3007",
        # data-front 无独立登录接口（SSO 子服务），token 由 uaca 签发全局有效
        "backend": "http://localhost:8002/api/v1/uaca",
        "routes": ["/", "/connections", "/views", "/views/mapping/1",
                   "/tasks", "/batches", "/preview", "/imports"],
    },
}

# 控制台错误白名单（无害告警）
IGNORE_CONSOLE = ("favicon", "Download the Vue Devtools", "[vite]", "sourcemap",
                  "Autofocus processing", "non-serializable")


def api_login(backend_base):
    """对服务后端 API 登录，返回 (access_token, refresh_token)。"""
    body = json.dumps({"username": QA_USER, "password": QA_PASS}).encode()
    req = urllib.request.Request(
        f"{backend_base}/auth/login", data=body,
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        data = json.loads(r.read())
    return data["data"]["access_token"], data["data"]["refresh_token"]


def resolve_df_mapping_route():
    """动态解析 data-front 映射页真实视图 ID（df_view_def 种子 ID 不保证从 1 开始）。"""
    try:
        access, _ = api_login(FRONTENDS["data-front"]["backend"])
        req = urllib.request.Request(
            "http://localhost:8007/api/v1/df/views",
            headers={"Authorization": f"Bearer {access}"}, method="GET",
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            views = json.loads(r.read())["data"]
        first = views[0]["id"]
        FRONTENDS["data-front"]["routes"] = [
            f"/views/mapping/{first}" if r.startswith("/views/mapping/") else r
            for r in FRONTENDS["data-front"]["routes"]
        ]
        print(f"[INIT ] data-front 映射页使用视图 ID={first}")
    except Exception as e:
        print(f"[INIT ] data-front 视图列表获取失败，保留静态路由: {e}")


def scan_page(page, name, base, route, results):
    console_errors = []
    bad_requests = []
    handlers = []

    pageerrors = []

    def on_console(msg):
        if msg.type == "error" and not any(k in msg.text for k in IGNORE_CONSOLE):
            console_errors.append(msg.text[:300])

    def on_pageerror(err):
        # 2026-10-31 整合排障：未处理 Promise 拒绝不走 console.error，需单独捕获
        pageerrors.append(str(err)[:300])

    def on_response(resp):
        if resp.status >= 500:
            bad_requests.append(f"{resp.status} {resp.url[:160]}")

    page.on("console", on_console)
    page.on("response", on_response)
    page.on("pageerror", on_pageerror)

    entry = {"frontend": name, "route": route, "url": f"{base}{route}"}
    try:
        page.goto(f"{base}{route}", wait_until="networkidle", timeout=20000)
        page.wait_for_timeout(800)
        # 白屏检测：body 无可见文本
        body_text = page.locator("body").inner_text(timeout=5000).strip()
        blank = len(body_text) < 10
        # 截图
        safe = route.replace("/", "_") or "_root"
        shot = os.path.join(SCREEN_DIR, f"{name}{safe}.png")
        page.screenshot(path=shot, full_page=False)
        entry.update({
            "ok": not blank and not console_errors and not bad_requests,
            "blank_page": blank,
            "console_errors": console_errors[:5],
            "page_errors": pageerrors[:5],
            "http_5xx": bad_requests[:5],
            "text_len": len(body_text),
            "screenshot": os.path.relpath(shot, ROOT),
        })
    except Exception as e:
        entry.update({"ok": False, "error": str(e)[:250]})
    finally:
        page.remove_listener("console", on_console)
        page.remove_listener("response", on_response)
    results.append(entry)
    status = "OK " if entry.get("ok") else "FAIL"
    detail = entry.get("error") or f"console={len(console_errors)} pageerr={len(pageerrors)} 5xx={len(bad_requests)} blank={entry.get('blank_page')}"
    print(f"[{status}] {name} {route}  {detail[:120]}")


def test_portal_cards(browser, results):
    """门户卡片跳转测试（盲区补齐：验证 window.open 目标与页面可达）。

    覆盖 bug 场景：本地 dist 被生产模式构建（.env.production 相对路径）污染后，
    卡片跳到 localhost:3001/admin/... 导致 404。直达路由测试无法发现。
    """
    # 卡片标题 → 期望跳转前缀（与 Portal.vue APP_URLS 默认值一致）
    cards = [
        ("DRG综合运行分析", "http://localhost:3006"),
        ("医疗质控与安全预警", "http://localhost:3004/medical-quality"),
        ("医务综合与人员管理", "http://localhost:3004/medical-admin"),
        ("宏观决策与绩效评审", "http://localhost:3003/analytics"),
        ("医疗质控与指标运维", "http://localhost:3003/qc"),
        ("用户中心", "http://localhost:3002"),
        ("数据集成和公共计算", "http://localhost:3007"),
    ]
    try:
        access, refresh = api_login(FRONTENDS["cooperation-main"]["backend"])
    except Exception as e:
        print(f"[FAIL] portal-cards 登录失败: {e}")
        results.append({"frontend": "portal-cards", "route": "login", "ok": False, "error": str(e)[:250]})
        return

    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    ctx.add_init_script(
        "try{localStorage.setItem('access_token', %r);"
        "localStorage.setItem('refresh_token', %r);}catch(e){}" % (access, refresh)
    )
    page = ctx.new_page()
    page.goto("http://localhost:3001/", wait_until="networkidle", timeout=20000)
    page.wait_for_timeout(800)

    for title, expect_prefix in cards:
        entry = {"frontend": "portal-cards", "route": f"card:{title}"}
        try:
            card = page.locator(".svc-card").filter(has_text=title).first
            card.scroll_into_view_if_needed(timeout=5000)
            with page.expect_popup(timeout=10000) as pop:
                card.click()
            sub = pop.value
            sub.wait_for_load_state("domcontentloaded", timeout=15000)
            # 轮询等 SSO postMessage 注入 + Vue 挂载出真实内容（固定 sleep 会偶发抢跑）
            try:
                sub.wait_for_function(
                    "document.body && document.body.innerText.trim().length > 10",
                    timeout=10000)
            except Exception:
                pass
            sub.wait_for_timeout(500)
            url = sub.url
            body = sub.locator("body").inner_text(timeout=5000).strip()
            ok = url.startswith(expect_prefix) and len(body) > 10
            entry.update({"ok": ok, "popup_url": url[:160], "text_len": len(body)})
            status = "OK " if ok else "FAIL"
            print(f"[{status}] portal-card {title} → {url[:100]}")
        except Exception as e:
            entry.update({"ok": False, "error": str(e)[:250]})
            print(f"[FAIL] portal-card {title}  {str(e)[:120]}")
        results.append(entry)
    ctx.close()


def main():
    results = []
    resolve_df_mapping_route()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, channel="chromium")
        for name, cfg in FRONTENDS.items():
            # 每个前端独立 context：API 登录后注入 token 到 localStorage
            try:
                access, refresh = api_login(cfg["backend"])
                ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                ctx.add_init_script(
                    "try{localStorage.setItem('access_token', %r);"
                    "localStorage.setItem('refresh_token', %r);}catch(e){}" % (access, refresh)
                )
                page = ctx.new_page()
                print(f"[LOGIN] {name} API 登录成功")
            except Exception as e:
                print(f"[LOGIN] {name} API 登录失败（按未登录态扫描）: {e}")
                ctx = browser.new_context(viewport={"width": 1440, "height": 900})
                page = ctx.new_page()
            for route in cfg["routes"]:
                scan_page(page, name, cfg["base"], route, results)
            ctx.close()
        # 门户卡片跳转（跨服务 window.open 链路，直达路由之外的盲区）
        test_portal_cards(browser, results)
        browser.close()

    summary = {
        "total": len(results),
        "ok": sum(1 for r in results if r.get("ok")),
        "failed": sum(1 for r in results if not r.get("ok")),
        "pages": results,
    }
    out = os.path.join(ROOT, "..", "reports", "e2e-scan.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"\n合计: {summary['ok']}/{summary['total']} 页通过 → {out}")


if __name__ == "__main__":
    main()
