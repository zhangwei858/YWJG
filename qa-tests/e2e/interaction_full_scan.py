"""交互层全量扫描：在 full_scan 的路由表上逐页点击 tab / 只读按钮 / 分页。

页面首屏正常不代表交互正常：筛选、切 tab、翻页、打开详情都会二次请求后端。
本脚本对每个动作单独统计 4xx/5xx、控制台异常和 Element Plus 错误提示。
只点击只读语义控件，绝不触达删除/提交/同步等写操作。
结果写 reports/interaction-full-scan.json。
"""
from __future__ import annotations

import json
import os
import re
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS = os.path.join(ROOT, "reports")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from full_scan import FRONTENDS, CHANNEL, api_login  # noqa: E402
from qa_creds import require_creds  # noqa: E402

require_creds()

# 只读语义按钮：点击会触发查询/展开/跳转详情，但不会改变数据
SAFE_TEXT = re.compile(r"^(查询|搜索|重置|刷新|刷新数据|详情|查看|查看详情|展开|更多|"
                       r"编辑|配置|管理|分析|查看报告|查看明细)$")
# 出现即跳过：写操作 / 导出 / 危险动作
DANGER_TEXT = re.compile(r"删除|停用|启用|提交|保存|确认|同步|导入|上传|导出|下载|发布|"
                         r"撤回|撤销|重置密码|重置口令")
MAX_ACTIONS = 8
MAX_TABS = 8


def action_failures(page, api_failures, console_errors, page_errors, toasts):
    fails = []
    for f in api_failures:
        fails.append(f"api: {f}")
    for c in console_errors:
        fails.append(f"console: {c}")
    for p in page_errors:
        fails.append(f"pageerror: {p}")
    for t in toasts:
        fails.append(f"toast: {t}")
    return fails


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

            api_failures: list[str] = []
            console_errors: list[str] = []
            page_errors: list[str] = []
            page.on("response", lambda r: (
                api_failures.append(f"{r.status} {r.url[-140:]}")
                if ("/api/" in r.url and r.status >= 400
                    and r.request.resource_type in ("xhr", "fetch")) else None))
            page.on("console", lambda m: console_errors.append(m.text[:300])
                    if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errors.append(str(e)[:300]))

            def reset():
                api_failures.clear()
                console_errors.clear()
                page_errors.clear()

            for route in cfg["routes"]:
                base_url = f"http://localhost:{cfg['port']}{route}"
                entry = {"frontend": name, "route": route, "actions": []}
                ok = True
                reset()
                try:
                    page.goto(base_url, wait_until="networkidle", timeout=30000)
                    page.wait_for_timeout(700)
                except Exception as e:
                    entry.update({"ok": False, "error": f"goto: {e}"[:300]})
                    results.append(entry)
                    print(f"[FAIL] {name}{route} 打开失败: {str(e)[:100]}")
                    continue

                # 1) 切换 tab（每个 tab 单独计一次）
                tab_labels = page.locator(".el-tabs__item")
                tabs = [tab_labels.nth(i) for i in range(min(tab_labels.count(), MAX_TABS))]
                for i, tab in enumerate(tabs):
                    try:
                        label = tab.inner_text(timeout=1500).strip()[:30]
                    except Exception:
                        continue
                    reset()
                    try:
                        tab.click(timeout=2500)
                        page.wait_for_load_state("networkidle", timeout=10000)
                        page.wait_for_timeout(400)
                        toasts = page.locator(
                            ".el-message--error, .el-notification--error").all_inner_texts()
                        fails = action_failures(page, api_failures, console_errors,
                                                page_errors, toasts)
                        entry["actions"].append({"action": f"tab:{label}", "fails": fails})
                        if fails:
                            ok = False
                    except Exception as e:
                        entry["actions"].append({"action": f"tab:{label}",
                                                 "fails": [f"click: {e}"[:200]]})
                        ok = False

                # 2) 只读按钮（按可见文案筛选；每点一次回到原路由，避免状态漂移）
                buttons = page.locator("button")
                clicked = 0
                seen = set()
                for i in range(buttons.count()):
                    if clicked >= MAX_ACTIONS:
                        break
                    btn = buttons.nth(i)
                    try:
                        if not btn.is_visible():
                            continue
                        text = btn.inner_text(timeout=800).strip()
                    except Exception:
                        continue
                    if not text or text in seen or not SAFE_TEXT.match(text):
                        continue
                    if DANGER_TEXT.search(text):
                        continue
                    seen.add(text)
                    reset()
                    try:
                        btn.click(timeout=2500)
                        page.wait_for_load_state("networkidle", timeout=10000)
                        page.wait_for_timeout(400)
                        toasts = page.locator(
                            ".el-message--error, .el-notification--error").all_inner_texts()
                        fails = action_failures(page, api_failures, console_errors,
                                                page_errors, toasts)
                        entry["actions"].append({"action": f"button:{text}", "fails": fails})
                        clicked += 1
                        if fails:
                            ok = False
                    except Exception as e:
                        entry["actions"].append({"action": f"button:{text}",
                                                 "fails": [f"click: {e}"[:200]]})
                        ok = False
                    # 弹窗/跳转后回到列表页，保证后续动作基于同一基线
                    try:
                        if page.url != base_url or page.locator(".el-dialog:visible").count():
                            page.goto(base_url, wait_until="networkidle", timeout=20000)
                            page.wait_for_timeout(400)
                    except Exception:
                        pass

                # 3) 分页下一页
                try:
                    nxt = page.locator(".el-pagination .btn-next").first
                    if nxt.count() and nxt.is_visible() and not nxt.is_disabled():
                        reset()
                        nxt.click(timeout=2500)
                        page.wait_for_load_state("networkidle", timeout=10000)
                        page.wait_for_timeout(400)
                        toasts = page.locator(
                            ".el-message--error, .el-notification--error").all_inner_texts()
                        fails = action_failures(page, api_failures, console_errors,
                                                page_errors, toasts)
                        entry["actions"].append({"action": "pagination:next", "fails": fails})
                        if fails:
                            ok = False
                except Exception:
                    pass

                entry["ok"] = ok
                bad = [a for a in entry["actions"] if a["fails"]]
                entry["failed_actions"] = bad
                results.append(entry)
                tag = "OK  " if ok else "FAIL"
                print(f"[{tag}] {name}{route} actions={len(entry['actions'])} "
                      f"failed={len(bad)}")
                for a in bad[:3]:
                    print(f"        {a['action']}: {a['fails'][:2]}")
            ctx.close()
        browser.close()

    failed = [r for r in results if not r.get("ok")]
    out = os.path.join(REPORTS, "interaction-full-scan.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"scanned": len(results), "failed": len(failed), "detail": results},
                  f, ensure_ascii=False, indent=1)
    print(f"\n=== 交互扫描 {len(results)} 页，异常 {len(failed)} 页 ===")
    for r in failed:
        print(f"  {r['frontend']}{r['route']}: "
              f"{[(a['action'], a['fails'][:2]) for a in r.get('failed_actions', [])][:4]}")
    print(f"报告 → {out}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
