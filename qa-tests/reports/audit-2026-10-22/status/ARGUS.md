# 复核状态台账 · 总控（2026-10-22 复核阶段）

> 阶段目标（复核阶段）：**只复核、只记录，不修改业务代码**。所有缺陷状态以本目录 `status/<unit>.md` 为准，
> 每完成一个单元即刻落盘，会话中断后可从本表接续。修复阶段同样每批落盘：状态回写 + `fix-log/` 留证。
> **复核阶段已全部完成（8/8 单元落盘）。修复阶段进行中：范围经用户确认为"代码可修项全做"，
> 分支 `fix/audit-2026-1022`，每批一 commit；A0（审计上下文收口）已完成，B3（uaca-pre 收尾）已完成，
> B1（共享包 10 条未修 + 跨单元转呈 5 条）已完成（含 B1 二轮前端会话簇与 B1e refresh 收敛），
> B2（cooperation-main 残余 4 条 + T-1 Portal 发送侧）已完成，**本单元未修清零**；
> **B5 quota 四批全部完成**：Q1 部门域（004/011/016）+ Q2 指标域（006/007/014/021/022 复验/023/031 新发现）
> + Q3 医疗分析 P0（001/002/003/005）+ **Q4 口径/死数据/P3 簇（008 009 010 012 015 018 024 025 026 028 029 033 + 新登记 034）**，
> （Q1/Q2 42/42 + Q3 48/48 + **Q4 100/100** live PASS；V5 迁移已应用，Q3/Q4 均无结构变更），**quota 未修 24→0，本单元残余清零**；
> **B6 bern-drg 完成**：N1 异常域（001/002/008/011 + 新登记 024）+ N2 分析/报表口径（003/004/005/006/007/012/013/019/022/023 + 新登记 025/028/029）
> + N3 前端接线（009/010/015/016/017/018/021）+ 收尾新登记 031，**`.logs/qa/b6_verify.mjs` 87/87 PASS · 0 FAIL · 1 登记待修**，
> **bern-drg 未修 22→0，本单元残余清零**（条数 23→30：新登记 7 条，其中 030 延后-迁移、026 延后-产品）。**
> **B7a data-front 同步/导入写侧完成**：DF-001 002 003 004 005 006 009 015 016 017 020 022 024 026 032（15 条，含 P0 三条 001/002/003 与尾迁移 V4），
> **`.logs/qa/b7_verify.mjs` 55/55 PASS · 0 FAIL · 6 登记待修**，data-front 未修 30→15（同步/导入写侧本单元清零；残余 15 条 = B7b 配置调度监控 10 条 + B7c 前端契约/数据面 4 条 + DF-012 归 B8 infra）。
> 其余按下方队列推进。**
> **B7b data-front 配置/调度/监控完成**：DF-007 008 011 014 018 023 025 030 031 033 + 前端契约面 027（被出口改造顺带收口）共 11 条 + 尾迁移 V5，
> **`.logs/qa/b7b_verify.mjs` 63/63 PASS · 0 FAIL**、`pytest qa-tests/unit -q` **203 passed**（本批净增 72）、`schema_check.py` **ERROR=0**、六份 SPA `vue-tsc --noEmit` 各 exit=0 零输出、锚点闸门 **114/114**；
> **B7a harness 同批复跑 55/55 PASS · 0 FAIL**（DF-025 信封改造要求旧 harness 跟着改读取形状，不是回归）。
> data-front 未修 15→**4**（B7c 3〔010 013 019〕+ B8 1〔012〕）。
> **B7c data-front 前端契约/数据面完成**：DF-010 导入结果契约（三态 `imported/rejected/duplicate`，前端按后端真实形状消费）、DF-013 敏感列精确清单（30 列 + 字符类型门，正反向都有 live 断言）、DF-019 预览投影/计数缓存/翻页上界（80 列、30s、10000 行），并收口共享层 SHR-025（`enableLocalLogin`，data-front 关闭本地登录）。
> **`.logs/qa/b7c_verify.mjs` 25/25 PASS · 0 FAIL · 1 决策登记**、`pytest qa-tests/unit -q` **250 passed**、六份 SPA `vue-tsc --noEmit` 全清；B7a/B7b 同批复跑 **55/55**、**63/63**。
> data-front 未修 4→**1**（仅 DF-012 归 B8 infra）；shared-packages 未修 1→**0**。其余按下方队列推进（**下一批 B8 infra**）。**
> **B8a infra 编排/启动链完成**：INFRA-001 002 004 005 010 011 015 021 022 029 031（11 条）+ data-front 转呈 DF-012 + DF-028 残留，
> **`.logs/qa/b8a_verify.mjs` 63/63 PASS · 0 FAIL**（14 组 `start-prod.sh check` 构造输入、4 组容量脚本阈值、37 条静态/YAML/CI 断言），锚点闸门 **55/55**；
> `bash -n` 四脚本通过。本机无 docker/nginx，`compose config -q`/`nginx -t` 未执行（compose 用 PyYAML 解析断言、`check` 不触 docker 真跑），CI 已加 `compose-config` 作业补位。
> infra 未修 30→**19**（B8b 网关 5 + B8c 备份 4 + B8d 其余 10）；data-front 未修 1→**0**。**下一批 B8b 网关路由与安全**。**
> **B8b infra 网关完成**：INFRA-003 012 018 023 028（5 条），
> **`.logs/qa/b8b_verify.mjs` 47/47 PASS · 0 FAIL**——下载官方 nginx 1.25.5 真跑 `nginx -t`，
> 起 12 个哑后端验证：6 条静态资源去前缀命中对应前端、6 条 API 原样透传、未知 /api 404 JSON、
> 80→443 保留 query、五项安全头、`Server` 无版本、Cache-Control 恰一条、uaca 登录限流打满后 quota 仍 200。
> 证书侧新增 `check-certs.sh`/`gen-self-signed.sh` 并由 `start-prod.sh:181` 前置 fail-fast；CI 加 `gateway-config` 真跑镜像 `nginx -t`。
> infra 未修 19→**14**（B8c 备份 4 + B8d 其余 10）。**下一批 B8c 备份恢复链路**。**
> **B8c infra 备份恢复完成**：INFRA-006 007 008 009（4 条），**`.logs/qa/b8c_verify.mjs` 37/37 PASS · 0 FAIL · 2 SKIP**
> ——假 docker 驱动 mysqldump/mysql，gzip/openssl/sha256sum 真实执行：失败零残留、特殊字符口令原样、
> AES-256 加密往返、异地副本哈希校验、损坏/截断/域库数不符均在碰库前中止、正常恢复先快照后导入。
> 2 SKIP = Windows 无 POSIX 权限位（700/600），由脚本静态断言 + Linux 部署环境保证。
> infra 未修 14→**10**（全部 B8d）。**下一批 B8d SPA/监控/CI/QA/迁移锁/分区**。**
> **B8d infra 收尾完成**：INFRA-013 014 016 019 020 024 025 026 027 030（10 条），
> **`.logs/qa/b8d_verify.mjs` 177/177 PASS · 0 FAIL**——真起 spa_server（并发/回退/HEAD/502）、假 docker 驱动 slow_sql、
> 假 git 仓库真跑 release meta、桩连接驱动迁移锁重试、临时仓库树向 schema_check 注入四类违规、分区期望值独立重算。
> 验证中发现并修掉两处真问题：代理响应重复 `Content-Length`、`require_creds()` 退出码 1≠文档 2。
> 本机无 docker/MySQL，镜像构建与 `--apply` 补分区未执行（延后-环境）。**infra 未修 10→0，本单元清零**。
> **B9 零散项与收尾登记完成**：ADMIN-006 播种残留（uaca V6 补种 `training:question:manage`）、ADMIN-023（已阅软删态复活与幂等计数）、
> 跨单元 BERNDRG-032 收敛（五个 SPA 统一 `@ywjg/shared/export`，按归属单元各计一条：ADMIN-024 / QUOTA-035 / UACA-040）、
> 扫描器下载型端点误报关闭（get-endpoint 164/164、problems=[]），并补登 ADMIN-020 的 fix-log 缺记。
> **`.logs/qa/b9_verify.mjs` 52/52 PASS · 0 FAIL · 0 SKIP**、`pytest qa-tests/unit -q` **250 passed**、六份 SPA `vue-tsc --noEmit` 全 exit=0；
> **administration 未修 2→0**（ADMIN-013 转延后-产品），条数 23→24；quota 34→35、uaca-pre 39→40。
> **全部 8 个单元未修清零，本轮修复范围（代码可修项）已收口**。
> **M1 迁移批完成（2026-10-24）**：QUOTA-013、BERNDRG-030、UACA-034、DF-029、ADMIN-018 五项落地——
> ① `bern-drg V5` 重建 `v_drg_mr_wide` 末尾加软删过滤（030，下游 24 个统计点同源受益）；
> ② `data-front V6` 补 `uk_conn_name_alive` 生成列唯一键、三张 ODS 明细组合唯一键、两个 `ON DELETE SET NULL` 外键（029）；
> ③ `administration V7` 补 `uk_core_exec_slot(..., exec_slot_alive)`（018，存量重复预检即中止、不删台账）；
> ④ `audit_partitions.py` 改逐月边界集合判定 + 中间洞切分，CI 加"干跑发现缺口→apply→复验"三步，live 补齐 `public.audit_log` 的 2026-11 分区（034）；
> ⑤ QUOTA-013 **归属查证关闭**（`t_drg_cn_catalog` 由 bern-drg V1 在共享 `drg` schema 建，quota V3 只负责 `t_drg_cn_drg/weight`，且 029/034 后 quota 已无引用，无需补表）。
> 同批复验新登记并修掉 **ADMIN-025**（B8d/INFRA-019 部门写接口迁入 administration 时丢失局部更新/父科室/必填项/org 归属四项保护，已按 QUOTA-004/011/016 原口径补齐）。
> **`.logs/qa/m1_verify.mjs` 31/31 PASS · 0 FAIL**；回归：b6 **88/88**、b5 **42/42**、b5_q3 **48/48**、b5_q4 **100/100**、b7 **56/56**、b7b **63/63**、b7c **25/25**、b8a~b8d **63/47/37/177**、b9 **52/52**、b1a/b1b/b1c/b1e(+cm029) **24/62/18/27/10**、b2 **38/38**、b3 **19/19**、b1a_pw **15/15**、b3_role_pw **11/11**、单元 **250 passed**、`schema_check.py` ERROR=0。`b2_portal_sso_verify.py` 需门户前端 :3001，未在本次会话启动，未重跑（其 B2 首轮已全绿）。**
> **M2 环境清理完成（2026-10-24）**：① 库内探针**业务表残留全 0**（b6 探针按 id 段/前缀回收
> fee 13 / oper 5 / diag 5 / anomaly 9 / group 6 / mr 14 / dept 2，真实种子保留 `t_drg_cn_drg=674`、`t_drg_cn_weight=674`、
> `t_drg_hqms=10`）；`public.audit_log` 内 `QAB6/QA_B5/QAB7/QAM1/QA_B1` 标记行（32/154/27/8/23）按追加写语义**保留不删**。
> ② 文件层：删掉 `.logs/qa` 一次性探针与临时日志（b6_* 探查脚本与视图转储、b5 q3/q4 splice、b2_dbg_logout、
> restart/vite/prod 日志、`__pycache__`、`tmp/` 临时令牌与响应快照、`tools/nginx.zip`）与**三份含明文令牌的文件**；
> 保留全部 verify/gate/seed/lib/engine 脚本与 `.out` 证据、`b7*_backup_*.json`、`tools/nginx-1.25.5`。
> ③ 运行面：六后端 `/health` 全 200，仅 8001/8002/8003/8004/8006/8007 + 3308 在听，3001/3002 与无主端口均无；
> 陈旧 `audit-*.log/pid` 与前端旧日志清除，`.logs/dev/` 只剩在跑后端的日志。
> 全部改动**未提交、未推送**。
> **工具纪律（用户在 B6 前定案）**：从 B6 起，新的验证/测试脚本一律用 **Node** 写（不再新增 Python harness）；
> 真表独立重算所需的 MySQL 访问通过把 `mysql2` 装进 devDependencies 解决；已存在的 `b5_*` Python harness 保留复用、不主动移植。**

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
| shared-packages | 36 | 36（A0：SHR-017；B3：闭 SHR-012 回归〔原判"复核通过"，live 复验不成立〕、认领 SHR-024↔UACA-020；**B1 二轮 9 条 + CM-023 转呈 + SHR-003 本地副本 + 异常契约**；B1e：refresh 声明收敛与裸更新定案；**B2：SHR-011 Portal 发送侧 + 待修项 12「登出请求不带 Authorization」+ 待修项 13「登录 AT 不带 epoch」**；**B7c：SHR-025 `enableLocalLogin`**） | — | **0** | 0 | 0 | 0 | status/shared-packages.md |
| cooperation-main | 32 | 23（含 A0：CM-010；**B1 二轮/B1e 转呈闭口 5 条：CM-006 011 027 028 029**；**B2：CM-019 025 026 030 + T-1 发送侧**） | — | **0** | 0 | 0 | 9（其他批6/产品3） | status/cooperation-main.md |
| administration | **25** | **23**（复核 18 + **B9：006 闭播种残留 / 023 复活+幂等计数 / 024 CSV 防护新登记** + **M1：018 唯一键** + **M1 附带：025 部门写接口迁移面回归**） | — | **0** | 0 | 0 | 2（产品：013 新功能 / 016） | status/administration.md |
| uaca-pre | **40** | **37**（B3 新修/闭残留 11 条 + SHR-024↔UACA-020 认领 + **B9：040 CSV 防护新登记** + **M1：034 分区滚动**；V6 权限补种已应用） | 0 | 0 | 0 | 0 | 3（产品2〔016/024剩余〕/其他批1〔028〕） | status/uaca-pre.md |
| quota | **35** | **29**（**B5 Q1/Q2**：004 006 007 011 014 016 021 023 031〔Q2 live 复验新发现〕+ 022〔共享层 `docs_urls`，本批对 8003 复验〕；**B5 Q3**：001 002 003 005；**B5 Q4**：008 009 010 012 015 018 024 025 026 028 029 033 + 034〔Q4 期间新登记同批修〕；**B9：035 CSV 防护新登记**；**M1：013 查证关闭**） | — | **0** | 0 | 2（027/030） | 4（产品4〔017/019/020/032〕） | status/quota.md |
| bern-drg | **30** | **28**（**B6 N1**：001 002 008 011 + 024〔live 复验新登记同批修〕；**B6 N2**：003 004 005 006 007 012 013 019 022 023 + 025 028 029〔新登记〕；**B6 N3**：009 010 015 016 017 018 021；**B6 收尾**：031〔新登记〕；**M1：030 视图剔除软删**） | — | **0** | 0 | 0 | 2（产品2〔020/026〕） | status/bern-drg.md |
| data-front | 33 | **32**（DF-028 共享层 + **B7a 15 条** + **B7b 11 条** + **B7c 3 条** + **B8a：012** + **M1：029 唯一键/FK**） | — | **0** | 0 | 0 | 1（产品1〔021〕） | status/data-front.md |
| infra | 31 | **31**（INFRA-017 + **B8a：001 002 004 005 010 011 015 021 022 029 031** + **B8b：003 012 018 023 028** + **B8c：006 007 008 009** + **B8d：013 014 016 019 020 024 025 026 027 030**） | — | **0** | 0 | 0 | 0 | status/infra.md |
| **合计** | **262** | **239** | **0** | **0** | **0** | **2** | **21** | |

> 合计口径：262 = 条数列之和（B8d 后 258 + B9 新登记 ADMIN-024 / QUOTA-035 / UACA-040 各 1 条 + M1 新登记 ADMIN-025 1 条）；
> 各状态列相加 = 239 + 0 + 0 + 0 + 2 + 21 = **262**，列-行已对齐。
> **M1 后变动的 6 条**：DF-029、ADMIN-018、BERNDRG-030、UACA-034、QUOTA-013 由"延后-迁移/产品"转"已修✅(M1)"（延后 26→21），ADMIN-025 新登记同批修（已修 233→239）。
> **BERNDRG-032（已关闭·B9）**：跨 SPA CSV 实现已收敛到 `packages/shared/src/utils/export.ts`，
> 按"归属单元各计一条"分别登记为 ADMIN-024 / QUOTA-035 / UACA-040；bern-drg 本单元已在 017 计入，不重复计数。
> 本表由复核快照改为**随修复批滚动**：B1（二轮 + B1e）后 shared 25→35、coop 14→19；B2 后 coop 19→23（未修 4→0，本单元残余清零）；**B5 Q1/Q2 后 quota 30→32（新登记 QUOTA-031 本轮 live 复验发现并已修、QUOTA-032 分类词表分裂延后-产品）、已修 0→10、未修 24→15**；**B5 Q3 后 quota 32→33（新登记 QUOTA-033 keywords 口径分裂归 Q4）、已修 10→14、未修 15→12**；**B5 Q4 后 quota 33→34（Q4 期间 live 复验新登记 QUOTA-034 并同批修）、已修 14→27、未修 12→0（本单元残余清零）**；**B6 后 bern-drg 23→30（live 复验新登记 024/025/028/029/031 同批修，026 延后-产品、030 延后-迁移；027 为空号）、已修 0→27、未修 22→0（本单元残余清零）、延后 1→3**；**B7a 后 data-front 条数不变 33（DF-005b/DF-009b 是既有行的残留子项，不另立编号）、已修 1→16、未修 30→15**（同步/导入写侧清零）；**B7b 后条数不变 33（本批 6 条复验新发现均属既有行的症状细化，不另立编号，见 `fix-log` §六）、已修 16→27（DF-027 从 B7c 清单收回本批）、未修 15→4、合计 183→194 / 48→37**；**B7c 后 data-front 已修 27→30、未修 4→1（仅 DF-012 归 B8）、shared 未修 1→0（SHR-025），合计已修 194→198 / 未修 37→33**；**B8a 后 infra 已修 1→12、未修 30→19，data-front 已修 30→31、未修 1→0，合计已修 198→210 / 未修 33→21**；**B8b 后 infra 已修 12→17、未修 19→14，合计已修 210→215 / 未修 21→16**；**B8c 后 infra 已修 17→21、未修 14→10，合计已修 215→219 / 未修 16→12**；**B8d 后 infra 已修 21→31、未修 10→0（本单元清零；INFRA-016 的 `--apply` 补分区为延后-环境），合计已修 219→229 / 未修 12→2**；**B9 后 administration 23→24（新登记 ADMIN-024）、已修 19→21、未修 2→0、延后 0→3（016/018 正式入列 + 013 转延后-产品），quota 34→35（QUOTA-035）、已修 27→28，uaca-pre 39→40（UACA-040）、已修 35→36，合计 258→261 / 已修 229→233 / 未修 2→0 / 延后 23→26，列-行对齐**。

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
6. **B5 quota（已完成 · Q1/Q2/Q3/Q4 四批，本单元未修清零）**：
   - **已完成 Q1 部门域**（004/011/016）：动态 SET、环路检测（写侧拦 + 读侧对存量断父链升根）、`DEPARTMENT_GET/SUBTREE/HAS_CHILDREN/SOFT_DELETE/SUMMARY/build_update` 全部内联 org 归属。
   - **已完成 Q2 指标域**（006/007/014/021/023 + 031 + 022 复验）：新尾巴迁移 `V5__metrics_direction_and_unique.sql` 补 `direction` 列、`report_dept_id` NULL→0 折算后收紧 NOT NULL DEFAULT 0、按 (metric_id, report_dept_id, report_period) 去重建唯一键；服务侧 upsert（`ON DUPLICATE KEY UPDATE … id=LAST_INSERT_ID(id)`）+ 看板 tie-break + 配置级目标回落 + 全院哨兵出口；删死代码 `sql/metrics.py`（239 行）与 `get_metric`。
   - **已完成 Q3 医疗分析 P0**（001/002/003/005）：删被覆盖的死实现（`medical_analytics_service.py:975-1109`）与零引用符号（`get_records_export`、`SYSTEM_CATEGORIES`），生效版 `get_single_diseases`(:1445-1545，Q4 注释下移后) 改为**一个 args/idx 累加器同喂 total 与分页**、keyword 拆词下推 SQL、`only_with_cases` 改 `HAVING case_count > 0`（路由参数改名与前端同名）、排序走白名单常量；`get_guokao` 低风险正则自占编号(:747-757) 根治"共用 `$1` → PF014 静默恒 0"；`/records/export` 恢复裸数组契约 + 前端导出空结果/失败两条 toast 出口。文件 2381→2148 行，**无结构变更**（迁移历史仍 version=5）。
   - **Q3 期间新登记**：QUOTA-033（P2，归 Q4）国考 PF010 的 EXISTS 把整串 `keywords` 当 LIKE 模式，而单病种列表/详情用 JSON_TABLE 逗号拆词 → 多词病种恒漏计（同批探针：列表命中 9 例 vs PF010 分母 5 例）。
   - **本轮 live 复验新发现并修掉**：QUOTA-031 `PUT /metrics/targets/{id}` 因 `update_target` 读 `req.passing_threshold`（列名）而 schema 字段叫 `warning_low`（入参名）→ 必 500 AttributeError；静态台账未收录，被同批 006 的 500 掩盖。
   - **本轮踩到的自引入回归（已闭）**：`DEPARTMENT_SOFT_DELETE` 加 `$3` 归属谓词时把占位符与实参顺序写反（`updated_by←org_id`、`org_id←operator_id`），参数个数与"是否被引用"都正确 → SHR-032 告警不响、静态无感，表现为叶子科室删除返回**假 404**。教训：**归属谓词改动必须有真库断言**（Q1-11 是唯一抓到它的一条）。同一类盲区在 Q3 再现：QUOTA-002 的"两个编号共用"实参全被引用，SHR-032 也不响 → 静默错值，只有灌数据后按月重算才抓到。
   - **已完成 Q4 口径/死数据/P3 簇**（008 009 010 012 015 018 024 025 026 028 029 + 033 + 新登记 034）：环比上期改**月初回退一天**取上一自然月、七指标统一走 `_calc_period_stats`；quality alerts 三段下推 SQL（alert_type 判据进 WHERE、total 与明细同 `where_clauses`、P90 从全表改同范围且与主查询共享实参）；删除 PH assessment 伪造 4 期走势（三级绩效数据对外报送，伪造即错数，不做"演示"标注）并同步删前端 `history` 声明；record_qc 读侧 LEFT JOIN + 写侧 `_ensure_department_exists` + `ge=1`、`qc_date` 入参层 `field_validator`（422 定位到字段、不透出 DB 原文）；`_mr_num/_mr_comp_sum/_mr_avg` 三片段统一，分项缺失按 0 计入（旧 `AVG(22+23)` 整例剔除）；upsert 不再重置 `is_deleted`（**静态闭口**，真跑批断言挂 B7/B8 的 datafront ODS + 作业触发）；分布改按指标口径并补 PF010/PF014 模板；`p90_threshold` 为 None 有显式守卫并在 summary/alerts/trends 三处回显；删冗余 HAVING；`drg-structure` SELECT 补 `cc_mcc_type`。**033 收敛为拆词口径**（`_SD_HIT` 用 JSON_TABLE 逗号拆词，国考 PF010 与单病种列表/详情三处同源），**PF010 分母口径变化是有意的行为变更**（同批探针 8 例→13 例命中），Q3 harness 的重算函数已同步。034（Q4 live 复验新登记并同批修）：`drg-structure` 的 active 分支漏 `analysis_period` 过滤 + 仍 INNER JOIN 空目录表 `t_drg_cn_catalog`。
   - **仍留（quota 本单元不再扩）**：027/030 待审计方澄清、013 归迁移批、017/019/020/032 归产品口径；QUOTA-024 的 live 批次断言随 B7/B8 补。
   - 证据：`.logs/qa/b5_verify.py` **42/42**（Q1 13 + Q2 28 + 回收 1，判定规则在 harness 内独立实现）、`.logs/qa/b5_q3_verify.py` **48/48**（Q3 四组，含"改前基线先复现、改后逐值重算"）、**`.logs/qa/b5_q4_verify.py` 100/100**（Q4 八组 + 静态闸门 H1-H11 + 回收 Z1-Z4）、单元 93 passed、`schema_check.py` ERROR=0/KNOWN-VIOLATION=5/WARN=0、quota `vue-tsc` exit=0、:8009 生产实例复验 docs 三件套 404；fix-log 见 `fix-log/quota-fix.md`（第一~四轮）。
7. **B6 bern-drg（已完成 · N1/N2/N3 三簇 + 收尾，本单元未修清零）**：复核阶段 22 条未修（含 P0 两条 001/002）全部闭口，另在 live 复验中新登记并同批修掉 5 条（024 悬空 record_id、025 环比"上期"用 `timedelta(days=30)`、028 安全指标分子写成 0/1 标志、029 `%`/`_` 未转义当通配符、031 列表科室列回显科室码），登记不修 2 条（026 延后-产品、030 延后-迁移）。
   - **本批起换工具（用户定案）**：新 harness 全部用 **Node** 写 —— `.logs/qa/b6_lib.mjs`（Portal 登录取 token 后打 :8006 + `dataOf`/`near`/`check`/`register`/`summary`）、`b6_seed.mjs`（先回收再灌，可重复执行）、`b6_verify.mjs`（87 条断言）；`mysql2` 已进 devDependencies 做真表独立重算；`b5_*` Python harness 保留复用、不移植。
   - **环境前提**：复核时 drg 库六表 0 行、数据驱动缺陷无法复现，本批用 `QAB6` 前缀 + id 段 9600xx/9601xx/9602xx 灌探针（病案 14 行落**基表** `drg.t_drg_mr`（视图不可写）、异常 9、病组快照 6 跨 3 期、字典 2、手术/诊断/费用分项），并保留真实目录 seed（`t_drg_cn_drg` 674 行）+ 让遗留 `t_drg_cn_catalog` 保持 0 行以证伪 022。
   - 落点：后端 `services/bern-drg/backend/src/{sql/anomalies.py, services/{anomaly_service,medical_analytics_service,excel_reports_service}.py, schemas/anomaly.py, api/v1/{anomalies,drg}.py}`（`medical_analytics_service.py` 2623→1009 行，死代码删除 +227/−1841）；前端 `services/bern-drg/frontend/src/{api/{anomaly,medicalAnalytics,quality}.ts, router/index.ts, utils/export.ts, views/{DRGQuery,DrgStructureReport,QualityDashboard}.vue}` + 新建 `views/DrgGroupAnalysisDetail.vue`（010 补路由与页面）。009 按"表归属查证后直接删除死 UI"处置（写路径归 quota）。零 DDL。
   - 证据：`.logs/qa/b6_verify.mjs` **87/87 PASS · 0 FAIL · 1 登记待修**（含"由 JS 扫全表算期望值"的 029 系列、真表逐值重算的 006/014 系列、在 Node 里执行生产 `escapeCell` 的 017 行为闸门；本批末尾在不重新灌数的前提下复跑一次仍 87/87）；`.logs/qa/b6_anchor_gate.mjs` **36/36 · 0 FAIL**（台账 file:line 逐条解析到 `services/bern-drg` 真实文件，自审出并改正 7 处行号漂移）；`qa-tests/unit` 93 passed；`schema_check.py` ERROR=0/KNOWN-VIOLATION=5/WARN=0；bern-drg `vue-tsc --noEmit` exit=0；`public.audit_log` 只核对增量未删行。fix-log 见 `fix-log/bern-drg-fix.md`。
   - **harness 自身四条纠正**（下批直接沿用）：①`/statistics` 响应嵌在 `data.statistics` 下，扁平读会把修好的项判成 FAIL；②判别式必须"改前必错"——期望值一律由数据本身算出（扫全表 / `by_no=0` vs `by_name=8`），不写死常量；③**状态机类用例必须自带前置**（合法链 0→1→2→3 第二轮因行已被上一轮推到终态而全 409）；④`await all(path).body` 少一层括号读的是 Promise 的属性（undefined），`await` 与成员访问同优先级。另：静态闸门沿用"先剥注释再匹配"，017 升级为执行生产源函数的行为闸门。
   - **环境坑（下批开工先核）**：3308 验证库是手工 `mysqld --defaults-file=D:/ywjg-mysql-audit/my.ini` 起的，**机器重启不会自启**（只有 MySQL3307 服务自启）；本次会话中机器于 08:39 重启后 3308 与六后端全掉，先起 mysqld 再跑 `.logs/qa/restart-backends.sh`，别把"连不上库"误判成代码回归。
   - **仍留**：020/026（产品口径）、030（迁移层：重建 `v_drg_mr_wide` 的软删口径）、032（跨 SPA `export.ts` 公式防护，归 B7/B9）。
8. **B7 data-front**：复核阶段 30 条未修，**B7a（同步/导入写侧 15 条）+ B7b（配置/调度/监控 11 条）+ B7c（前端契约/数据面 3 条）已完成**，本单元残余 **1** 条（DF-012 归 B8/infra）；共享层 SHR-025 同批收口。
   - **已完成 · B7a**（DF-001 002 003 004 005 006 009 015 016 017 020 022 024 026 032；P0 三条 001/002/003 全在其中）：三条同源簇——① "配置里存的是源端名字"没被当真（大小写白名单、`*` 当列名、映射集合不校验）→ 源端/目标端**两套标识符命名空间** + `df_field_map` 解析；② 增量没有游标右半 + 写路径逐条往返 → **keyset 复合游标**（`page_sql` + `watermark_pk`，尾迁移 `V4__df_watermark_keyset.sql`）+ 一次跑批一个 `SourceSession` + 一页一条多值 upsert（`_PARAM_CAP=4000` 切块）；③ 导入的"成功"没有语义 → 新增单一权威取值层 `engine/value_ops.py`（类型口径取 ods 真实列类型）+ 整批一事务 + 台账先于解析 + 导入批次真实归属（`task_type='import'` + 真 `task_id`）。
   - **落点**：`services/data-front/backend/src/engine/{source_adapter,sync_runner,file_importer,value_ops}.py`（value_ops 为新建）、`src/api/v1/{views,imports,batches}.py`、`src/sql/views.py`、`db/migration/V4__df_watermark_keyset.sql`（新建）、`qa-tests/unit/test_datafront_sync_engine.py`（新建 38 条）。
   - **复验中抓到并已闭的两处自引入/新缺口**：① DF-020 第一版把 pymysql 习惯的 `connect_timeout=` 传给 `oracledb.connect()`（thin 模式真名 `tcp_connect_timeout`）→ live 试跑必 500 `TypeError`，改正后新增 `inspect.signature(oracledb.connect)` 单测闸门（参数名写错在单测阶段就红）；② 解析期异常（`.xls`、单元格数溢出表头）发生在建台账与建批次之前，冒成裸 500 且导入台账无痕 → 把解析排进 `import_file` 的 try、置于 `_claim_record`+`create_batch` 之后，并加 live 断言 DF-003d。
   - **证据**：`.logs/qa/b7_verify.mjs` **55/55 PASS · 0 FAIL · 6 登记待修**（DF-005b/009b/011/014/021/029）；`.logs/qa/b7_engine.py` 是引擎场景驱动器——本机无 Oracle/SQL Server 也没有 HIS，**只替换最外层 `SourceSession` 喂夹具行**，`sync_runner`/`file_importer`/`value_ops`/生成的 SQL/MySQL 3308 全部真实执行；`qa-tests/unit` **131 passed**；`schema_check.py` ERROR=0/KNOWN-VIOLATION=5/exit 0；`.logs/qa/b7_anchor_gate.mjs` **70/70 · 0 FAIL**（首轮 44/64 · 20 FAIL，全部订正：六组 `api/v1`↔`sql` 同名文件加前缀消歧、行号漂移、DF-011/DF-031 锚点搬到共享层、DF-014/DF-021 指向已消失的实现位置；本批末尾另发现"描述改前的历史锚点"会被闸门拿改后文件去核，已一律改写成不带行号的叙述）。关键判据均为"改前必错"：DF-026 用 **5100** 个就诊号跨过改前的 `LIMIT 5000`、DF-032 用语句数与 `nparams`（22/22/11）与 `opens=1 closes=1`、DF-002 用与页边界同水位的第 3 行、DF-006 用 `is_revoked` 1→0 翻回、DF-015/003/016/017/022 用真上传 + 独立重算。探针 `QAB7`/`QAB7R*` 全部回收（B7-CLEAN/B7-CLEAN2 断言 5 张 ods 表与 df_* 台账零残留、23 条视图种子配置还原，快照存 `.logs/qa/b7_backup_viewdef.json`）；8 条种子 consume 批次保留；`public.audit_log` 只增不删。fix-log 见 `fix-log/data-front-fix.md`。
   - **已完成 · B7b**（DF-007 008 011 014 018 023 025 030 031 033 + 前端契约面 027 + 尾迁移 V5）：三条同源簇——① **调度锁不是本服务私有的 Redis 用法** → 共享 `packages/shared-python/ywjg_common/redis_client.py:219 set_if_absent`/`:232 renew`/`:244 compare_delete`（Redis 走 Lua、降级走 SHR-005 同机共享文件、租约键豁免容量淘汰），`scheduler/__init__.py:62 try_lock`/`:74 _renew_loop`/`:89 _acquire_lock` 按 `overlap_policy` 取锁、`:107 _record_skip` 一律落 `skipped` 批次；② **错误出口分三层且 5xx 必带关联号** → `engine/source_adapter.py:43 _call` 源头转译 `AdapterError`、`core/exceptions.py:45` 映射 502、`core/redact.py:21 mask_error` 脱敏、共享层 `exceptions.py:221-234` 改 `logger.exception` + trace_id 进 body 与 `X-Trace-Id`（六服务同批受益）；③ **列表只允许两种信封**（`{total,page,page_size,items}` / `{total,items}`，入参 `Query(ge=1, le=500)`）+ 配置写入口一律"以源端名字为真、目标列靠映射解析"。另闭 cron 实解析与注册数（`scheduler/__init__.py:237 validate_cron`/`:195 reload_jobs` 回 `(registered, failures)`）、僵尸批次回收（`sql/batches.py:84`，`main.py:62` lifespan 调用）、`next_run_at` 真回写、对账三口径（`checker/__init__.py:36`，dup 按 ods 真实复合唯一键）、`generate_ddl` 唯一键三级取值 + `ddl_hash` 去重、连接软删 + 删除守卫 + 凭据变更审计（不含 `password_enc`）。
   - **落点**：`services/data-front/backend/src/{scheduler,checker}/__init__.py`、`src/api/v1/{tasks,batches,views,connections,imports}.py`、`src/sql/{tasks,batches,views,connections}.py`、`src/engine/{source_adapter,sync_runner}.py`、`src/core/{exceptions,redact}.py`（redact 为新建）、`src/main.py`、`db/migration/V5__df_audit_and_soft_delete.sql`（新建，已应用）；共享层 `packages/shared-python/ywjg_common/{redis_client,exceptions,audit_context,config}.py`、`packages/shared/src/request/index.ts`；前端 `services/data-front/frontend/src/api/{types.ts（新建）,views,batches,tasks,imports,connections}.ts` 与 `views/{BatchMonitor,ViewMapping,ViewList,TaskCenter,ConnectionList,FileImport}.vue`；单测 `qa-tests/unit/test_datafront_scheduler_and_checks.py`（新建，收集 55 条）+ `test_shared_lease_lock.py`（新建 11 条）+ 既有两文件补 6 条，本批净增 72 条。
   - **证据**：`.logs/qa/b7b_verify.mjs` **63/63 PASS · 0 FAIL**（含 CLEAN1–CLEAN5 零残留与 `public.audit_log` 只追加对账）；`pytest qa-tests/unit -q` **203 passed**；`schema_check.py` **ERROR=0/KNOWN-VIOLATION=5/WARN=0**；六份 SPA `vue-tsc --noEmit` 各 **exit=0 且零输出行**；`.logs/qa/b7_anchor_gate.mjs` **114/114 · 0 FAIL**（B7a 的 70 条锚点被本批漂走 20 余处，逐条订正，另用 `b7_anchor_context.mjs` 抓出 6 处"行号能定位但指向别的函数"的语义漂移——解析闸门对这两类是盲的）；**B7a harness 复跑 55/55 PASS · 0 FAIL**（DF-025 改信封后旧 harness 需跟着改读取形状，属契约搬家不是回归）。fix-log 见 `fix-log/data-front-fix.md` B7b 章（§六 6 条复验新发现、§八 6 条 harness 纪律）。
   - **已完成 · B7c**（DF-010 013 019 + 共享层 SHR-025 + DF-009b 定案）：① **导入结果按后端真实形状消费**——`engine/file_importer.py:244/288/313` 只回 `imported/rejected/duplicate` 三态 + `imported/total/errors/batch_id/import_id`，前端 `api/imports.ts:20-31` 用类型闸门钉死，`views/FileImport.vue:146-152 RESULT_META` 三态图标/标题，`.xls` 从 accept 移除；② **敏感列改显式列名 + 字符类型门**——`sql/preview.py:30 SENSITIVE_COLUMNS`（30 列，按 `information_schema` 逐列取证）、`:53 is_sensitive`（`ods_dip_case.dz` 是 DECIMAL 点数不脱敏）、`:61 mask_value`（姓名留首字/身份电话前3后4/地址留 6 字前缀，非敏感值保持原类型）；③ **预览不再 `SELECT *`/全表 COUNT/深 OFFSET**——`:22/:24/:26` 三个上限、`:78 preview_columns` 前 80 列、`:87 preview_rows` 显式列名、`:99 count_rows` 30s 缓存，`api/v1/preview.py:22-31` 入参 `Query` 有界且 offset>10000 → 422，响应带 `columns/total_columns/columns_truncated`，前端 `DataPreview.vue:36-55` 展示截断与可达页范围；④ SHR-025：`packages/shared/src/auth/index.ts:43-53` 增 `enableLocalLogin`，`services/data-front/frontend/src/stores/auth.ts:7` 关闭本地登录；⑤ DF-009b 定案**保持同步导入**（登记，不改代码）。
   - **落点**：`services/data-front/backend/src/sql/preview.py`、`src/api/v1/preview.py`；`services/data-front/frontend/src/api/{imports,preview}.ts`、`views/{FileImport,DataPreview}.vue`、`stores/auth.ts`；`packages/shared/src/auth/index.ts`；单测 `qa-tests/unit/test_datafront_preview.py`（新建 47 条）；验证 `.logs/qa/b7c_verify.mjs`（新建）。
   - **证据**：`.logs/qa/b7c_verify.mjs` **25/25 PASS · 0 FAIL · 1 决策登记**（DF-013a~f 正反向 mask、DF-019a~g 投影/COUNT 独立重算/TTL 前后、DF-010a~h 返回体字段集合与源码闸门、SHR-025a/b 无登录端点）；`pytest qa-tests/unit -q` **250 passed**（203 + 47）；六份 SPA `vue-tsc --noEmit` 全清；**B7a/B7b 同批复跑 55/55、63/63**。探针 `QAB7*` 在 `ods_dip_case/ods_ba/ods_ba_index/ods_diag` 各一行，结束时按标记删除并跑 `b7_engine.py teardown`——复核后四表 0 行、22 号视图映射/导入台账零残留、视图种子全 draft。
   - **口径说明**：粗粒度行政区 `*_sheng/_shi/_xian` 保留（区域分析要用），完整地址与 `*_jd` 脱敏；医生姓名列（`ysxm/zzys_xm` 等）不属于患者个人信息，不脱敏。DF-013 的"角色分级"未做——预览本身只有 `df:monitor:read` 一个权限面，分级需先有角色体系，另立项。
   - **环境坑（本批复现）**：改完 `engine/*.py` 后 :8007 有 `reload=True` 不热更的情况，每次改服务先做一次"能区分改前/改后"的冒烟调用（本轮靠 `preview-run` 的 TypeError 抓到），必要时跑 `.logs/qa/restart-backends.sh` 整树重启。**B7b 补充两条**：①`.logs/qa/restart-backends.sh` 本轮整树重启会挂住不出结果——先确认六个端口 `/health=200` 与"当前进程是否已加载新代码"（本批以 live 63/63 反证代码是新的），能证明就不要重启；②harness 中途崩溃会把探针行留在 `datafront.ods_*` 里，而 B7 harness 的基线闸门拒脏库（`基线不干净：datafront.ods_schedule 现有 5 行`），**跑 `.logs/qa/b7_teardown.mjs` 单独回收**（引擎 `teardown` 场景，顺带从 `.logs/qa/b7_backup_viewdef.json` 还原 3/17/19/21/22 视图种子），不要手删数据；③B7c：跑 harness 前先看 `:8007/openapi.json` 或响应里有没有新字段（本轮 `sql/preview.py` 改完必须整树重启才生效——`run.py` 的 reload 对本机不总是可靠），另 `mysql2` 连接未选默认库，写 `information_schema` 查询要用 `table_schema='datafront'` 而不是 `DATABASE()`。
9. **B8 infra**：**已完成，30 条清零**。B8a 11 条（001 002 004 005 010 011 015 021 022 029 031），DF-012/DF-028 同批收口，验证 63/63；B8b 5 条（003 012 018 023 028），真 nginx 47/47；B8c 4 条（006 007 008 009），假 docker 37/37；**B8d 10 条**（013 SPA 并发 / 014 /api+HEAD / 016 分区逐月覆盖 / 019 写路由+KNOWN 到期 / 020 容器与编排加固 / 024 release gate / 025 QA 凭据与种子守卫 / 026 迁移锁重试 / 027 SPA 目录与 502 / 030 slow_sql 校验），**177/177 PASS·0 FAIL**，验证中另修出重复 Content-Length 与退出码不一致两处真问题。本机无 docker/MySQL：镜像构建、`audit_partitions.py --apply` 未执行（延后-环境）。
10. **（已完成·B9）零散项与收尾登记**：① ADMIN-006 播种残留由 uaca-pre `V6__seed_training_question_manage_perm.sql` 补种（live `sys_permission`=112、绑 admin、迁移历史 1~6），T-1 关闭；② ADMIN-023 改为"复活软删行 → 兜底 INSERT IGNORE → 命中原 +1"，live 幂等/复活/计数三项已验；③ **BERNDRG-032 收敛**为共享 `packages/shared/src/utils/export.ts`，五个 SPA 统一 `export * from '@ywjg/shared/export'`，归属单元各计一条（ADMIN-024 / QUOTA-035 / UACA-040）；④ physicians/export 扫描器误报关闭（下载型端点按 `content-type`/`content-disposition` 豁免，get-endpoint 164/164、problems=[]）；⑤ ADMIN-020 在 fix-log 补登。ADMIN-013 仍为延后-产品（新功能 + 审批角色待定）。证据 `.logs/qa/b9_verify.mjs` **52/52 PASS**、单元 250 passed、六 SPA `vue-tsc` 全 exit=0，见 `fix-log/b9-fix.md`。

## 延后/关闭类登记（不当前修）

- 产品口径：QUOTA-017/019/020/032、BERNDRG-020/026、DF-021、CM-015/017/022(半)/024、ADMIN-013（新功能：职称变更列表+审批闭环，审批角色待定）/016、UACA 2 条（016/024 剩余）。
- 迁移先行：**本类已清零**——QUOTA-013（归属查证，无需补表）、BERNDRG-030（V5 视图软删过滤）、UACA-034（分区滚动工具 + CI + live apply）、DF-029（V6 唯一键/FK）、ADMIN-018（V7 唯一键，存量重复预检即中止）均已在 M1 落地。
- 未确认（缺陷不成立）：QUOTA-027/030；UACA 触发面消失 0 条。
- 误报关闭：get-endpoint-scan "physicians/export 200 非 JSON" = xlsx 二进制，属扫描器断言缺陷 —— **B9 已修扫描器**（下载型端点豁免），重跑 164/164、`problems=[]`。
- fix-log 漏登补记：ADMIN-020（B9 补入 administration-fix.md）、SHR-024（B3/V3 实质覆盖，待认领）。
- **B9 关闭登记**：ADMIN-006（播种残留）、ADMIN-023、ADMIN-024/QUOTA-035/UACA-040（跨单元 BERNDRG-032 三分身）、扫描器误报、T-7 台账补登。

## 已知工作区事实

- 六后端 8001/8002/8003/8004/8006/8007 均在线（/docs 200）。
- `reports/unauth-scan.json`=`[]`；`reports/get-endpoint-scan.json` = **164/164 ok、errors_5xx 0、structure_issues 0、problems []**（B9 修扫描器下载型端点豁免后清零）。
- fix-log 已有：administration（含 B9 补登 ADMIN-020）/ cooperation-main / shared-packages / **uaca-pre（B3）** / audit-context-A0 / **quota（B5 Q1+Q2+Q3+Q4）** / **bern-drg（B6 N1+N2+N3+收尾）** / **data-front（B7a 同步/导入写侧 + B7b 配置/调度/监控 + B7c 前端契约/数据面，同一文件三章）** / infra（B8a~B8d）/ **b9-fix.md（零散项与收尾）** / **migration-fix.md（M1 迁移批五项 + ADMIN-025）**。
- 六后端于 2026-10-23 09:3x 与 09:4x 两轮由 `.logs/qa/restart-backends.sh` 整树重启（第二轮为 031 的列表 JOIN；六端口 /health 均 200）；quota 迁移历史 `public.schema_migrations_quota` V1~V5 连续、无缺版；bern-drg **本批零 DDL、无迁移版本变更**；`/docs` 在 `APP_ENV=development` 下仍 200（CM-026/QUOTA-022 的开关是环境驱动，生产切换见 B8）；
  前端 vite dev 门户 3001 与 uaca 3002 在线；六个 SPA `vue-tsc --noEmit` 全 exit=0（本批另单独复跑 bern-drg = exit=0）。
- **drg 库探针事实（B5 Q3 确立，B6 bern-drg 复用并扩）**：`drg.medical_record_fact` 与 `v_drg_mr_wide` 是**视图**（写它报 1368/1288），基表是 `drg.t_drg_mr`（中文列名，`出院时间` 存 'YYYY/M/D' 字符串、`离院方式`='5' 判死亡，视图用 `DATE_FORMAT` 派生 `month_key` 并按正则筛日期；**视图暴露 `is_deleted` 但从不按它过滤**，这就是 BERNDRG-030 的根因位置）；B5 Q3 的 `QA_B5_` 探针（id 段 950001-950011）跑完已回收。**B6 探针集仍在库里**（`QAB6` 前缀 + id 段 9600xx 病案 / 9601xx 异常 / 9602xx 病组，共 病案 14 / 异常 9 / 病组 6 / 字典 2），`.logs/qa/b6_seed.mjs` 是"先 DELETE 再 INSERT"的幂等脚本，下批要干净基线直接再跑一次即可；`t_drg_cn_drg` 674 行是真实 seed（其中**恰好 5 行的名称含字面 `%`**，是 029 转义判别的天然分母），`t_drg_cn_catalog` 保持 0 行（遗留表，已无查询依赖）。
- **独立重算的两个数值陷阱**：①应用连接带 `PIPES_AS_CONCAT`（`packages/shared-python/ywjg_common/database.py:63-64` init_command），服务里 `'%' || x || '%'` 是**有效写法**不是 PG 残留，但 harness 的 pymysql 会话没有该模式，重算必须用 `CONCAT()` 或 Python `in`；②MySQL 对 DECIMAL 是 half-up、Python `round()` 是银行家舍入（6.25 → 6.3 / 6.2），重算须用 `Decimal.quantize(..., ROUND_HALF_UP)`，否则把正确实现判成 FAIL。
- **datafront 库与驱动事实（B7a 确立，B7b/B7c 直接沿用）**：`df_watermark` 现已含 `watermark_pk TEXT NULL`（V4，语句幂等可重放）；**`ods_dip_case.dz` 是 `DECIMAL(18,2)` 的 DIP 点值，不是住址**——住址类文本要映 `dipmc`（VARCHAR(500)），本批夹具曾因此被自家严格解析拒掉（反证 DF-017 生效）；`ods_diag` 只有 PRIMARY（整组刷新靠同事务 DELETE+INSERT）；`ods_dip_case` 真实唯一键 `(org_id,bah,jzh)`；23 条种子 `df_view_def` 的 `source_object/uniq_field/relation_field/watermark_field` **全大写**（Oracle 数据字典原样，DF-001 的判据来源）。驱动事实：`oracledb` 26.0.0 已装，`Connection` 只有 `call_timeout`（毫秒），`connect()` 收 `tcp_connect_timeout`（秒），**没有** `connect_timeout`/`login_timeout`；`pymssql` 未装 → mssql 分支只能静态判定 + 单测 stub（本机也无 Oracle，源端一律用夹具替换 `SourceSession`，MySQL 与引擎保持真实）。三件套：`.logs/qa/b7_lib.mjs`（登录/DB/`scenario`/`check`/`register`）、`b7_engine.py`（引擎场景驱动器，`payload <variant>` 产出导入夹具 base64）、`b7_verify.mjs`（live；末尾 `teardown` 回收，种子视图快照在 `b7_backup_viewdef.json`）。
- **B5 期间事实订正**：3308 验证库 `quota.t_quota_metric_data` 已随 V5 完成 NULL→0 折算与去重（迁移前后各 20 行、无重复键）；`docs/数据库结构说明.md` 改为工具重生成，同趟带出两处**既有文档漂移**（`admin.t_admin_new_tech.org_id`、`quota.t_quota_qc_data.dept_id` 早已是 NOT NULL DEFAULT 0，文档原写可空）。
- **复验陷阱（下批必读）**：Windows 下 uvicorn `reload=True` 是三层进程树（venv 启动器 → `run.py` 父进程持监听 socket →
  `--multiprocessing-fork` 子进程服务）。只杀 netstat 里的端口属主会留下孤儿子进程**用旧代码在同端口继续服务**，
  表现为"源码已有路由/新逻辑但 live 仍走旧行为"。restart 脚本已改为整树 kill + 端口未真空出即拒绝启动。**B5 Q3 复现**：改完 `medical_analytics_service.py` 后 `reload=True` 未热更（冒烟仍返回改前的 1064 500），必须跑整树重启脚本再验——每次改服务后先做一次"能区分改前/改后"的冒烟调用，别默认热更生效。
- **B9 收尾事实**：uaca-pre 迁移历史 `public.schema_migrations_uaca_pre` = **1,2,3,4,5,6**（V6 已应用），`sys_permission` = **112 行**含 `training:question:manage` 且绑内置 admin；五个 SPA 的 `frontend/src/utils/export.ts` 均为 `export * from '@ywjg/shared/export'` 的一行 wrapper（bern-drg / cooperation-main / quota / uaca-pre / administration），唯一权威 `packages/shared/src/utils/export.ts`；`packages/shared/package.json` 已加 `"./export"` 子路径导出。B9 零 DDL（V6 为纯 DML 幂等补种），quota 迁移历史仍 version=5。
- 本目录（status/）为复核阶段唯一权威台账；ARGUS.md 计数与 8 份单元台账一致（M1 后 **262 = 36+32+25+40+35+30+33+31**）。
- **M1 迁移批事实（2026-10-24）**：五域库迁移历史连续无缺版——`schema_migrations_quota` **1~5**、`uaca_pre` **1~6**、`bern-drg` **1~5**（V5 新增）、`data_front` **1~6**（V6 新增）、`administration` **1,2,4,5,6,7**（V7 新增；V3 为 PG 遗留空号）。`drg.v_drg_mr_wide` 现末尾带 `WHERE COALESCE(mr.is_deleted,0)=0`；`drg.medical_record_fact` 额外按 `出院时间` 正则筛选，故两者计数天然一致（live 12=12）。`public.audit_log` 分区边界 = 2026-09-01 / 10-01 / **11-01** / 12-01 / 2027-01-01 + pmax（M1 补 11-01）。`datafront.df_connection.uk_conn_name_alive`、`ods_diag/ods_oper/ods_oper_ext` 三个 `uk_*_key`、`admin.t_admin_core_exec.uk_core_exec_slot` 均已存在于 `information_schema`。
- **B5 Q4 立下的两条闸门纪律（后续批次直接沿用）**：①**静态字符串闸门必须"去注释后再匹配"**——修 bug 时在源码注释里原样引用改前写法（"改前用 `dt - timedelta(days=30)`"）是常见溯源写法，整文件 `in` 匹配会把"注释提到旧写法"误判成"旧写法还在"，本轮 3 条假 FAIL（H1/H6/H9）全部源于此；harness 用 `code_only()` 剔除 `#`/`--` 开头行，H9 还要按"赋值/子句形态"过滤才能排除 `sql/consume.py:121` 的散文提及。②`qa-tests/schema_check.py` **不剥注释**，所以代码注释里写裸表名（如 `JOIN department`）会被判成跨库违规 ERROR——本轮 `record_qc_service.py:17/:186` 自引入 2 条假 ERROR。决策：**不放宽闸门**，把注释里的表名限定全（`` `public`.`department` ``），保持检查器严格。
- **B6 立下的五条 harness 纪律（下批直接沿用，详见 `fix-log/bern-drg-fix.md` §六）**：①**读响应前先确认包壳**——`/drg/statistics` 的值嵌在 `data.statistics` 下，按扁平对象读会把修好的项判成 FAIL；②**期望值一律由数据算出，不写死常量**——判别式必须"改前必错"，B6 有两轮假绿风险来自"探针数据形状不足以区分对错"（`%` 用例的名字里必须真含 `%`；关键字用例要"该片段在任何病案号里 0 命中"）；③**状态机/写路径类用例必须自带前置**（先把行 UPDATE 回初始状态再走链，只灌初始态、断言仍走接口），否则第二轮跑会被上一轮的终态污染成假 FAIL；④**前端工具函数优先做行为闸门而不是字符串闸门**——把生产源里的函数抽出来在 Node 里执行（只剥 TS 标注），比正则匹配源码强得多且不会"匹配过了但行为不对"；⑤**台账 file:line 要有机闸而非人工注意**——大改（删块/重排）后行号必漂，B6 自审出 7 处（含把 quota 的函数名 `_mr_comp_sum` 误写成本仓的、指向已删除代码的 `:2312`）；`.logs/qa/b6_anchor_gate.mjs` 抽干两份 md 里全部 `路径:行号`、按后缀在 `services/<单元>` 树里唯一定位并核实引用行非空，下批改完直接复用（把 DOCS 两个路径换掉即可）。
- **环境自启清单（机器重启后必查）**：`mysqld` 3308 验证库是手工起的（`D:\mysql-8.0.46-winx64\bin\mysqld.exe --defaults-file=D:/ywjg-mysql-audit/my.ini`，datadir `D:/ywjg-mysql-audit/data`），**Windows 只有 MySQL3307 服务自启**；2026-10-23 08:39 机器重启后 3308 与六后端全掉，表现为 harness 一律 fetch failed。顺序：先起 mysqld → `netstat` 确认 3308 LISTENING → `.logs/qa/restart-backends.sh` → 六端口 /health 200 → 再跑 seed/verify。
