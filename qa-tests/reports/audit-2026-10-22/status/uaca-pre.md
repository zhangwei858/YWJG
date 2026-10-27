# uaca-pre 复核状态台账（2026-10-22 复核阶段 → B3 修复批回写）

> 复核对象：`qa-tests/reports/audit-2026-10-22/uaca-pre.md` 全部 39 条缺陷。
> 复核方式：git 工作区 diff（services/uaca-pre 26 个 M + 未跟踪 V3/V4/audit_context.py/Home.vue）+ 当前代码阅读 + live 只读验证（8002 GET / MySQL SELECT）。未做任何写操作（POST/PUT/DELETE 判定一律标"静态"）。
> live 基线：`user_admin`（id=9002，org_id=1）经 8001 门户登录取 RS256 token；服务已运行新代码（`GET /roles/permissions` 200、422 新契约生效）。
> **B3 修复批回写（2026-10-22 15:55-17:20，分支 `fix/audit-2026-1022`）**：逐条 live + 真表重算见
> `fix-log/uaca-pre-fix.md`（30 项断言全 PASS）；本表已把复核阶段的"静态"判定升级为真实写操作复验结论。

> **B9 收尾（2026-10-24）**：新增 UACA-040（本单元前端 CSV 导出无公式防护，跨单元 BERNDRG-032），与其余四个 SPA 统一为 `export * from '@ywjg/shared/export'`，权威实现 `packages/shared/src/utils/export.ts`。`.logs/qa/b9_verify.mjs` 52/52 PASS（含转译后真函数 13 条行为用例），本单元前端 `vue-tsc --noEmit` exit=0。ADMIN-006 所需的 `training:question:manage` 已由 V6 播种（见 UACA-004 补充），T-1 关闭。

## 汇总

- **B3 后：已修✅ **36** / 部分修复 **0** / 未修 **0** / 未确认 **0** / 延后-产品 **2**（016、024 剩余）/ 延后-迁移 **1**（034）/ 延后-其他批 **1**（028 institution 主数据归 cooperation）/ 复核不符 **1**（跨单元 SHR-012，见下）；本单元条数 **40**（复核 39 + B9 新登记 040）
- **M1 后：已修✅ **37** / 延后-产品 **2** / 延后-迁移 **0**（034 已落地）/ 延后-其他批 **1**；UACA-034 的分区滚动由 `audit_partitions.py` + CI 闸门 + live `--apply` 收口。
- 复核阶段原始计数（26 已修 / 6 部分 / 5 未修 / 2 延后）已被 B3 全部吸收：未修 5→0、部分修复 6→0（024 转延后-产品、028 转延后-其他批）、已修残留闭 2 条（012 前端强制改密、021 共享拦截器 detail 归一）
- 特别核对结论：
  - **UACA-001**：V3 触发器写侧脱敏 + 存量清洗 + 共享/本地读侧白名单**三层均已覆盖**，live `audit_log` 含 `password_hash` 行数 = 0、含 bcrypt 密文行数 = 0（SELECT 佐证）。
  - **UACA-004 / R7**：V4 播种 111 个权限码，经脚本与全仓 6 服务 `require_permission("...")` 全集比对**零缺失、零多余**（含 `system:*` 全部 9 码、ADMIN-006 转呈所需 `t_admin_complaint:transfer` 等 administration 后端码）；live `sys_permission`=111、`system:*`=9、admin 角色已绑定 9 条。R7 联动：ADMIN-006 的"后端码播种"已由本迁移满足，其**前端码表对齐（physician:read 短码）仍归 administration 批次（B4）**。
  - **跨单元项**：UACA-014 前端部分（SSR origin/source 校验）在 `packages/shared/src/sso` 完成（SHR-010）；后端安全头未做。UACA-017 共享实现同步修复（SHR-018）。UACA-028 的 `institution` 种子缺 id=1 记录（表归 cooperation 域，非本单元迁移）。

## 逐条状态表

| 编号 | 级别 | 标题 | 状态 | 复核依据（文件:行 或 live 证据，一两行）|
|---|---|---|---|---|
| UACA-001 | P0 | 审计明文落 password_hash/PII | 已修✅ | V3:59-124 触发器 JSON 不再含三敏感列；V3:231-241 存量 JSON_REMOVE；读侧 `ywjg_common/auth/audit_service.py:22-40`+`uaca services/audit_service.py` 白名单脱敏。live：`select count(*) … like '%password_hash%'`→0，`'%$2b$%'`→0，GET /audit-logs 无泄漏 |
| UACA-002 | P0 | 多机构隔离缺失 | 已修✅ | `dependencies.py` CurrentUser 增 org_id；`user_service.py:126-131`(_assert_same_org)/list view_org 过滤/get/update/reset/status/delete 全覆盖。live：org_id=18 的 qa1022v_iso 不出现在 org=1 管理员列表（GET /users total=3 与 items 一致）。注：admin 也无跨机构特权（产品口径待定） |
| UACA-003 | P0 | update_user 写脏 role_id+假404 | 已修✅ | `user_service.py:237-253` `_validate_role_and_dept`（create/update 共用，0 非法），先校验后写、读回复查同机构（静态，禁 POST） |
| UACA-004 | P0 | system:* 未种子化，RBAC 失效 | 已修✅ | V4 迁移（111 码全集+system:*绑 admin）已应用：live `sys_permission`=111、`system:%`=9、role admin 绑定 9；新增 `GET /roles/permissions`（roles.py:67-83）live 200/111 条；前端穿梭框改全量（RoleList.vue） |
| UACA-005 | P1 | 软删除+唯一索引重建 500 | 已修✅(B3) | `core/exceptions.py:96-104` 新增 IntegrityError 处理器（errno 1062 → 409，非 1062 原样抛）；`services/dict_service.py:56-67,108` 查重口径与库约束同域（含软删行）→ ConflictError；`api/v1/roles.py:101-108` 角色码重复 409。live：同名重建（建→软删→再建）→ **409**（修前 500 且外泄 pymysql 元组）、字典同值重建 → 409；真表重算无半写脏行 |
| UACA-006 | P1 | 旧 access token 改密/登出后仍可用 | 已修✅ | `dependencies.py:101-113` 校验 `blacklist:{jti}`+`epoch` 世代；`login.py` logout 解析 Bearer 传 access_jti；`auth_service.py logout():255-269` 写黑名单；登录/refresh 载荷带 epoch。注：其他服务签发的 token 无 epoch 声明，仅黑名单兜底（≤30min 自然过期）→ **B2 已闭该注**：共享 `auth_service.py:123-132` 登录侧 AT 也带 epoch，六服务一致，改密即时跨域吊销（live C1–C12，见 `fix-log/cooperation-main-fix.md` 第二轮 §三） |
| UACA-007 | P1 | 失败计数读改写非原子 | 已修✅ | `auth_service.py:102-118` 单条 UPDATE 原子自增 `login_fail_count+1` + `IF(@uaca_new_fail>=N,…)` 同句锁定，先写后读判定（静态，禁 POST 爆破测试） |
| UACA-008 | P1 | 密码策略形同虚设 | 已修✅ | `user_service.py:34-52` validate_password（≥8、3 类字符、禁空白/同名/同旧密），create/change/reset 三路径统一调用；`users.py` 入参 min_length 6→8；schema UserCreate 8 保持 |
| UACA-009 | P1 | 非法 perm_code 静默清空角色 | 已修✅(B3 闭残留) | `roles.py:250-261`：先取全量码集合，非法码 422 列出；INSERT 后校验行数不符即事务回滚。原"显式 PATCH `[]` 仍可清空系统角色"残留已在 B3 闭：`roles.py:245-248` 内置角色空清单 → 422（前端 `RoleList.vue:163-165` 同口径提示）。live：`PATCH /roles/1/permissions []` → **422** |
| UACA-010 | P1 | sys_role_permission 零审计 | 已修✅ | V3:208-223 INSERT/DELETE 触发器已建：live `information_schema.triggers` 两条齐、`audit_log module='sys_role_permission'` 28 条（GRANT/REVOKE 含 role_id/perm_id） |
| UACA-011 | P1 | 自改 role_id 提权链 | 已修✅(有残留) | `user_service.py:300-303` 禁改自己角色；`roles.py:196-198` 非超管禁改 is_system 角色、:215-219 授权须 ⊆ 自身权限。残留：未按角色 level 限制跨账号提权（持 system:user:manage 者仍可把他人都升成 admin，静态） |
| UACA-012 | P1 | 密码过期只提示不拦截 | 已修✅(B3 闭残留) | 后端：`dependencies.py:44-60,137-139` 过期非豁免路径 403、`auth_service.py:308-310` `/auth/me` 计算 need_change_password、改密/重置/建号写 `password_expired_at=+90d`。前端闭环（B3）：`api/v1/users.py:108-114` 自助改密改挂 `get_current_user`（去权限码，越权仍由服务层拦死）、新增 `views/ChangePassword.vue` + `api/auth.ts changeOwnPassword()` + `router/index.ts:41-42` 注册路由、共享守卫 `packages/shared/src/router/index.ts:43-58,69,118,166` 强制落改密页（仅在该 SPA 注册了 ChangePassword 时生效）、`request/index.ts:215` 403 透出后端 message。live：过期后 `GET /users`→403"密码已过期，请先修改密码"、浏览器 `/roles`→强制跳 `/change-password`、改密 200 后真表 hash 变更 + `expired_at=+90d` + 旧 token→401 + 新密码登录 need_change_password=false |
| UACA-013 | P1 | 无权限用户 '/' ⇄ '/users' 无限重定向 | 已修✅ | `frontend/src/router/index.ts:9-22` '/' 不再 redirect，新增 public Home；未跟踪 `views/Home.vue`：找第一个可访问菜单跳转，全无权则停留 403 提示页；共享守卫 `packages/shared/src/router/index.ts:49-52` public 先放行 |
| UACA-014 | P1 | SSO postMessage 无 origin 校验+无安全头 | 已修✅(B3 闭后端) | 前端：`packages/shared/src/sso/index.ts` SHR-010 `isTrustedSsoMessage`（origin 白名单+source 校验）。后端（B3）：新增 `packages/shared-python/ywjg_common/security_headers.py`（X-Frame-Options=SAMEORIGIN + CSP frame-ancestors 'self' + nosniff + Referrer-Policy + Permissions-Policy + CORP），六服务 `main.py` 统一挂载（uaca:10,81 / cooperation:10,81 / admin:10,84 / quota:10,91 / bern-drg:10,84 / data-front:13,87）。live：六服务 `/health` 响应头 **6 项全命中**。未做：SSO nonce/state 一次性校验（需门户-子应用协议改造，转 B1/B2） |
| UACA-015 | P1 | PII 加密用仓库占位密钥 | 已修✅(B3) | `packages/shared-python/ywjg_common/config.py:24-25` `is_placeholder_aes_key()`、`:74-75` `ENCRYPTION_KEY_FILE`、`:102-116` `effective_encryption_key`（环境变量优先→读密钥文件，不可读即抛）、`:123-134` 占位/非法密钥非本地拒绝启动；`services/uaca-pre/backend/src/config.py:17-32` 启动校验；`env.conf`+`start-dev.sh` 改注入随机 32B 到 gitignore 的 `.secrets.local/aes-key`。live：用该文件密钥解密库中密文 → **13800001234**（与写入探针一致）；用仓库占位串解密 → 失败；`GET /users` 手机号为 `138****1234`。未做：key_version 轮换与存量重加密 |
| UACA-016 | P2 | sys_config 无种子无新增接口 | 延后-产品 | live：`GET /system/configs`→[]、`select count(*) from sys_config`→0；system.py/config_service 无 POST/DELETE（工作区未改）。配置项清单需产品口径后随迁移播种 |
| UACA-017 | P2 | 审计日期边界/user_id=0 过滤缺陷 | 已修✅ | uaca 本地实现 `services/audit_service.py`（fromisoformat 归一、end 含整天、user_id is not None）；共享侧 SHR-018 `< 次日`。live：10-01~10-22 total=449（原为 0）、user_id=0 total=187 全为 0、非法日期 422 字段化、AuditLogs.vue 加 value-format |
| UACA-018 | P2 | 审计 IP/UA/角色恒空 | 已修✅(A0 收尾) | 复核阶段依据（`main.py` 本地中间件 + `core/audit_context.py` 写 @app_ip/@app_user_agent/@app_role、live ip/ua 有值但 dict/config 路径 role 仍空）成立。**A0 收尾**：本地实现删除，改挂共享 `AuditContextMiddleware`；`set_user_context` 一条 SET 写满八项（未传 role 的 dict/config/user 写路径由 JWT `role` 声明自动补齐），登录用 `role=` 覆盖。live：`PUT :8004/:8003/departments/901`、`POST :8001/institutions` 等新审计行 `user_role=admin` 非空，`LOGIN/LOGIN_FAIL` 行五列全非空 |
| UACA-019 | P2 | 字典/配置操作人被强制记 system | 已修✅ | V3 sp_audit_log 优先消费会话变量（p_system 降为兜底语义）；live：10-22 后 dict_item 行 user_id=9002/user_admin（原 0/system） |
| UACA-020 | P2 | 登录审计归属错+每次 2 条全行 | 已修✅ | V3 trg_audit_sys_user_upd 心跳降噪（仅登录列变化不记）；`auth_service._audit_login` 精简 LOGIN/LOGIN_FAIL 行带 IP/UA。live：module='auth' LOGIN 23/LOGIN_FAIL 14 条，sys_user 无全行心跳新增 |
| UACA-021 | P2 | 422 原生 detail 数组破坏契约 | 已修✅(B3 闭残留) | uaca 侧 `core/exceptions.py:81-94` RequestValidationError → {code:422,message,data.errors}；共享侧（B3）`packages/shared/src/request/index.ts:33-52` 新增 `extractErrorMsg()`（message 优先 / detail 字符串直采 / 数组拼成 `参数校验失败：field: msg；…`），拦截器 :130 统一走它。live：role_code 五种非法形态 422 提示可读。未做：把两个异常处理器提升到共享包，使其余五服务同契约输出 → B1 |
| UACA-022 | P2 | 用户名可枚举（耗时侧信道+禁用文案） | 已修✅(B3) | `packages/shared-python/ywjg_common/security.py:102-107` `_DUMMY_PASSWORD_HASH`+`burn_password_verify()`（cost=12 同成本）；`services/auth_service.py:104-110` 不存在/已删分支先烧 bcrypt 再统一文案 + 补 LOGIN_FAIL（user_id=0）；`:112-121` 状态/锁定判定后置于密码校验后。live：三输入服务端耗时 **Δ=5–9ms**（修前 ≈384ms）；"账户已被禁用"只在密码正确时出现（密码错+禁用账号 → 不含"禁用"） |
| UACA-023 | P2 | 前端可编辑 dict_value 后端静默忽略 | 已修✅ | 契约补齐：`schemas/system_management.py:18-21` DictItemUpdate 增 dict_value；`dict_service.py:91-99` 更新+组内唯一冲突 409（live audit 见 qa1022v_dict v1→v2 UPDATE 记录，修复会话已验） |
| UACA-024 | P2 | 字典分组无法新建/空编码脏数据 | 延后-产品(B3 改判) | 已闭面：`dict_code min_length=1` 堵死空编码（schemas:10）。剩余面（分组是否升格为独立实体、`POST /dicts/groups`、"删组内最后一项整组消失"）需产品口径，非单方可修 → 与 UACA-016 同组延后 |
| UACA-025 | P2 | 穿梭框只有已分配项/无新建角色/系统角色可清空 | 已修✅(B3) | 全量清单接口+穿梭框（见 004）；**B3 补齐**：`api/v1/roles.py:193-232` 新增 `DELETE /roles/{id}`（内置拒删 422、仍被在用账号引用拒删 422——登录 INNER JOIN `r.is_deleted=0` 会瞬间锁死这些账号；事务内软删+清绑定）、`:245-251` 内置角色权限清单为空 → 422；`frontend/src/api/role.ts` createRole/updateRole/deleteRole + `views/RoleList.vue:39,64,125,163-165,200,230` 新建/编辑弹窗与删除确认（`:disabled=row.is_system`）。live：POST→200 真表 `{id:9,is_system:0}`、DELETE /roles/1→422"系统内置角色不可删除"、引用中→422"该角色仍有 1 个在用账号…"、解除后→200 且 `is_deleted=1`/绑定 0、`PATCH []`→422；浏览器 QA-UPPER 被 pattern 拦下、审计行 206-208 五列齐 |
| UACA-026 | P2 | 科室 physician_count 恒 0 | 已修✅ | `sql/departments.py:24-31` 聚合子查询+org 过滤；live：GET /departments → 901:3、902:2、903:2（原全 0） |
| UACA-027 | P2 | 前端声明的科室接口后端全 404 | 已修✅(B3) | 定性：科室主数据维护权在 administration（8004 `api/v1/departments.py`），uaca 只读 tree/flat 是正确的——修的是**前端的悬空声明**。`frontend/src/api/department.ts` 删除 summary/CRUD/physicians 五个恒 404 且无页面调用的声明并在文件头登记口径。live：`grep -rn "summary\|physicians" services/uaca-pre/frontend/src` 仅注释命中；后端路由仍只有 `""`/`/flat`；`vue-tsc --noEmit` OK |
| UACA-028 | P2 | 新用户 org_id 恒 NULL/institution 空 | 已修✅(本单元)+延后-其他批 | 本单元已到位：create_user org 继承 + 显式校验 + 跨机构建号禁止（user_service.py:268-281）。剩余：`/auth/me` `org_name=null` 源于 `institution` 无 id=1 基线记录，该表属 **cooperation 域** → 播种归 B2（B3 fix-log 第七节已挂 pointer） |
| UACA-029 | P2 | 管理员可自降级/自禁用锁死系统 | 已修✅ | 禁自改状态（change_user_status 首行）、禁自改角色（同 011）、`_assert_not_last_admin` 降级/禁用/删除三路径保护最后一个启用 admin（静态，POST 禁用） |
| UACA-030 | P2 | 改密接口 IDOR | 已修✅ | `user_service.py change_password` 首行 `user_id != operator.user_id → 403 语义拒绝`（PermissionError_），管理员改他人走 reset-password（静态） |
| UACA-031 | P2 | 重置密码不解锁不清过期 | 已修✅ | reset/change UPDATE 均带 `login_fail_count=0, locked_until=NULL, password_expired_at=+90d`（user_service.py:400-410,428-438）（静态） |
| UACA-032 | P2 | dept_id 不校验且无法置空 | 已修✅ | `_validate_role_and_dept`（0/不存在均 422）+ `model_fields_set` 区分未传/显式 null，"dept_id":null 可清空（user_service.py:296-345）（静态） |
| UACA-033 | P2 | 手机号/邮箱无格式校验 | 已修✅ | `_validate_contact_info`：`^1[3-9]\d{9}$` + email 正则 + trim，create/update 均调用（user_service.py:55-66,257,299）（静态） |
| UACA-034 | P3 | 审计分区仓库漂移/无滚动策略 | 已修✅(M1·迁移批) | `tools/mysql-migration/audit_partitions.py` 改为**逐月边界集合**判定（只看最大边界会漏中间洞），缺失边界切"边界大于它的第一个现有分区"而非只切 pmax，并给出旧命名 WARNING；CI 新增"先证能发现缺口（干跑 exit 1）→ `--apply` → 复验 exit 0"三步。live：2026-10-24 对 `public.audit_log` 应用后边界 = 09-01/10-01/**11-01**/12-01/2027-01-01 + pmax（改前缺 11-01），`.logs/qa/m1_verify.mjs` 034a~034c 独立重算"本月/下月各有专属分区 + 无中间洞 + 判定对缺边界敏感" |
| UACA-035 | P3 | 深分页无上限 | 已修✅(B3 闭残留) | 审计查询 page>1000 → 422（复核时已验）；**B3**：`api/v1/users.py:22-30` `_MAX_PAGE` + `Query(1, ge=1, le=_MAX_PAGE)`（与审计同口径）。live：`GET /users?page=1001` → 422、`page=1000` → 200。keyset/COUNT 缓存未做（性能项，非正确性） |
| UACA-036 | P3 | sys_role.is_deleted JOIN 口径不一 | 已修✅ | user_service（_fetch_user_row/list/count）、auth_service login(:79)/me(:282) JOIN 全部补 `r.is_deleted=0`，与 dependencies.py:123 口径一致 |
| UACA-037 | P3 | role_code 可空串 | 已修✅(B3) | `api/v1/roles.py:28` 补 Pydantic `pattern=^[a-z][a-z0-9_]{1,31}$`（小写字母开头、仅小写字母/数字/下划线、2-32 位）+ 名称非空白校验；:92-95 保留空白/admin 保留字拦截。live：`''`/`'a'`(过短)/`'Abc'`(大写)/`'1abc'`(数字开头)/`'ab-cd'`(连字符) **五种非法形态全部 422** |
| UACA-038 | P3 | status=2 与"禁用"文案混淆 | 已修✅ | `schemas/user.py:36` ge=0 le=1；`change_user_status` 显式拒绝 status=2（"锁定由系统自动管理"）；锁定只走 locked_until，重置即解锁 |
| UACA-039 | P3 | reset-password 用 query 传 user_id | 已修✅(B3) | `api/v1/users.py:127` 改 `POST /users/{user_id}/reset-password` 路径参数（与其余 REST 端点同构）。live：路径参数 → 200、旧 `?user_id=` query → **405**（不再静默 422）；真表重算 `password_hash` 变更 + `login_fail_count=0` + `locked_until=NULL` + `password_expired_at=+90d`。前端改密/重置入口随 UACA-012 的 ChangePassword.vue 落地 |
| UACA-040 | P2 | 前端 CSV 导出未防公式注入（B9 新登记，跨单元 BERNDRG-032） | 已修✅(B9) | uaca-pre 的 `frontend/src/utils/export.ts` 原为自持副本且无 `=+-@` 防护。B9 统一为 `export * from '@ywjg/shared/export'`；权威 `packages/shared/src/utils/export.ts` 的 `escapeCell` 前置 `'`，保留 BOM/CRLF/引号转义。行为闸门在 Node 里转译执行真函数 13 条用例全 PASS；本单元 `vue-tsc --noEmit` exit=0 |

## 待修清单（B3 修复批后：仅剩跨单元/延后项）

- **B3 已闭（本单元）**：UACA-005/012(前端闭环)/014(后端安全头)/015/021(共享拦截器)/022/025(角色 CRUD+DELETE+禁清空内置)/027/035/037/039 —— 逐条 live + 真表重算见 `fix-log/uaca-pre-fix.md`（30 项断言全 PASS）。
- **跨单元转出**：
  - UACA-014 剩余（nonce/state 一次性校验）→ B1/B2（与 SHR-010/011 发送侧同批）。
  - UACA-021 剩余（409/422 处理器上共享包，使其余五服务同契约）→ B1。
  - UACA-028 剩余（`institution` id=1 基线播种）→ B2（cooperation 域）。
- **延后**：UACA-016（产品）、UACA-024 剩余（产品）。~~UACA-034（迁移滚动分区）~~ → **已由 M1 落地**（`audit_partitions.py` 边界集合判定 + CI 三步闸门 + live `--apply`，m1 034a~034c）。
- 小项：**UACA-018 残留**（已完成·A0）—— `core/audit_context.py` 与 14 处 `apply_audit_session` 调用整体删除（roles 3 / dict 3 / user 6 / config 1 / auth 1），请求上下文改由共享 `AuditContextMiddleware` 采集、`set_user_context` 一次写满八项会话变量（dict/config 等未传角色的写路径因此自动带上 `user_role`）；登录路径无 token，用 `set_user_context(..., role=row["role_code"])` 覆盖。

## 风险与遗留

1. **fix-log 已补**：复核阶段"无逐条留痕"的风险已由 `fix-log/uaca-pre-fix.md` 关闭——本批 30 项 live 断言（19+11）全 PASS、浏览器真实链路 + 真表独立重算、探针回收 0/0/0/0；复核阶段标"静态"的条目（003/029/031/032/033）代码未变、本批未重跑写路径，其余 10 条已升级为真实写复验。
2. **测试数据清理**：本批 harness（`.logs/qa/b3_verify.py`、`b3_role_pw_verify.py`）改为一进即 `pre_clean()` 幂等回收上轮崩溃残留，且 harness 直写库在同一连接上把审计会话变量归因给 `qa-probe-cleanup`（否则会被误归 `system`）；结束时 `sys_user/sys_role/sys_role_permission/audit_log` 同前缀残留重算 **0/0/0/0**。复核阶段记录的 `qa1022v_*` 系更早会话遗留，未由本批回收（登记为待清）。
3. **审计会话变量复位缺口**（已闭·A0）：复核时 `ywjg_common/database.py` `_CTX_VARS` 只复位 @app_user_id/@app_user_name/@app_module，V3/audit_context 新增的 @app_ip/@app_user_agent/@app_role 未入清单——连接池复用会把上一次请求的 IP/UA/角色串写进后续审计行。A0 已把 `_CTX_VARS` 改为引用 `audit_context.AUDIT_CONTEXT_VARS`（8 项，与写入清单同源），并由单测 `test_transaction_reset_covers_every_context_var` 断言两者一致；实测裸写（不调 `set_user_context` 的第二条连接复用）审计行五列全 NULL。
4. **admin 无跨机构特权**：org 过滤对 is_admin 同样生效（list/get/update 均按本人 org），多机构统一运维暂不可行；需产品确认是否给超管显式跨机构开关。
5. **epoch 吊销链覆盖不全（已完成·B2）**：其他服务（8001 门户等）签发的 access token 无 epoch 声明，uaca 侧仅黑名单兜底；全链路吊销待 shared login_router/auth_service 批次统一 → **B2 已在共享 `auth_service.py:123-132` 给登录侧 AT 补 `epoch`**，live 复验：探针账号在 8001 登录 → 8002 管理员重置密码 → 同一 AT 在 8001/8002 **均立即 401**（文案"登录凭证已失效（密码已变更），请重新登录"），旧 RT 同步失效，且探针改密不牵连管理员会话（`rt-epoch:{uid}` 按 uid 隔离）。证据 `.logs/qa/b2_verify.py` C1–C12、台账 `status/shared-packages.md` 待修项 13。
6. **UACA-011 残留**：跨账号"升他人到 admin"未限 role level（持 `system:user:manage` 者仍可把他人升为 admin）——需先定"level 是否构成授权上界"的产品口径，本批未动；025 的"内置角色可被超管 PATCH [] 清空"已闭（roles.py:245 同口径拦截 + 前端提示）。
7. **环境陷阱（复验必读）**：`.logs/qa/restart-backends.sh` 原先只杀 netstat 端口属主，Windows 下 uvicorn reload 是三层进程树（venv 启动器→run.py 父→multiprocessing-fork 子），会留下孤儿子进程用旧代码在同端口服务。本批改为整树 kill + 端口未空即拒绝启动。任何"源码有路由但 live 无路由"的现象先查此点。
