# 复核状态台账 · 总控（2026-10-22 复核阶段）

> 阶段目标（复核阶段）：**只复核、只记录，不修改业务代码**。所有缺陷状态以本目录 `status/<unit>.md` 为准，
> 每完成一个单元即刻落盘，会话中断后可从本表接续。修复阶段同样每批落盘：状态回写 + `fix-log/` 留证。
> **复核阶段已全部完成（8/8 单元落盘）。修复阶段进行中：范围经用户确认为"代码可修项全做"，
> 分支 `fix/audit-2026-1022`，每批一 commit；A0（审计上下文收口）已完成，B3（uaca-pre 收尾）已完成，
> B1（共享包 10 条未修 + 跨单元转呈 5 条）已完成（含 B1 二轮前端会话簇与 B1e refresh 收敛），
> B2（cooperation-main 残余 4 条 + T-1 Portal 发送侧）已完成，**本单元未修清零**；
> 其余按下方队列推进（下一批 B5 quota）。**

## 状态词表

| 状态 | 含义 |
|---|---|
| 已修✅(工作区) | 未提交改动中已修复且有证据（读码+live 验证确认） |
| 已修✅(A0) / 已修✅(A0 收尾) | 修复阶段 A0 批（审计上下文收口）落地并 live 复验；"收尾"指复核时已判已修、本次闭其残留项 |
| 已修✅(B3) / 已修✅(B3 闭残留) | 修复阶段 B3 批（uaca-pre 收尾）落地并 live 复验；"闭残留"指复核时判已修但有残留面，本次补齐 |
| 复核通过 | fix-log 声明已修，本批读码/live 抽查属实 |
| 复核不符 | fix-log 声明已修但现状与声明不符（回归/覆盖），需返工 |
| 未修 | 缺陷仍存在，待修复批处理 |
| 未确认 | 复核发现缺陷不成立或已自然消失 |
| 延后-产品 | 需产品/甲方口径，不可单方面修 |
| 延后-迁移 | 需 DB 迁移/清洗规则先行 |
| 延后-其他批 | 根因在其他单元/共享包 |

## 单元进度与计数（全部落盘）

| 单元 | 条数 | 复核通过/已修 | 部分修复 | 未修 | 复核不符 | 未确认 | 延后 | 台账 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| shared-packages | 36 | 35（A0：SHR-017；B3：闭 SHR-012 回归〔原判"复核通过"，live 复验不成立〕、认领 SHR-024↔UACA-020；**B1 二轮 9 条 + CM-023 转呈 + SHR-003 本地副本 + 异常契约**；B1e：refresh 声明收敛与裸更新定案；**B2：SHR-011 Portal 发送侧 + 待修项 12「登出请求不带 Authorization」+ 待修项 13「登录 AT 不带 epoch」**） | — | 1（SHR-025 归 B7） | 0 | 0 | 0 | status/shared-packages.md |
| cooperation-main | 32 | 23（含 A0：CM-010；**B1 二轮/B1e 转呈闭口 5 条：CM-006 011 027 028 029**；**B2：CM-019 025 026 030 + T-1 发送侧**） | — | **0** | 0 | 0 | 9（其他批6/产品3） | status/cooperation-main.md |
| administration | 23 | 19 | — | 2（013 新功能/023 P3） | 0 | 0 | 0（016/018 归产品口径已计入未修列外，见台账） | status/administration.md |
| uaca-pre | 39 | **35**（B3 新修/闭残留 11 条 + SHR-024↔UACA-020 认领 + V6 权限补种） | 0 | 0 | 0 | 0 | 4（产品2〔016/024剩余〕/迁移1〔034〕/其他批1〔028〕） | status/uaca-pre.md |
| quota | 30 | 0 | — | 24 | 0 | 2（027/030） | 4（产品3/迁移1） | status/quota.md |
| bern-drg | 23 | 0 | — | 22 | 0 | 0 | 1（产品） | status/bern-drg.md |
| data-front | 33 | 1（DF-028 共享层） | — | 30 | 0 | 0 | 2（产品1/迁移1） | status/data-front.md |
| infra | 31 | 1（INFRA-017） | — | 30 | 0 | 0 | 0 | status/infra.md |
| **合计** | **247** | **114** | **0** | **109** | **0** | **2** | **20** | |

> 合计口径：247 = 条数列之和；各状态列相加 = 245，差的 2 条是 administration 的 ADMIN-016/018
> （复核时按"归产品口径"登记在状态列之外，见该行备注），列-行对齐由 B9 收尾统一订正。
> 本表由复核快照改为**随修复批滚动**：B1（二轮 + B1e）后 shared 25→35、coop 14→19；B2 后 coop 19→23（未修 4→0，本单元残余清零）。

## 修复阶段优先级队列

> 状态：**修复阶段进行中**。① ②（审计上下文收口 A0）已于 2026-10-22 15:41 完成并 live 复验，
> 落点与证据见 `fix-log/audit-context-A0-fix.md`；其余批次按队列推进。

1. **（已完成·A0）回归项**：CM-010 —— B3 重建 `public.sp_audit_log` 覆盖掉 B2 修复：现体不写 request_url/method，且改读 @app_role/@app_user_agent，导致 cooperation-main 应用层 @app_url/@app_method/@app_ua/@app_user_role 无消费方（仅 request_ip 生效）。修法落地：新增共享 `packages/shared-python/ywjg_common/audit_context.py`（8 个会话变量的唯一命名权威 + 请求中间件），六服务分发逐字相同的 `V*__unify_audit_context.sql` 重建 `sp_audit_log` 补齐 url/method，各服务本地/重复实现（uaca `core/audit_context.py`、cooperation `_set_request_context`）删除。
2. **（已完成·A0）工作区新隐患**：`packages/shared-python/ywjg_common/database.py` `_CTX_VARS` 未复位 @app_ip/@app_user_agent/@app_role（连接池串号，审计行写错 IP/角色）——已与第 1 项合并修：`_CTX_VARS` 引用 `audit_context.AUDIT_CONTEXT_VARS`，`set_user_context` 一条 SET 写满八项（缺项显式 NULL），`transaction()` 退出全量复位；单测断言"写入清单=复位清单"。
3. **（已完成·B3）uaca-pre 收尾**：5 未修（UACA-005/015/022/027/039）+ 6 部分修复（012/014/024/025/028/035/037 中的 012/014/025/035/037 已闭，024 转延后-产品、028 转延后-其他批）全部处理完毕；`fix-log/uaca-pre-fix.md` 已写（30 项 live 断言全 PASS + 真表重算 + 浏览器真实链路）；SHR-024↔UACA-020 正式认领；V6 补种 `training:question:manage`（ADMIN-008/T-1 转呈）。
   - **B3 期间发现并闭掉一处修复批自引入的回归**：SHR-012（commit `f89188c`）把 auth store 的 token 改为 writable computed 代理 localStorage，但 localStorage 非响应式源、依赖图为空的 computed 永久缓存首次求值 → 门户登录写入 token 后 `isLoggedIn` 仍为 false，守卫把 `/` 弹回 `/login`，**登录成功进不去门户**。修法：新增 `packages/shared/src/auth/token-epoch.ts` 版本号，getter 登记依赖 / setter 与三处绕过 store 的直写点（`request` 静默刷新与清理、`sso` 注入与 clear）bump。已复核通过 24 项中唯一被 live 推翻的一条，教训：**代理非响应式源的 computed 必须有可失效依赖**。
   - **探针数据**：本批 harness 已改为一进即幂等 `pre_clean()` + 写库归因 `qa-probe-cleanup`，回收重算 `sys_user/sys_role/sys_role_permission/audit_log` 残留 0/0/0/0；复核阶段记录的 `qa1022v_*` 属更早会话，仍待清（登记于 uaca-pre.md 风险 2）。
4. **（已完成·B1）共享层未修与转呈清零**：本单元复核台账 11 条未修中 10 条已闭（SHR-020/022/023/026/027/029/033/035/036 + CM-023 LIKE 转义），SHR-025 按归属转 B7 data-front；同时闭掉跨单元转呈 5 条——CM-006（refresh 丢 `org_id`）、CM-027（refresh 不校验角色软删）、CM-029 残余（降级键存储容量闸门）、CM-011/028（黑名单读侧随六服务 `dependencies.py` 收敛到共享 guard、rejectedTokens 随 `token-reject.ts` TTL+200 上限）。
   - 落点：`packages/shared-python/ywjg_common/{security,exceptions,redis_client,migration,sqlbind,database}.py`、`auth/{guard,auth_service,login_router}.py`、`packages/shared/src/{request,auth,sso}/**`；uaca 本地副本 `services/uaca-pre/backend/src/services/auth_service.py:246-269` 与共享件逐字对齐（**双路径 live**：8001 走共享、8002 走本地副本，同一套 27 项断言）。
   - 证据：单元 **79 passed**（`qa-tests/unit`，含 `test_shared_refresh_claims.py` 9、`test_local_key_store_cap.py` 5）+ node **12 passed**（`shared_session_safety.test.ts`）+ live `b1a_verify.py` 24 / `b1a_pw_verify.py` 15 / `b1b_verify.py` 62 / `b1c_verify.py` 18 / `b1e_verify.py` 27 / `b1e_cm029_verify.py` 10 全 PASS、六 SPA `vue-tsc --noEmit` 全 0；fix-log 见 `fix-log/shared-packages-fix.md`（第二轮 B1 章节）。
   - **转 B2 项已由 B2 兑现**：Portal.vue `SSO_LOGOUT` 发送侧 + 500ms `sendAuth` interval 停发（原 `:301/:309`）——见下条 5。
5. **（已完成·B2）cooperation-main 残余清零**：4 条未修（CM-019 门户 dept_name、CM-025 登录页扫码死功能与公网二维码、CM-026 /docs+/openapi.json 未鉴权暴露、CM-030 死导航组件）与 T-1 Portal 发送侧全部闭口，本单元未修由 4→0；同时闭掉两条他批挂账给本批的共享遗留——登录 AT 不带 `epoch`（B1 §四.6 与 UACA-006 注）、**本批 live 复验新发现的登出请求不带 Authorization**（拦截器在微任务里读已被同步清空的 localStorage → 黑名单写不出 → 旧 AT 继续可用；改前 P9b 实测 200，改后 401"令牌已注销"）。
   - 落点：`services/cooperation-main/**`（`dashboard_service.py:379-396`、`api/dashboard.ts:64`、`Login.vue`、`Portal.vue:266-346`、删除 `components/Layout/*` 三件）+ 必要越界三处：`packages/shared-python/ywjg_common/config.py:34-46`（`docs_urls` 唯一权威 + 六 `main.py` 分发）、`auth/auth_service.py:123-132`（登录侧 epoch）、`packages/shared/src/auth/index.ts:48-57/163-172`（登出请求自带 Authorization）。
   - 证据：`.logs/qa/b2_verify.py` **38/38**（含以 `APP_ENV=production` 真起 :8009 实例的 404/404/404 + /health 200 + 业务路由 401，与 CM-019 三条探针真表重算逐条相等）+ `.logs/qa/b2_portal_sso_verify.py` **15/15**（真实浏览器 window.open 子窗口、`SSO_LOGOUT` 后 `SSO_AUTH` 归零、子窗口凭据清空未被复活、旧 AT 后端 401、重登后新 token 再被采纳）；单元 `qa-tests/unit` **93 passed**（新增 `test_shared_token_policy.py` 14）+ node 12 passed；六 SPA `vue-tsc --noEmit` 全 0；探针回收 `sys_user/sys_role/t_admin_incident/audit_log = 0/0/0/0`，:8009 已退出。fix-log 见 `fix-log/cooperation-main-fix.md` 第二轮。
   - **仍留**：CM-015/017/024（产品口径）、CM-021/022/026 的 `env.conf` 侧（B8）、`sys_user.org_id=1` 悬挂数据（uaca 域写侧）。
6. **B5 quota**：24 未修，含 QUOTA-001（live 仍 500，错因转 1064 LIMIT 绑字符串）、002（$1 共用致 PF014 静默错值——症状掩盖型，最危险）、003 导出契约、004 部门 PUT 500。
7. **B6 bern-drg**：22 未修，P0 两条：001 anomalies int() 崩溃、002 假 404 真写库（先写后校验）；drg 库六表空，灌数据即爆发。
8. **B7 data-front**：30 未修，P0 三条原样：DF-001 大写标识符白名单、DF-002 水位漏数、DF-003 导入假成功。
9. **B8 infra**：30 未修，P0 三条：INFRA-001/002 compose env_file+网络、INFRA-003 nginx rewrite 顺序；INFRA-005 env.conf 口令在仓（行命中确认，未回显）。
10. **零散**：ADMIN-006 前端码表缺 `training:question:manage`（转 uaca V4 迁移补种）；ADMIN-013（新功能，产品排期）；ADMIN-023、physicians/export 扫描器误报（登记关闭）。

## 延后/关闭类登记（不当前修）

- 产品口径：QUOTA-017/019/020、BERNDRG-020、DF-021、CM-015/017/022(半)/024、ADMIN-016/018、UACA 1 条。
- 迁移先行：QUOTA-013、DF-029（df_batch 索引部分证伪）、ADMIN-018（唯一键撞存量重复）。
- 未确认（缺陷不成立）：QUOTA-027/030；UACA 触发面消失 0 条。
- 误报关闭：get-endpoint-scan "physicians/export 200 非 JSON" = xlsx 二进制，属扫描器断言缺陷（归 B8 扫描器侧）。
- fix-log 漏登补记：ADMIN-020（实际已修）、SHR-024（B3/V3 实质覆盖，待认领）。

## 已知工作区事实

- 六后端 8001/8002/8003/8004/8006/8007 均在线（/docs 200）。
- `reports/unauth-scan.json`=`[]`；`reports/get-endpoint-scan.json` 剩 1 条（已判误报）。
- fix-log 已有：administration / cooperation-main / shared-packages / **uaca-pre（B3）** / audit-context-A0。
- 六后端 8001/8002/8003/8004/8006/8007 于 2026-10-22 20:0x 由 `.logs/qa/restart-backends.sh` 整树重启（加载 B1e+B2 代码，六端口 /health 均 200）；`/docs` 在 `APP_ENV=development` 下仍 200（CM-026 的开关是环境驱动，生产切换见 B8）；
  前端 vite dev 门户 3001 与 uaca 3002 在线；六个 SPA `vue-tsc --noEmit` 全 exit=0。
- **复验陷阱（下批必读）**：Windows 下 uvicorn `reload=True` 是三层进程树（venv 启动器 → `run.py` 父进程持监听 socket →
  `--multiprocessing-fork` 子进程服务）。只杀 netstat 里的端口属主会留下孤儿子进程**用旧代码在同端口继续服务**，
  表现为"源码已有路由/新逻辑但 live 仍走旧行为"。restart 脚本已改为整树 kill + 端口未真空出即拒绝启动。
- 本目录（status/）为复核阶段唯一权威台账；ARGUS.md 计数与 8 份单元台账一致。
