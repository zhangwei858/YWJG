# uaca-pre 复核状态台账（2026-10-22 复核阶段）

> 复核对象：`qa-tests/reports/audit-2026-10-22/uaca-pre.md` 全部 39 条缺陷。
> 复核方式：git 工作区 diff（services/uaca-pre 26 个 M + 未跟踪 V3/V4/audit_context.py/Home.vue）+ 当前代码阅读 + live 只读验证（8002 GET / MySQL SELECT）。未做任何写操作（POST/PUT/DELETE 判定一律标"静态"）。
> live 基线：`user_admin`（id=9002，org_id=1）经 8001 门户登录取 RS256 token；服务已运行新代码（`GET /roles/permissions` 200、422 新契约生效）。

## 汇总

- 已修✅(工作区) **26** / 部分修复 **6** / 未修 **5** / 未确认 **0** / 延后-产品 **1** / 延后-迁移 **1** / 延后-其他批 **0**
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
| UACA-005 | P1 | 软删除+唯一索引重建 500 | 未修❌ | 工作区无唯一索引调整、无 IntegrityError/1062 捕获（grep 零命中）；V1:217/70 未动，create 仍只查 is_deleted=0 → 同名重建仍 500（静态） |
| UACA-006 | P1 | 旧 access token 改密/登出后仍可用 | 已修✅ | `dependencies.py:101-113` 校验 `blacklist:{jti}`+`epoch` 世代；`login.py` logout 解析 Bearer 传 access_jti；`auth_service.py logout():255-269` 写黑名单；登录/refresh 载荷带 epoch。注：其他服务签发的 token 无 epoch 声明，仅黑名单兜底（≤30min 自然过期） |
| UACA-007 | P1 | 失败计数读改写非原子 | 已修✅ | `auth_service.py:102-118` 单条 UPDATE 原子自增 `login_fail_count+1` + `IF(@uaca_new_fail>=N,…)` 同句锁定，先写后读判定（静态，禁 POST 爆破测试） |
| UACA-008 | P1 | 密码策略形同虚设 | 已修✅ | `user_service.py:34-52` validate_password（≥8、3 类字符、禁空白/同名/同旧密），create/change/reset 三路径统一调用；`users.py` 入参 min_length 6→8；schema UserCreate 8 保持 |
| UACA-009 | P1 | 非法 perm_code 静默清空角色 | 已修✅ | `roles.py:198-232`：先取全量码集合，非法码 422 列出；INSERT 后校验行数不符即事务回滚。注：显式 PATCH `[]` 仍可清空（语义为主动清空），admin 亦可清空系统角色——并入 025 残留 |
| UACA-010 | P1 | sys_role_permission 零审计 | 已修✅ | V3:208-223 INSERT/DELETE 触发器已建：live `information_schema.triggers` 两条齐、`audit_log module='sys_role_permission'` 28 条（GRANT/REVOKE 含 role_id/perm_id） |
| UACA-011 | P1 | 自改 role_id 提权链 | 已修✅(有残留) | `user_service.py:300-303` 禁改自己角色；`roles.py:196-198` 非超管禁改 is_system 角色、:215-219 授权须 ⊆ 自身权限。残留：未按角色 level 限制跨账号提权（持 system:user:manage 者仍可把他人都升成 admin，静态） |
| UACA-012 | P1 | 密码过期只提示不拦截 | 已修✅ | `dependencies.py:44-60,137-139` 过期非豁免路径 403；`auth_service.py:308-310` /auth/me 计算 need_change_password（live GET /auth/me 字段存在）；改密/重置/建号写 `password_expired_at=+90d`。残留：前端未做强制跳改密页 |
| UACA-013 | P1 | 无权限用户 '/' ⇄ '/users' 无限重定向 | 已修✅ | `frontend/src/router/index.ts:9-22` '/' 不再 redirect，新增 public Home；未跟踪 `views/Home.vue`：找第一个可访问菜单跳转，全无权则停留 403 提示页；共享守卫 `packages/shared/src/router/index.ts:49-52` public 先放行 |
| UACA-014 | P1 | SSO postMessage 无 origin 校验+无安全头 | 部分修复 | 前端已修：`packages/shared/src/sso/index.ts` SHR-010 `isTrustedSsoMessage`（origin 白名单+source===opener/parent）。后端未修：main.py 无 CSP/X-Frame-Options 中间件，live `curl -D /health` 无安全响应头；nonce/state 一次性校验未做 |
| UACA-015 | P1 | PII 加密用仓库占位密钥 | 未修❌ | `env.conf:29` 仍为 `your_32_byte_aes_key_here!!!`；工作区仅加启动 CRITICAL 告警（`src/config.py`）+共享字节长度校验改良（SHR-014），dev 补零兜底仍在、无 key_version/轮换/重加密 |
| UACA-016 | P2 | sys_config 无种子无新增接口 | 延后-产品 | live：`GET /system/configs`→[]、`select count(*) from sys_config`→0；system.py/config_service 无 POST/DELETE（工作区未改）。配置项清单需产品口径后随迁移播种 |
| UACA-017 | P2 | 审计日期边界/user_id=0 过滤缺陷 | 已修✅ | uaca 本地实现 `services/audit_service.py`（fromisoformat 归一、end 含整天、user_id is not None）；共享侧 SHR-018 `< 次日`。live：10-01~10-22 total=449（原为 0）、user_id=0 total=187 全为 0、非法日期 422 字段化、AuditLogs.vue 加 value-format |
| UACA-018 | P2 | 审计 IP/UA/角色恒空 | 已修✅(A0 收尾) | 复核阶段依据（`main.py` 本地中间件 + `core/audit_context.py` 写 @app_ip/@app_user_agent/@app_role、live ip/ua 有值但 dict/config 路径 role 仍空）成立。**A0 收尾**：本地实现删除，改挂共享 `AuditContextMiddleware`；`set_user_context` 一条 SET 写满八项（未传 role 的 dict/config/user 写路径由 JWT `role` 声明自动补齐），登录用 `role=` 覆盖。live：`PUT :8004/:8003/departments/901`、`POST :8001/institutions` 等新审计行 `user_role=admin` 非空，`LOGIN/LOGIN_FAIL` 行五列全非空 |
| UACA-019 | P2 | 字典/配置操作人被强制记 system | 已修✅ | V3 sp_audit_log 优先消费会话变量（p_system 降为兜底语义）；live：10-22 后 dict_item 行 user_id=9002/user_admin（原 0/system） |
| UACA-020 | P2 | 登录审计归属错+每次 2 条全行 | 已修✅ | V3 trg_audit_sys_user_upd 心跳降噪（仅登录列变化不记）；`auth_service._audit_login` 精简 LOGIN/LOGIN_FAIL 行带 IP/UA。live：module='auth' LOGIN 23/LOGIN_FAIL 14 条，sys_user 无全行心跳新增 |
| UACA-021 | P2 | 422 原生 detail 数组破坏契约 | 已修✅ | `core/exceptions.py:78-94` 注册 RequestValidationError → {code:422,message,data.errors}。live：GET /users?role_id=abc 返回新契约。残留：共享前端 request 拦截器 detail 数组分支未清理（无害） |
| UACA-022 | P2 | 用户名可枚举（耗时侧信道+禁用文案） | 未修❌ | `auth_service.py:89-95` 不存在用户仍不做 dummy bcrypt（385ms vs ~1.4ms 差异仍在）；status 校验仍先于密码校验、"账户已被禁用"专属文案未合并（静态） |
| UACA-023 | P2 | 前端可编辑 dict_value 后端静默忽略 | 已修✅ | 契约补齐：`schemas/system_management.py:18-21` DictItemUpdate 增 dict_value；`dict_service.py:91-99` 更新+组内唯一冲突 409（live audit 见 qa1022v_dict v1→v2 UPDATE 记录，修复会话已验） |
| UACA-024 | P2 | 字典分组无法新建/空编码脏数据 | 部分修复 | `dict_code min_length=1` 已堵死空编码（schemas:10）；分组实体/`POST /dicts/groups` 仍未建，删组内最后一项整组消失的行为未变（静态）→ 剩余部分建议延后-产品（是否引入分组实体） |
| UACA-025 | P2 | 穿梭框只有已分配项/无新建角色/系统角色可清空 | 部分修复 | 全量清单接口+穿梭框改造已完成（见 004）；PATCH 增 is_system 保护（非超管禁改）。未做：角色新建/编辑/删除 UI（RoleList.vue 仅改权限弹窗）、超管仍可 PATCH 清空系统角色权限、admin 自举清空风险仍在 |
| UACA-026 | P2 | 科室 physician_count 恒 0 | 已修✅ | `sql/departments.py:24-31` 聚合子查询+org 过滤；live：GET /departments → 901:3、902:2、903:2（原全 0） |
| UACA-027 | P2 | 前端声明的科室接口后端全 404 | 未修❌ | departments.py 仍只有 tree/flat 两个 GET；live：/departments/summary、/departments/901/physicians → 404。前端未实现声明也未删 |
| UACA-028 | P2 | 新用户 org_id 恒 NULL/institution 空 | 部分修复 | create_user org 继承+显式校验+跨机构建号禁止（user_service.py:268-281）。live：/auth/me org_id=1 但 org_name=null——institution 表无 id=1 记录（现有 2 行均为 B3 测试残留），机构主数据属 cooperation 域（延后-其他批）|
| UACA-029 | P2 | 管理员可自降级/自禁用锁死系统 | 已修✅ | 禁自改状态（change_user_status 首行）、禁自改角色（同 011）、`_assert_not_last_admin` 降级/禁用/删除三路径保护最后一个启用 admin（静态，POST 禁用） |
| UACA-030 | P2 | 改密接口 IDOR | 已修✅ | `user_service.py change_password` 首行 `user_id != operator.user_id → 403 语义拒绝`（PermissionError_），管理员改他人走 reset-password（静态） |
| UACA-031 | P2 | 重置密码不解锁不清过期 | 已修✅ | reset/change UPDATE 均带 `login_fail_count=0, locked_until=NULL, password_expired_at=+90d`（user_service.py:400-410,428-438）（静态） |
| UACA-032 | P2 | dept_id 不校验且无法置空 | 已修✅ | `_validate_role_and_dept`（0/不存在均 422）+ `model_fields_set` 区分未传/显式 null，"dept_id":null 可清空（user_service.py:296-345）（静态） |
| UACA-033 | P2 | 手机号/邮箱无格式校验 | 已修✅ | `_validate_contact_info`：`^1[3-9]\d{9}$` + email 正则 + trim，create/update 均调用（user_service.py:55-66,257,299）（静态） |
| UACA-034 | P3 | 审计分区仓库漂移/无滚动策略 | 延后-迁移 | grep 全仓无 `ADD PARTITION`；live partitions 仍 p202608/09/12/202701/pmax（缺 p202610/11，人工漂移未收敛）；需运维迁移脚本按月滚动+归档告警 |
| UACA-035 | P3 | 深分页无上限 | 部分修复 | 审计查询 page>1000 → 422（live 验证）。users 列表 page 仍无上限（users.py:26 仅 ge=1）；keyset/COUNT 缓存未做 |
| UACA-036 | P3 | sys_role.is_deleted JOIN 口径不一 | 已修✅ | user_service（_fetch_user_row/list/count）、auth_service login(:79)/me(:282) JOIN 全部补 `r.is_deleted=0`，与 dependencies.py:123 口径一致 |
| UACA-037 | P3 | role_code 可空串 | 部分修复 | `roles.py:92-95` 拦截空串/纯空白并保留 `admin` 保留字；未按建议加 `min_length=2`+`^[a-z][a-z0-9_]*$`（单字符、大写、连字符码仍可建）（静态） |
| UACA-038 | P3 | status=2 与"禁用"文案混淆 | 已修✅ | `schemas/user.py:36` ge=0 le=1；`change_user_status` 显式拒绝 status=2（"锁定由系统自动管理"）；锁定只走 locked_until，重置即解锁 |
| UACA-039 | P3 | reset-password 用 query 传 user_id | 未修❌ | `api/v1/users.py:110-119` 仍 `POST /users/reset-password?user_id=`，路由签名未动；前端仍无改密/重置入口 |

## 待修清单（P1→P3；含修复归属）

- **UACA-005 【P1】** 软删除唯一索引冲突 500 —— 本单元代码+迁移：捕获 1062 转 409（create_user/dict）；索引方案（deleted_at 生成列或用户名加后缀）随 V5 迁移。
- **UACA-015 【P1】** 占位加密密钥 —— 部署配置/infra：注入随机 32B 密钥（禁入库）、非 prod 缺密钥拒绝启动、key_version 轮换+存量重加密。
- **UACA-022 【P2】** 登录枚举侧信道 —— 本单元代码：dummy bcrypt 恒时、禁用/锁定文案统一或后置。
- **UACA-027 【P2】** 科室接口缺口 —— 本单元代码或前端：补齐 summary/physicians/CRUD，或删前端未实现声明。
- **UACA-039 【P3】** reset-password 契约 —— 本单元代码：改 `/users/{user_id}/reset-password`（保兼容一版）。
- **UACA-014（后端部分）【P1】** —— 本单元 main.py：CSP `frame-ancestors` + X-Frame-Options（前端 origin 校验已完成）。
- **UACA-024/025（剩余）【P2】** —— 产品口径（字典分组实体是否引入）+ 本单元前端（角色新建/编辑/删除 UI）+ roles.py（is_system 禁清空）。
- **UACA-028（剩余）【P2】** —— 其他批（cooperation 域）：institution 主数据播种（id=1 缺失）；本单元无需再改。
- **UACA-035（剩余）【P3】** —— 本单元：users page 上限 / keyset 分页。
- **UACA-037（剩余）【P3】** —— 本单元：role_code pattern/min_length=2。
- **UACA-012/021（残留提示）** —— 前端共享包：need_change_password 强制跳改密；request 拦截器清理 detail 分支。
- **UACA-016 【P2】延后-产品**、**UACA-034 【P3】延后-迁移**：见上表。
- 小项：**UACA-018 残留**（已完成·A0）—— `core/audit_context.py` 与 14 处 `apply_audit_session` 调用整体删除（roles 3 / dict 3 / user 6 / config 1 / auth 1），请求上下文改由共享 `AuditContextMiddleware` 采集、`set_user_context` 一次写满八项会话变量（dict/config 等未传角色的写路径因此自动带上 `user_role`）；登录路径无 token，用 `set_user_context(..., role=row["role_code"])` 覆盖。

## 风险与遗留

1. **无 fix-log**：工作区改动 docstring 自称"2026-10-22 审计批次 B3"，但无逐条修复留痕/验证记录，本台账即首次补账；改动真伪只能靠代码+live 反推。
2. **测试数据未清理**（疑为修复会话自测残留）：`sys_user` 9009 `qa1022v_iso`(org_id=18)/9010 `qa1022v_pwd`、`sys_role` 5 `qa1022v_role`、`department` 904 `QA_A2`、`institution` 18「B3测试机构…」(乱码)、`dict_item` qa1022v_dict（v1→v2 痕迹）、audit_log 中 qa1022v/LOGIN 系列行。同名重建将触发 UACA-005 未修路径。
3. **审计会话变量复位缺口**（已闭·A0）：复核时 `ywjg_common/database.py` `_CTX_VARS` 只复位 @app_user_id/@app_user_name/@app_module，V3/audit_context 新增的 @app_ip/@app_user_agent/@app_role 未入清单——连接池复用会把上一次请求的 IP/UA/角色串写进后续审计行。A0 已把 `_CTX_VARS` 改为引用 `audit_context.AUDIT_CONTEXT_VARS`（8 项，与写入清单同源），并由单测 `test_transaction_reset_covers_every_context_var` 断言两者一致；实测裸写（不调 `set_user_context` 的第二条连接复用）审计行五列全 NULL。
4. **admin 无跨机构特权**：org 过滤对 is_admin 同样生效（list/get/update 均按本人 org），多机构统一运维暂不可行；需产品确认是否给超管显式跨机构开关。
5. **epoch 吊销链覆盖不全**：其他服务（8001 门户等）签发的 access token 无 epoch 声明，uaca 侧仅黑名单兜底；全链路吊销待 shared login_router/auth_service 批次统一（packages/shared-python 同批 M 文件中，未在复核范围展开）。
6. UACA-011/025 残留提权面：跨账号"升他人到 admin"未限 level；超管可 PATCH [] 清空系统角色权限。
7. 本单元大量证据为"静态"（禁写环境下无法真实 PUT/POST 复验）；下一修复批收尾时须按各条 curl 复跑并补 uaca-pre-fix.md。
