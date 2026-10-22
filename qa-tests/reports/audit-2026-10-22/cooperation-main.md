# cooperation-main 审计报告

审计时间：2026-10-22 · 分支 master @ 50eca8b · 只读审计（测试用请求与临时机构数据已还原，未修改任何业务代码）

## 概览
- 发现总数：**32** / P0：2 / P1：5 / P2：16 / P3：9
- 验证方式：全部登录取 token 后真实请求（8001），并直查 MySQL（med_admin 账号）比对数据效果；`.logs/dev/cooperation-main-backend.log` 共发现 6 段 Traceback（IntegrityError 1062、OperationalError 1054、KeyError 'org_logo_url' 均与本文条目一一对应）。
- 大量缺陷位于 `packages/shared-*`（被 6 个前端/服务复用），在 cooperation-main 处 live 复现，影响面 ×6。

## 缺陷清单

### CM-001 【P0】机构用户 GET /auth/me 必 500：共享代码取不存在的列 `org_logo_url`
- 位置：`packages/shared-python/ywjg_common/auth/auth_service.py:278`（cooperation-main 经 `src/services/auth_service.py:14-31` 收敛使用；uaca-pre 本地副本同样命中）
- 现象/触发条件：`SELECT ... logo_url FROM institution`（auth_service.py:269 只查 `logo_url`），而 278 行取 `org_row["org_logo_url"]` → KeyError。任何 `org_id` 指向真实机构行的用户，登录后 `/auth/me` 即 500。
- 根因：字段名笔误（DictCursor 行键为 `logo_url`），且该代码路径仅在机构行存在时执行——当前种子数据 `institution` 表为空、`user_admin.org_id=1` 悬挂，把 bug 藏住了。
- 证据：临时将 user 9002 的 `org_id` 指向已存在机构（测后已还原）：`curl /api/v1/cooperation/auth/me` → `{"code":500,"message":"'org_logo_url'"}`；日志 395/537 行 `KeyError: 'org_logo_url'`（Traceback 定位 auth_service.py:278）。
- 影响：机构用户 SSO 完全不可用——前端共享守卫（router/index.ts）`fetchCurrentUser` 失败 → 踢回门户登录页死循环；refresh 层面同样失败。6 个服务共用。
- 修复建议：改为 `org_row["logo_url"]`，或 SQL 里 `SELECT logo_url AS org_logo_url`；补一条机构行存在时的 /auth/me 集成测试。
- 置信度：高

### CM-002 【P0】审计日志 API 明文返回 `password_hash` 与加密手机号/身份证密文
- 位置：`packages/shared-python/ywjg_common/auth/audit_service.py:60-94`（返回 before_data/after_data 原样）；`services/cooperation-main/backend/src/api/v1/audit_logs.py:14-18`（端点收敛出口）；敏感字段入库源：sys_user 审计触发器（uaca-pre V2，全库同构 `public.sp_audit_log` V2__mysql_routines.sql:173-204）
- 现象/触发条件：任何具备 `system:audit:read`（或 admin 角色经 `is_admin` 绕过，src/core/dependencies.py:50）的用户请求 `/audit-logs`，`before_data` 内含完整 `password_hash`（bcrypt $2b$12$ 可离线爆破）、`phone_encrypted`、`id_card_encrypted`。
- 根因：`sp_audit_log` 全字段快照 + 查询接口无字段级脱敏。
- 证据：`GET /api/v1/cooperation/audit-logs` 返回 `"before_data":{"...","password_hash":"$2b$12$HsHVnJxrZycV3i1PlYYqcORJj0oh/nuX2wl0owmRwEpZt..."; DB 复核：audit_log id 最新一条 before_data keys 含 password_hash/phone_encrypted/id_card_encrypted。
- 修复建议：`sp_audit_log` 落库前剔除敏感列（或落库脱敏 hash）；审计查询层对 before/after 做白名单字段过滤；顺带收紧 admin 全权限绕过对审计可读的暴露面。
- 置信度：高

### CM-003 【P1】审计日志 `end_date` 过滤把"当天全天"排除：查当天必为 0 条
- 位置：`packages/shared-python/ywjg_common/auth/audit_service.py:49-50`（`created_at <= ${end_date}`，end_date 为日期字符串）
- 现象/触发条件：`GET /audit-logs?end_date=2026-10-22` → total=0；同库有 163 条 2026-10-22 记录。字符串 '2026-10-22' 与 DATETIME 比较即 '00:00:00'，当天 00:00:00 之后的记录全部落选——审计查询最常用场景直接失效。
- 根因：日期右边界未取 `end_date + 1 day` 或未拼接 `23:59:59.999`。
- 证据：API total(all)=163 vs total(end_date=2026-10-22)=0；DB `COUNT(*) WHERE created_at <= '2026-10-22'` = 0，`MIN/MAX(created_at) = 2026-10-22 00:31 ~ 09:29`。
- 修复建议：`created_at < DATE_ADD(${end_date}, INTERVAL 1 DAY)`；底层属共享件，6 服务同错。
- 置信度：高

### CM-004 【P1】/dashboard/overview?dept_id= 必 500：过滤列 `c.dept_id` 不存在
- 位置：`services/cooperation-main/backend/src/services/dashboard_service.py:69-76`（`AND c.dept_id = ${idx}`）；路由 `src/api/v1/dashboard.py:23-30`；前端契约 `src/api/dashboard.ts:35-37`（getDashboardOverview(params:{dept_id})）
- 现象/触发条件：带 dept_id 参数调用即 500。
- 根因：`admin.t_admin_credential` 实际列结构中无 `dept_id`（information_schema 复核：t_admin_credential 列集无 dept_id），凭资质挂医师而非科室。
- 证据：`curl '/dashboard/overview?dept_id=901'` → `{"code":500,"message":"(1054, \"Unknown column 'c.dept_id' in 'where clause'\")"}`；日志 211 行同错。
- 修复建议：经 `JOIN t_admin_physician p ON c.physician_id=p.id AND p.dept_id=$n` 落实科室口径，或从接口移除该参数。
- 置信度：高

### CM-005 【P1】机构软删除后同编码重建必 500（唯一性校验与库级 UNIQUE 不一致）
- 位置：`services/cooperation-main/backend/src/services/institution_service.py:28`（check 仅 `is_deleted=0`）；`src/sql/institutions.py:25-27`；库级约束 V1__mysql_baseline.sql:45 `UNIQUE KEY institution_org_code_key`；错误外泄叠加 `src/core/exceptions.py:110`（APP_DEBUG=true 时 500 消息为 str(exc)）
- 现象/触发条件：新建 TEST01 → 软删除 → 再次新建同码 → 500 `(1062, "Duplicate entry 'TEST01'...")`，且把 MySQL 内部错误原文直接返回给客户端。
- 根因：唯一性检查过滤了软删除行，而唯一索引不含 is_deleted；两处口径不一致 + 异常处理器 debug 透传。
- 证据：live 复现三连（create 200 → delete 200 → create 500），日志 629 行 IntegrityError。
- 修复建议：唯一性校验改为全量（含软删行，提示"编码已被历史机构占用"）；生产环境禁用 APP_DEBUG 透传。
- 置信度：高

### CM-006 【P1】refresh 轮换签发的 access token 丢失 `org_id` claim（登录/刷新 token 契约漂移）
- 位置：`packages/shared-python/ywjg_common/auth/auth_service.py:201-203`（refresh 不传 extra）vs `:111-116`（login 带 extra={"org_id"}；uaca-pre 本地 login 同样带，auth_service.py:109）
- 现象/触发条件：同一用户登录 token payload 含 `org_id:1`；30 分钟后 refresh 换发的 access token payload 无 org_id。任何依赖 JWT org_id 的受保护服务/端点在刷新后行为分叉（cooperation 目前从库重读，但 token 契约已破坏，跨服务共享公钥消费面存在）。
- 根因：收敛到共享实现时 refresh 重建 payload 漏掉了登录侧扩展 claim。
- 证据：decode 对比（base64 解码）：login `{'...','org_id':1}`，refresh `{'sub','username','role','type','jti','iat','exp','iss'}` 无 org_id。
- 修复建议：refresh 也查 `u.org_id` 并写入 extra，保证 access token claim 全生命周期一致。
- 置信度：高

### CM-007 【P1】领导驾驶舱大屏长期向决策者展示伪造数据（待办/趋势/饼图/半数 KPI 全为硬编码假数据）
- 位置：`services/cooperation-main/frontend/src/views/LeaderDashboard.vue:189-194`（待办 mock，页面只调 `loadData/loadAlerts`，从未请求 `/pending-tasks`）、`:176-185`（病历甲级率 94.5/手术安全核查率 97.2/指标达标率 88.6/不合理用药率 3.2 硬编码）、`:277-290 renderTrendChart`（"资质合规率/督导合格率"趋势 6 组数值硬编码）、`:292-331 initPieCharts`（三个环形/柱状图数值硬编码）、`:234-236,258-258`（无数据时兜底月份 1月~6月假轴）；`src/views/Portal.vue:195-207,223-228`
- 现象/触发条件：打开 /leader-dashboard 与门户驾驶舱，真实接口仅返回 0 值，页面仍呈现 94.5%、97.2%、856/112/18 等编造指标与编造预警（Portal 在 alerts 接口失败时保留 mock 数组）。
- 根因：Demo 占位数据未随真实接口接线清理，兜底方向是"假数值"而非"空态"。
- 证据：live `/dashboard/pending-tasks` 返回 []、/alerts 返回 []，页面上仍显示 4 条待办与 3 条 8 月预警。
- 修复建议：待办接 `/dashboard/pending-tasks`；未实现的 KPI/饼图以"数据建设中"空态呈现；接口失败走空态而非 mock。
- 置信度：高

### CM-008 【P2】"核心制度执行率"卡片展示的是 `credential_compliance_rate`（资质合规率），真正的督导合格率不展示
- 位置：`services/cooperation-main/frontend/src/views/Portal.vue:195`、`src/views/LeaderDashboard.vue:174-175`（两处同根因：`credential_compliance_rate` 被冠名"核心制度执行率"；后端 `supervision_pass_rate` 字段未上卡）
- 现象/触发条件：驾驶舱第一张 KPI 与资质合规率同值（live： 均 100.0），核心制度口径模块（check_type: handover/rounds_tier3...）另有数据列但未用于该卡。
- 根因：前端口径映射张冠李戴。
- 证据：接口返回 `{credential_compliance_rate:100.0, supervision_pass_rate:0.0}`，页面"核心制度执行率=100.0"而未完成的督导检查被忽略。
- 修复建议：该卡改绑核心制度执行率口径（可由 supervision 数据重算）或改标签为"资质合规率"。
- 置信度：高

### CM-009 【P2】机构 CRUD 不写审计上下文：audit_log 记成 user_id=0/'system'，真实操作人丢失
- 位置：`services/cooperation-main/backend/src/services/institution_service.py:25-62`（create/update/delete 均未 `db.set_user_context`）；对比同服务 `config_service.py:60-61` 正确写法；机制见 `packages/shared-python/ywjg_common/database.py:259-276` 与 `V2__mysql_routines.sql:183-185`
- 现象/触发条件：admin 创建/删除机构，audit_log 记录 `user_id=0, user_name='system'`，审计追溯失效。
- 根因：写路径漏设连接级 @app_user_id/@app_user_name 会话变量。
- 证据：DB 复核 audit_log id=145/154（module='institution'）均为 user 0/system，而操作者登录 id=9002。
- 修复建议：与 update_config 一致，在事务内 set_user_context 后执行写入。
- 置信度：高

### CM-010 【P2】audit_log 触发器不回填 request_url/request_method/request_ip/user_agent 且 user_role 恒 NULL→查询接口这些字段永远为空
- 位置：`services/cooperation-main/backend/db/migration/V2__mysql_routines.sql:198-203`（INSERT 列清单无上述列；user_role 硬编码 NULL）；查询端 `packages/shared-python/ywjg_common/auth/audit_service.py:61-89` 仍按这些列返回
- 现象/触发条件：审计页面 IP、UA、角色列全空，"操作来源追溯"字段形同虚设（live：所有 items 的 ip_address=""、user_agent=""、user_role=""）。
- 根因：sp_audit_log 仅依赖连接级 3 个会话变量，未传递请求上下文四元组。
- 修复建议：约定新增 @app_ip/@app_ua/@app_url 会话变量并由 set_user_context 写入；或应用层与触发器拆分记录。
- 置信度：高

### CM-011 【P2】logout 的 access token 黑名单只写不读：登出后 access token 仍有效至自然过期（最长 30 分钟）
- 位置：`packages/shared-python/ywjg_common/auth/auth_service.py:236-238`（写入 `blacklist:{jti}`，全仓库无任何读取方——grep 仅此一处写）；`ywjg_common/auth/login_router.py:31-35`（logout 路由根本不传 access_jti，连写都不发生）；校验端 `services/cooperation-main/backend/src/core/dependencies.py:53-105`（get_current_user 从不查黑名单）
- 现象/触发条件：用户登出/被顶号后，已签发的 access token 继续可用（含 dashboard/audit-logs 等只读接口），与 `代码注释"生产环境应加入黑名单"`承诺不符。
- 根因：黑名单机制仅有写端设计，读端从未实现；登录路由未收集 access jti。
- 证据：静态调用链（grep blacklist 全仓库 2 处均为写）；`POST /auth/logout` 后 token 依然可打 `/dashboard/overview` 200（access 未过期窗口内）。
- 修复建议：logout 接收 access_jti 并在 get_current_user 增加 `redis_client.exists(blacklist:{jti})` 短路校验。
- 置信度：高

### CM-012 【P2】SSO postMessage 注入不校验 event.origin：任意来源页面可向本应用窗口注入任意 token（会话植入/劫持）
- 位置：`packages/shared/src/sso/index.ts:57-75`（仅判断 `event.data.type==='SSO_AUTH'`；对比门户发送端 Portal.vue:266-273 明确指定目标 origin）
- 现象/触发条件：恶意页面与本应用同窗口链（iframe/弹窗关系）时，可 postMessage 注入攻击者 token，受害者后续操作绑定攻击者身份，数据被采集；亦可反复注入干扰 markTokenRejected 名单。共享件 ×6。
- 根因：接收端缺 origin 白名单校验。
- 证据：代码证据 + `initSSOLogin` 全局监听无判定分支。
- 修复建议：校验 `event.origin === portalOrigin`（或校验 token 有效性后由后端 /auth/me 仲裁）。
- 置信度：中

### CM-013 【P2】登录失败计数为读-改-写非原子：并发错误密码下丢计数，锁定阈值可被并发绕过
- 位置：`packages/shared-python/ywjg_common/auth/auth_service.py:47-61`（读 login_fail_count）、`:78-95`（+1 回写，无 `x=x+1` SQL 端自增）
- 现象/触发条件：N 个并发失败请求同值读旧计数、互相覆盖，实际失败 N 次计数只进 1~2；暴力破解锁定阈值形同虚设。实测中观测到计数回退异常（login 401 报"剩余 3 次"而 DB 回落为 2）。
- 根因：应用侧 read-modify-write。
- 修复建议：`UPDATE sys_user SET login_fail_count = IFNULL(login_fail_count,0)+1 ...`；锁定动作由 `WHERE login_fail_count+1 >= ?` 原子判定。
- 置信度：高

### CM-014 【P2】用户所属机构悬挂时静默"兜底第一个机构"：跨机构数据口径错乱
- 位置：`services/cooperation-main/backend/src/services/institution_service.py:79-85`；配套现状：`user_admin.org_id=1` 而 `institution` 表无 id=1（数据一致性缺口）
- 现象/触发条件：/auth/me/org 为 null；一旦新建任意机构（如测试机构），悬挂用户立即被算作"第一个启用机构"成员，dashboard 的 `_org_where(org_id)` 过滤口径被换格。live：创建 TEST01(id=2) 后 me/org 返回 TEST01。
- 根因："无机构→任意指派"兜底 + org_id 无外键/一致性校验机制。
- 修复建议：兜底逻辑删除或仅在用户明确无 org 角色（admin 平台运营）时启用；对 sys_user.org_id 增加软校验（登录时发现悬挂即报 warn 并置空）。
- 置信度：高

### CM-015 【P2】`_org_where` 用 `OR org_id IS NULL`：无机构归属数据对全部机构可见（数据权限边界）
- 位置：`services/cooperation-main/backend/src/services/dashboard_service.py:53-57`（同样用于 leader/overview/alerts/pending-tasks）
- 现象/触发条件：`org_id` 为 NULL 的 physician/incident/credential 行会被每个机构用户平等看见，多机构隔离语义不成立；空 org 数据集中的机构会串数据。
- 根因：NULL 行语义（"全局可见"）未与产品约定确认，直接影响驾驶舱统计归属。
- 修复建议：确认口径后二选一：NULL 仅 admin 可见，或 `org_id IS NOT NULL AND org_id=$n`。
- 置信度：高（代码事实确定，业务预期待定）

### CM-016 【P2】/dashboard/alerts 的 severity 过滤发生在 LIMIT 之后，且 'expired' 档丢失：结果不足且已过期资质展示降级
- 位置：`services/cooperation-main/backend/src/services/dashboard_service.py:284-316`（SQL LIMIT 取满 limit 行后才 `if req.severity and severity != req.severity: continue`）、`:287-292`（严重度分档含 'expired'）、`:371-372`（severity_order 无 'expired' → 落默认排序；前端 Portal.vue:337 无匹配色 → 蓝色"提醒"）
- 现象/触发条件：假如已过期的资质占满 limit 行，`alerts?severity=urgent` 返回空；已过期资质（应 urgent 红）在门户展示为蓝色"提醒"。
- 根因：过滤/分档在数据库截断后用 Python 做，且新档位未同步既有映射。
- 修复建议：severity 过滤下推 SQL（CASE 表达式入 WHERE），'expired' 纳入排序/颜色映射。
- 置信度：高

### CM-017 【P2】驾驶舱"督导合格率"分母剔除待整改记录且空数据显示 100% 合规
- 位置：`services/cooperation-main/backend/src/services/dashboard_service.py:123-138`（`SUM(CASE WHEN result IS NOT NULL...)` 作分母，status=2 未 recheck 的记录被整体排除）、`:512-517`（total_valid=0 时 compliance_rate=100.0）
- 现象/触发条件：本月无任何检查 → 监督合格率 0.0 同时资质合规率 100.0（live 两处分别如此），给"院领导"呈现"合规 100%"假象。
- 根因：统计口径未定义空数据语义；result 空（未完成）记录从合格率基数剔除。
- 修复建议：空数据返回 null + 前端空态；口径确认是否纳入未完成检查。
- 置信度：高（行为确定）

### CM-018 【P2】/dashboard/pending-tasks 的 status 查询参数接收但完全忽略（契约破裂）
- 位置：`services/cooperation-main/backend/src/schemas/dashboard.py:20`（PendingTaskQuery.status 定义）；`src/services/dashboard_service.py:161-271`（服务内无任何使用）
- 现象/触发条件：`?status=0` 与无参返回完全相同，前端按 status 过滤的调用将得到错误结果。
- 根因：收敛/迁移遗漏字段实现。
- 证据：live `?task_type=bogus&limit=2` 无法验证 status（种子无数据），代码层 recv 忽略确凿。
- 修复建议：实现 status 等值过滤或从 schema/route 删除参数。
- 置信度：高

### CM-019 【P2】门户"最新预警"读取后端不存在的 `dept_name` 字段：科室列恒"未知科室/全院"
- 位置：`services/cooperation-main/frontend/src/views/Portal.vue:335`（`a.dept_name || '未知科室'`）、`LeaderDashboard.vue:135`（`a.dept_name || '全院'`）；后端 `dashboard_service.py list_alerts` 返回字段（alert_type/alert_id/title/detail/severity/link/created_at，无 dept_name）；`api/dashboard.ts:58-66` AlertItem 接口同样无该字段
- 现象一旦：门户/驾驶舱预警流科室信息恒错。
- 根因：前后端契约不同步（接口想返回 dept 但没查 p.dept 关联）。
- 修复建议：后端 alerts 返回补 `dept_name`（JOIN department），或前端改用 title/detail 拆解。
- 置信度：高

### CM-020 【P2】删除不存在/已删除的机构返回 200"删除成功"（静默成功）
- 位置：`services/cooperation-main/backend/src/api/v1/institutions.py:57-64`（忽略 `delete_institution` 返回值；service 只 update 并返回 bool）
- 现象/触发条件：`DELETE /institutions/999999` → 200 删除成功。幂等语义掩盖了资源不存在的错误码需求（对比 GET/PUT 均返回 404）。
- 根因：路由未检查软删影响行数。
- 证据：日志 59108 行 + live 复现 `200 {"message":"删除成功"}`。
- 修复建议：result 为 False 时抛 NotFoundError。
- 置信度：高

### CM-021 【P2】当前部署 REDIS_ENABLED=false：改密/重置密码的 rt-epoch 世代吊销跨服务失效、refresh 名单重启即失忆
- 位置：`env.conf:REDIS_ENABLED=false`（cooperation/uaca 等共用）；`packages/shared-python/ywjg_common/redis_client.py:46-68`（进程内存降级）；`ywjg_common/auth/auth_service.py:121-128,181-185`（rt:/rt-epoch: 全依赖该存储）
- 现象/触发条件：a) uaca-pre 中改密 bump 的 epoch 只存在于其进程内存，cooperation 进程内仍是 "0" → 旧 refresh token 照常换新 token，"改密吊销全部旧令牌"承诺失效；b) uvicorn --reload/重启后所有 refresh token 蒸发，用户全体掉线；c) 多 worker 部署各存一份，吊销不确定。
- 根因：内存降级未阻断"安全敏感"功能（refresh 白名单/世代 epoch），只适合 Demo 单进程。
- 修复建议：REDIS_ENABLED=false 时对 auth 模块 fail-fast 或至少打 ERROR 级警报；部署必须启用 Redis。
- 置信度：高

### CM-022 【P2】APP_DEBUG=true 使 500 响应外泄 SQL/内部异常细节
- 位置：`services/cooperation-main/backend/src/core/exceptions.py:105-114`（`msg = str(exc) if settings.app_debug`）；`env.conf:APP_DEBUG=true`（该文件同时被 docker-compose env_file 生产引用约定，env 头注释表明全局共用）
- 现象/触发条件：CM-004/CM-005 均可直接返回 `(1054,...)`、`(1062, Duplicate entry...)` 等内部错误文本，泄露表结构信息。
- 根因：debug 开关默认开且全局 env 共享，缺少环境分级保护（仅 production 拦截 ENCRYPTION_KEY 这一项，见 config.py:80，未拦 debug）。
- 修复建议：app_env=production 强制 APP_DEBUG=false；500 消息固定"服务器内部错误"+日志侧记录。
- 置信度：高

### CM-023 【P2】审计/搜索 LIKE 模式未转义：%、_ 通配符注入致全量数据外泄
- 位置：`services/cooperation-main/backend/src/services/dashboard_service.py:400`（`keyword=f"%{req.keyword}%"`）、`packages/shared-python/ywjg_common/auth/audit_service.py:42`（user_name LIKE）
- 现象/触发条件：`GET /dashboard/search?keyword=%` → 全部医师/科室/制度文档 12 条（live 证实 total=12 返回全量）；低权限用户可借此枚举非本机构数据（该搜索无 org 过滤，见 CM-015 关联）。
- 根因：LIKE 通配符参数未转义（有参数化无通配符处理）。
- 修复建议：转义 `%_\` 后再拼入 LIKE；搜索接口补 org/dept 权限过滤。
- 置信度：高

### CM-024 【P3】global_search 医师/科室/制度无机构与科室级权限过滤
- 位置：`services/cooperation-main/backend/src/services/dashboard_service.py:398-486`（三个子查询均无 org/dept 约束，仅凭 `dashboard:read` 一票放行）
- 现象/触发条件：任意具备 dashboard:read 的机构低权用户可跨机构枚举医师姓名/工号。
- 根因：搜索接口未复用 `_org_where`。
- 修复建议：按当前用户 org_id 过滤医师/制度；机构管理员可见全科室等设计需落约定。
- 置信度：高

### CM-025 【P3】登录页"APP 扫码"死功能 + 二维码依赖公网 api.qrserver.com
- 位置：`services/cooperation-main/frontend/src/views/Login.vue:97-107,139-142`
- 现象/触发条件：切到"APP 扫码"只有一张外网静态二维码图（api.qrserver.com，指向 hospital.medical-supervision.cn/app-login 假域），无任何扫码校验接口；内网部署加载失败，用户可登录路径被封死一个入口，且向第三方泄露门户公网出口 IP/Referer。
- 修复建议：下线该 tab 或接真实扫码 API；二维码用本地生成。
- 置信度：高

### CM-026 【P3】/docs、/redoc、/openapi.json 未鉴权暴露全部端点清单
- 位置：`services/cooperation-main/backend/src/main.py:64-66`
- 现象/触发条件：`curl /openapi.json` 无需 token → 200，完整接口枚举（含 /health、auth 等），内网 Census/攻击面枚举成本为 0。
- 根因：FastAPI 默认文档开启，未按环境禁用。
- 修复建议：app_env=production 时 docs_url/openapi_url 置 None。
- 置信度：高

### CM-027 【P3】refresh 不校验角色已删除：被删角色的用户可继续刷新获得新 token（与 login 口径不一致）
- 位置：`packages/shared-python/ywjg_common/auth/auth_service.py:188-195`（JOIN sys_role 无 `r.is_deleted=0`）；login `:54` 有该过滤
- 现象/触发条件：角色被软删后，持旧 refresh token 的用户刷新得到的 access token 角色依旧，权限决策（dependencies 于库重查会拒 401，但 uaca-pre 用户资料等走 token role 的场景例外）出现 7 天窗口期。
- 修复建议：refresh 同 login 的 JOIN 条件，role 失联即返回 401"请重新登录"。
- 置信度：高

### CM-028 【P3】`rejectedTokens` 名单只增不减：长驻前台内存泄漏 + 存活 token 误拒面扩大
- 位置：`packages/shared/src/sso/index.ts:25-30`
- 现象/触发条件：每个失效 token（约每 30 分钟）新增一个 RS256 字符串（~700B+Set 开销）；SPA 常驻 24h 即数百条。极端情况下（后台广播旧值）同值 token 永久拒绝，新 SSO 注入被忽略直至页面刷新。
- 修复建议：只保留最近 N=16 条（环形名单）或用 Map<token, timestamp> 定期清理。
- 置信度：高

### CM-029 【P3】Redis 降级内存存储无容量上限：过期 rt 键永驻进程
- 位置：`packages/shared-python/ywjg_common/redis_client.py:46-54`（`_mem_get` 仅在访问该 key 时惰性删除；`rt:{jti}` 过期后从不被访问 → 永不复用内存）
- 现象/触发条件：每次 login/refresh 各写入一条，7 天长跑进程内存只增不减（每条 ~80B×2 token），且含长期持币数据。
- 根因：降级实现缺 GC。
- 修复建议：读写时批量清扫过期键，或 set 时记录上限触顶 LRU 清理。
- 置信度：高

### CM-030 【P3】Lucide 风格死导航：AppSidebar/AppLayout 从未挂载路由且菜单指向不存在页面
- 位置：`services/cooperation-main/frontend/src/components/Layout/AppSidebar.vue:72-76`（/physicians、/incidents 无对应路由 → 命中通配 404 页 router/index.ts:27-31）、`AppLayout.vue` 全组件（router 无任何引用，属死代码与 404 引爆点）
- 现象/触发条件：任何后续把 AppLayout 引回路由的作品会立即得到 404 菜单。
- 根因：历史布局组件与最新门户路由未对齐。
- 修复建议：删除或补齐对应路由（若保留）。
- 置信度：高

### CM-031 【P3】CSV 导出存在公式注入（CSV Injection）风险
- 位置：`services/cooperation-main/frontend/src/utils/export.ts:7-13`（escapeCell 只处理引号/逗号/换行，不拦截 `=`、`+`、`-`、`@` 前缀）
- 现象/触发条件：审计日志 user_name、医师姓名等用户可控字段一旦含 `=HYPERLINK(...)`/`=cmd|' /C ...'!A0`，管理员导出打开 CVS 时在 Excel 中执行。
- 根因：常规 CSV 转义未含公式注入防护。
- 修复建议：单元格首字符为 `=,+,-,@` 时前置 `'` 或空格。
- 置信度：中

### CM-032 【P3】institutions 列表接口与文档口径不符：未过滤 status=0（注释称"启用的机构"）
- 位置：`services/cooperation-main/backend/src/sql/institutions.py:4-15`（无 status 过滤）vs `institution_service.py:13-16` docstring、get_user_current_org 兜底查询 `:81-84`（status=1）
- 现象/触发条件：禁用机构照样出现在下拉/门户切换列表，用户误选后 dashboard 统计空。
- 修复建议：列表加 `AND status=1` 或显式返回 status 供前端禁用置灰（用户存在归属显示需求时选后者，但需与"启用"注释对齐）。
- 置信度：高

## 与共享包调用边界确认
- 登录/刷新/登出/审计查询 = `ywjg_common.auth.*`（CM-001/002/003/006/011/013/021/027 同根因影响 uaca-pre、quota、administration、bern-drg、data-front 的同名接口）。
- 前端 request/auth/sso/router/institution/user 共享（CM-007 部分影响其余门户）。
- 未发现 cooperation 侧对 shared 的越界写调用（只读用户接口由 uaca-pre 承担，口径正确）。

## 复现命令存档（关键条目）
```bash
T=$(curl -s -X POST http://127.0.0.1:8001/api/v1/cooperation/auth/login -H 'Content-Type: application/json' -d '{"username":"user_admin","password":"Admin@2026!"}' | jq -r .data.access_token)
# CM-001: 需临时将 sys_user.org_id 指向已存在 institution 行后 GET /auth/me
curl -s "http://127.0.0.1:8001/api/v1/cooperation/audit-logs?page=1&page_size=1" -H "Authorization: Bearer $T" | jq .data.items[0].before_data.password_hash
curl -s "http://127.0.0.1:8001/api/v1/cooperation/audit-logs?end_date=2026-10-22&page_size=1" -H "Authorization: Bearer $T" | jq .data.total   # 0
curl -s "http://127.0.0.1:8001/api/v1/cooperation/dashboard/overview?dept_id=901" -H "Authorization: Bearer $T"   # 500
curl -s "http://127.0.0.1:8001/api/v1/cooperation/dashboard/search?keyword=%25" -H "Authorization: Bearer $T" | jq .data.total    # 全量
```
