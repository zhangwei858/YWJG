# 02 · E2E 回归测试报告（Playwright）

> 测试日期：2026-08-16 · 脚本：`qa-tests/e2e/run_e2e.py`（Playwright Chromium headless）
> 覆盖：5 个前端 · 53 条真实路由（从各前端 `src/router/index.ts` 提取，非虚构路径）
> 结论先行：**50/53 通过。3 个失败页全部定位到根因，其中 2 个与 API 层 BUG 同源**

---

## 一、测试方法

1. 逐路由导航 → 等待 `networkidle`
2. 三重判定：
   - **渲染**：页面非空白（正文文本长度 > 阈值）
   - **网络**：无 HTTP 5xx
   - **控制台**：无 JS 运行时错误
3. 每页截图存档：`qa-tests/e2e/screenshots/`（53 张）

## 二、总体结果

| 前端 | 端口 | 路由数 | 通过 | 失败 | 失败页 |
|---|---|---|---|---|---|
| cooperation-main | 3001 | 3 | 3 | 0 | — |
| uaca-pre | 3002 | 6 | 6 | 0 | — |
| quota | 3003 | 9 | 9 | 0 | — |
| administration | 3004 | 31 | 28 | 3 | 见下表 |
| bern-drg | 3006 | 6 | 6 | 0 | — |
| **合计** | — | **53** | **50** | **3** | — |

## 三、失败页明细（3 个）

| # | 页面 | 失败信号 | 根因 | 对应 BUG |
|---|---|---|---|---|
| 1 | `/medical-admin/credentials/expiry` | HTTP 500 `/api/v1/admin/credentials/expiry-alerts` + 控制台报错 | 后端 KeyError（`t_admin_cred_type` 异物） | **BUG-2** |
| 2 | `/medical-admin/committees` | HTTP 401 `/api/v1/admin/physicians?page=1&page_size=500` | 页面组件发出的请求未带 Authorization 头（curl 带 token 同接口 200，排除后端问题） | **BUG-7** |
| 3 | `/medical-admin/training/courses` | `TypeError: Cannot read properties of undefined (reading 'items')` at TrainingCourses-CCfdyYYP.js | 前端双重解包：拦截器已返回 `data.data`，页面又读 `res.data.items` | **BUG-6** |

### 关键交叉验证

- **失败页 1 与 API 报告的 BUG-2 是同一问题**的两个观测面（E2E 看到页面 500，API 测试看到接口 500）——前端本身无错
- **失败页 2**：抓包响应体 `{"code":401,"message":"未提供有效的认证令牌"}`，同接口 curl 带 token 200 → 后端认证正常，是前端请求发出方式问题
- **失败页 3**：后端接口 200 且结构正确 → 纯前端解包逻辑错误，同类错误共 5 处（TrainingCourses 2 处、TrainingScores 1 处等）

## 四、通过页中的隐性损伤（页面能打开，功能已受损）

这些页面 E2E 判定"通过"（无 500、无 JS 错误、有渲染），但结合 API 层测试确认存在功能性损伤，**仅靠截图回归测不出来**：

| 页面 | 表现 | 损伤 | 对应 BUG |
|---|---|---|---|
| 领导驾驶舱 `/leader-dashboard` | 页面正常渲染 | 任务/告警筛选永远无结果（后端枚举值 `t_admin_credential` vs 前端判断 `credential`） | BUG-8 |
| 资质列表 `/medical-admin/credentials` | 列表有数据 | "资质类型"列空白；类型筛选失效 | BUG-4、BUG-5 |
| 资质申请表单 | 表单可填写可提交 | 提交必 422（后端要求字段名 `t_admin_cred_type`） | BUG-3（P0） |
| quota 质量看板 | 看板有数据 | 分类显示英文短码（credential/consult）而非中文 | BUG-9 |

> 这正是"E2E + API + 后端"三层测试互补的价值：53 页里只有 3 页显性失败，但 API 层再往下挖，实际功能性损伤面是 8 个页面/场景。

## 五、截图抽验说明

- 53 张截图全部落盘（`qa-tests/e2e/screenshots/*.png`）
- 抽验方式：失败页截图与控制台日志、网络请求三方对照，结论一致
- 通过页最低文本量 172 字符（登录页），最高 1475 字符（uaca-pre 工作台），无空白页

## 六、复跑

```bash
cd qa-tests
PLAYWRIGHT_BROWSERS_PATH=.playwright-browsers ../services/.venv/bin/python e2e/run_e2e.py
# 结果写入 reports/e2e-scan.json，截图覆盖写入 e2e/screenshots/
```
