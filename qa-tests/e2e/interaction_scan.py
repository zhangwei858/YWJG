"""交互层冒烟：52 页逐页点击「查询/搜索/重置」按钮与分页器。

覆盖"页面加载正常但交互才触发"的故障：按钮点击 → API 请求 → 错误捕获。
只做只读交互（查询/翻页/打开弹窗不算写），不提交任何表单。
结果写 reports/interaction-scan.json。
"""
from __future__ import annotations

import json
import os

from playwright.sync_api import sync_playwright

from importlib.util import spec_from_file_location, module_from_spec

# 复用 deep_scan 的路由表与登录函数
_spec = spec_from_file_location("deep_scan", os.path.join(os.path.dirname(os.path.abspath(__file__)), "deep_scan.py"))
_ds = module_from_spec(_spec)
_spec.loader.exec_module(_ds)
FRONTENDS = _ds.FRONTENDS
api_login = _ds.api_login

REPORTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "reports")

# 可安全点击的按钮文案（只读语义）
SAFE_BUTTONS = ["查询", "搜索", "重置", "刷新", "刷新数据"]


def main():
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, channel="chromium")
        for name, cfg in FRONTENDS.items():
            try:
                access, refresh = api_login(cfg["backend"], cfg["prefix"])
            except Exception as e:
                print(f"[FATAL] {name} 登录失败: {e}")
                continue

            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            ctx.add_init_script(
                "try{localStorage.setItem('access_token', %r);"
                "localStorage.setItem('refresh_token', %r);}catch(e){}" % (access, refresh))
            page = ctx.new_page()
            api_failures, console_errors = [], []
            page.on("response", lambda r: (
                api_failures.append(f"{r.status} {r.url[-110:]}")
                if (("/api/" in r.url) and r.status >= 400 and r.request.resource_type in ("xhr", "fetch"))
                else None))
            page.on("console", lambda m: console_errors.append(m.text[:150]) if m.type == "error" else None)

            for route in cfg["routes"]:
                api_failures.clear(); console_errors.clear()
                entry = {"frontend": name, "route": route, "actions": []}
                try:
                    page.goto(f"http://localhost:{cfg['port']}{route}",
                              wait_until="networkidle", timeout=25000)
                    page.wait_for_timeout(600)

                    # 1) 安全按钮逐个点击（每击一次等请求落地）
                    for label in SAFE_BUTTONS:
                        btn = page.locator(f"button:has-text('{label}')").first
                        if btn.count() == 0 or not btn.is_visible():
                            continue
                        try:
                            btn.click(timeout=2500)
                            page.wait_for_load_state("networkidle", timeout=8000)
                            page.wait_for_timeout(400)
                            entry["actions"].append(f"click:{label}")
                        except Exception:
                            continue

                    # 2) 分页器"下一页"（存在才点）
                    nxt = page.locator(".el-pagination .btn-next").first
                    if nxt.count() and nxt.is_visible():
                        try:
                            nxt.click(timeout=2500)
                            page.wait_for_load_state("networkidle", timeout=8000)
                            page.wait_for_timeout(400)
                            entry["actions"].append("click:next-page")
                        except Exception:
                            pass

                    ok = (not api_failures) and (not console_errors)
                    entry.update({"ok": ok,
                                  "api_failures": list(api_failures)[:6],
                                  "console_errors": list(console_errors)[:4]})
                    tag = "OK " if ok else "FAIL"
                    print(f"[{tag}] {name}{route}  actions={entry['actions']}"
                          f" api_err={len(api_failures)} console_err={len(console_errors)}")
                except Exception as e:
                    entry.update({"ok": False, "error": str(e)[:200]})
                    print(f"[FAIL] {name}{route}  {str(e)[:100]}")
                results.append(entry)
            ctx.close()
        browser.close()

    failed = [r for r in results if not r.get("ok")]
    out = os.path.join(REPORTS, "interaction-scan.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"scanned": len(results), "failed": len(failed), "detail": results},
                  f, ensure_ascii=False, indent=1)
    print(f"\n=== 交互扫描 {len(results)} 页，异常 {len(failed)} 页 ===")
    for r in failed:
        print(f"  {r['frontend']}{r['route']}: api={r.get('api_failures', [])[:3]} console={r.get('console_errors', [])[:2]}")
    print(f"报告 → {out}")


if __name__ == "__main__":
    main()
