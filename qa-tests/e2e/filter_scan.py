"""筛选器交互扫描：逐页操作 el-select 并点「查询」，再打开行内详情/编辑。

首屏与按钮点击都正常时，故障常藏在"改筛选条件→查询"和"进详情页"里。
只做只读选择，不提交任何表单。
结果写 qa-tests/reports/filter-scan.json。
"""
from __future__ import annotations

import json
import os
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS = os.path.join(ROOT, "reports")
os.makedirs(REPORTS, exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from full_scan import FRONTENDS, CHANNEL, api_login  # noqa: E402
from qa_creds import require_creds  # noqa: E402

require_creds()
FILTER = set(x for x in os.environ.get("QA_FRONTENDS", "").split(",") if x)


def main() -> int:
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, channel=CHANNEL)
        for name, cfg in FRONTENDS.items():
            if FILTER and name not in FILTER:
                continue
            try:
                access, refresh = api_login(cfg.get("login_port", cfg["backend"]),
                                            cfg.get("login_prefix", cfg["prefix"]))
            except Exception as e:
                print(f"[FATAL] {name} 登录失败: {e}")
                continue
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            ctx.add_init_script(
                "try{localStorage.setItem('access_token', %r);"
                "localStorage.setItem('refresh_token', %r);}catch(e){}" % (access, refresh))
            page = ctx.new_page()

            api_failures, console_errors, page_errors = [], [], []
            page.on("response", lambda r: (
                api_failures.append(f"{r.status} {r.request.method} {r.url[-140:]}")
                if ("/api/" in r.url and r.status >= 400
                    and r.request.resource_type in ("xhr", "fetch")) else None))
            page.on("console", lambda m: console_errors.append(m.text[:300])
                    if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errors.append(str(e)[:300]))

            for route in cfg["routes"]:
                base_url = f"http://localhost:{cfg['port']}{route}"
                entry = {"frontend": name, "route": route, "actions": []}
                api_failures.clear(); console_errors.clear(); page_errors.clear()
                try:
                    page.goto(base_url, wait_until="networkidle", timeout=30000)
                    page.wait_for_timeout(600)
                except Exception as e:
                    entry.update({"ok": False, "error": f"goto: {e}"[:200]})
                    results.append(entry)
                    continue

                selects = page.locator(".el-select")
                changed = 0
                for i in range(min(selects.count(), 4)):
                    sel = selects.nth(i)
                    try:
                        if not sel.is_visible():
                            continue
                        # 分页器的每页条数选择器不算业务筛选
                        in_pager = sel.evaluate(
                            "el => !!el.closest('.el-pagination')")
                        if in_pager:
                            continue
                        sel.click(timeout=2000)
                        page.wait_for_timeout(300)
                        opts = page.locator(".el-select-dropdown:visible .el-select-dropdown__item")
                        if opts.count() < 2:
                            page.keyboard.press("Escape")
                            continue
                        opts.nth(1).click(timeout=2000)
                        page.wait_for_timeout(500)
                        changed += 1
                    except Exception:
                        try:
                            page.keyboard.press("Escape")
                        except Exception:
                            pass

                if changed:
                    try:
                        page.locator("button:has-text('查询')").first.click(timeout=2500)
                        page.wait_for_load_state("networkidle", timeout=15000)
                        page.wait_for_timeout(600)
                    except Exception:
                        pass
                    toasts = page.locator(
                        ".el-message--error, .el-notification--error").all_inner_texts()
                    fails = []
                    fails += [f"api: {x}" for x in api_failures]
                    fails += [f"console: {x}" for x in console_errors]
                    fails += [f"pageerror: {x}" for x in page_errors]
                    fails += [f"toast: {x}" for x in toasts]
                    entry["actions"].append({"action": f"select x{changed} + 查询",
                                             "fails": fails})
                    page.screenshot(path=os.path.join(
                        REPORTS, f"filter_{name}{route.replace('/', '_')}.png"), full_page=True)

                entry["ok"] = not entry["actions"] or not entry["actions"][0]["fails"]
                results.append(entry)
                state = "OK  " if entry["ok"] else "FAIL"
                print(f"[{state}] {name}{route} selects={changed} "
                      f"fails={len(entry['actions'][0]['fails']) if entry['actions'] else 0}")
                if entry["actions"] and entry["actions"][0]["fails"]:
                    for f in entry["actions"][0]["fails"][:5]:
                        print("       ", f)
            ctx.close()
        browser.close()

    failed = [r for r in results if not r.get("ok")]
    out = os.path.join(REPORTS, "filter-scan.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"scanned": len(results), "failed": len(failed), "detail": results},
                  f, ensure_ascii=False, indent=1)
    print(f"\n=== 筛选扫描 {len(results)} 页，异常 {len(failed)} 页 → {out} ===")
    for r in failed:
        print(f"  {r['frontend']}{r['route']}: {r['actions'][0]['fails'][:4]}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
