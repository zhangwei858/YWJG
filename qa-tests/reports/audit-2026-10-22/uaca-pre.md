# uaca-pre 审计报告

## 概览

- 发现总数：**39**　/　P0 **4**　/　P1 **11**　/　P2 **18**　/　P3 **6**
- 审计范围：`services/uaca-pre/backend/src/**`（26 个路由）、`frontend/src/**`（6 页面）、`backend/db/migration/*.sql`；同时核对 `packages/shared-python/ywjg_common`（DB 绑定/审计/安全）与 `packages/shared/src`（SPA 请求/SSO/路由守卫）中被本服务复用的代码。
- 验证方式：对 `http://127.0.0.1:8002/api/v1/uaca` 发真实请求（`user_admin / Admin@2026!` 的 RS256 JWT），并用 `pymysql` 直连 `public` 库核对落库；每次请求后检查 `.logs/dev/uaca-pre-backend.log`。除 P0-003/P1-005/P1-009 触发的 500/异常路径外，日志无未捕获 Traceback。
- 测试数据（`qa1022_*` 用户/角色/字典项）已通过 SQL 清理，`role_id=1` 的 6 条 `df:*` 权限已还原；`audit_log` 为追加表，保留审计痕迹。证据中的 9003/9005/9007/9008 等 id 为审计期临时账号（已清理），复现时先建同名测试账号取得新 id 即可。
- 说明：`sys_permission` 里只有 data-front 的 6 个 `df:*` 权限点，因此除 `role_code='admin'`（`is_admin` 硬编码旁路）外，**任何账号都无法通过权限点访问本服务 23 个鉴权路由**——这条（UACA-004）是其余多条缺陷无法被非 admin 触发的前提，评估影响时请一并考虑。

## 缺陷清单

### UACA-001 【P0】审计日志明文落库并向调用方返回 `password_hash` 与加密 PII
- 位置：`services/uaca-pre/backend/db/migration/V2__mysql_routines.sql:341-383`（`trg_audit_sys_user_ins/upd`，`JSON_OBJECT` 显式包含 `password_hash`、`phone_encrypted`、`id_card_encrypted`）；`services/uaca-pre/backend/src/api/v1/audit_logs.py:13-18` → `packages/shared-python/ywjg_common/auth/audit_service.py:60-87`
- 现象/触发条件：任意 `GET /audit-logs` 请求的 `before_data/after_data` 都带完整 bcrypt 哈希；登录、改密、重置、禁用、删除用户都会全量落盘。
- 根因：MySQL 触发器用 `JSON_OBJECT(...)` 复制整行，审计查询把 `before_data/after_data` 原样返回，没有字段级脱敏；`audit_service` 仅做只读查询，未屏蔽敏感列。
- 证据：
  ```bash
  T=$(curl -s -X POST http://127.0.0.1:8002/api/v1/uaca/auth/login -H 'Content-Type: application/json' \
      -d '{"username":"user_admin","password":"Admin@2026!"}' | jq -r .data.access_token)
  curl -s "http://127.0.0.1:8002/api/v1/uaca/audit-logs?page_size=1" -H "Authorization: Bearer $T" | jq '.data.items[0].after_data'
  # => {"id":9002,...,"password_hash":"$2b$12$HsHVnJxrZycV3i1PlYYqcORJj0oh/...","phone_encrypted":null,...}
  ```
  库内统计：`select count(*) from audit_log where after_data like '%password_hash%'` → **74 行**（含本次审计的登录/建号操作）。
- 修复建议：触发器/应用层对 `password_hash/phone_encrypted/id_card_encrypted` 做 `NULL` 或 `***` 脱敏；审计 API 输出白名单字段；对历史 74 行做一次性清洗（`UPDATE ... JSON_REMOVE`）。
- 置信度：高

### UACA-002 【P0】多机构隔离缺失：`org_id` 不参与任何查询/校验，A 机构管理员可查看、修改、禁用 B 机构用户
- 位置：`services/uaca-pre/backend/src/services/user_service.py:81-118`（`list_users` 无 org 条件）、`:121-137`（`get_user`）、`:183-228`（`update_user`）、`:285-313`（状态/删除）；`core/dependencies.py:65-93`（JWT 已带 `org_id` 但返回值只保留 `dept_id`，`CurrentUser` 无 `org_id`）
- 现象/触发条件：把某用户 `sys_user.org_id` 置为 2（模拟另一机构），仍被 `org_id=1` 的管理员列出、改名、禁用；所有写操作也没有机构归属校验。
- 根因：`sys_user`/`department` 有 `org_id` 列、JWT 有 `org_id` claim、登录也回填 `org_*`，但服务层完全没有把它作为查询条件或授权条件（`CurrentUser` 甚至不携带 `org_id`）。
- 证据：
  ```bash
  # 先建号再把 org_id 改为 2
  mysql> update sys_user set org_id=2 where username='qa1022_admin2';
  curl -s "http://127.0.0.1:8002/api/v1/uaca/users?keyword=qa1022_admin2" -H "Authorization: Bearer $T"
  # => 200，items[0].id=9007（org_id=2 的用户出现在 org_id=1 管理员的列表）
  curl -s -X PUT ".../users/9007" -H "Authorization: Bearer $T" -H 'Content-Type: application/json' \
       -d '{"real_name":"被跨机构修改"}'   # => 200
  curl -s -X PATCH ".../users/9007/status" -H "Authorization: Bearer $T" \
       -H 'Content-Type: application/json' -d '{"status":0}'   # => 200（B 机构账号被禁用）
  ```
- 修复建议：`CurrentUser` 增加 `org_id`；列表/详情/写操作统一追加 `AND org_id = :current_org`（admin 跨机构需显式特权）；`department` 查询同样按机构过滤。
- 置信度：高

### UACA-003 【P0】`update_user` 写入不存在的 `role_id`：更新已提交但接口返回 404，用户随即从列表/登录中"消失"
- 位置：`services/uaca-pre/backend/src/services/user_service.py:192-199`（role_id 直接拼入 UPDATE，无存在性校验）、`:219-228`（UPDATE 成功后调用 `get_user`，INNER JOIN 无行 → 抛 404）
- 现象/触发条件：`PUT /users/{id}` body `{"role_id":9999}` → 返回 404「用户不存在」，但库里 `role_id=9999` 已提交；随后 `GET /users/{id}`、登录、`GET /users?keyword=` 全部失败/为空，`total` 却仍计数 1。
- 根因：写入不做角色/科室存在性校验（`create_user` 校验、`update_user` 不校验），且 MySQL 无外键；同时把「JOIN 不到角色」误映射成 404，掩盖了"已写入脏数据"。
- 证据：
  ```bash
  curl -s -X PUT ".../users/9003" -H "Authorization: Bearer $T" -H 'Content-Type: application/json' -d '{"role_id":9999}'
  # => 404 {"code":404,"message":"用户不存在"}   ← 实际已 UPDATE 生效
  mysql> select id,role_id,is_deleted from sys_user where id=9003;  -- role_id=9999,is_deleted=0
  curl -s "http://127.0.0.1:8002/api/v1/uaca/users?keyword=qa1022_user1" -H "Authorization: Bearer $T"
  # => 200 {"items":[],"total":1}     ← total 与 items 不一致
  curl -s -X POST ".../auth/login" -d '{"username":"qa1022_user1","password":"Test@12345"}'
  # => 401 用户名或密码错误（用户被"锁死"，且管理端无法再编辑该用户）
  ```
- 修复建议：`update_user` 先校验 `role_id/dept_id` 存在（与 create 一致）；UPDATE 与读回放在同一事务，读不到时回滚而不是 404；补外键或统一 409/422 语义。
- 置信度：高

### UACA-004 【P0】`system:*` 权限点全部未种子化，RBAC 对非 admin 完全失效且无法通过界面补授
- 位置：`services/uaca-pre/backend/db/migration/V1__mysql_baseline.sql:222-225`（仅插入 6 个 `df:*`）；`backend/src/api/v1/{users,roles,dicts,system,audit_logs,departments}.py` 中的 `require_permission("system:user:manage" / "system:role:manage" / "system:dict:read|write" / "system:config:read|write" / "system:audit:read" / "system:department:read" / "system:user:password")`；`frontend/src/views/RoleList.vue:76-80`
- 现象/触发条件：`sys_permission` 只有 `df:connection:write … df:monitor:read`。任何非 `role_code='admin'` 的账号调用本服务全部管理接口都 403；角色权限弹窗的「可分配权限」只取该角色**已分配**权限，`system:*` 既不在库里也不会出现在穿梭框，无法补授。
- 根因：uaca-pre 的权限字典没有随迁移初始化；`require_permission` 只做集合包含；前端权限穿梭框的数据源用 `detail.permissions`（已分配）而不是全量权限清单（后端也没有 `GET /permissions`）。
- 证据：
  ```bash
  mysql> select perm_code from sys_permission;   -- 6 行，全部 df:*
  # 建一个 data_admin 账号并登录后：
  curl -s ".../users" -H "Authorization: Bearer <data_admin_token>"
  # => 403 {"code":403,"message":"缺少权限: system:user:manage"}
  curl -s ".../roles/1" -H "Authorization: Bearer $T"   # 该角色权限只有 df:*
  ```
  实测把二级管理员自降为 `data_admin` 后，`GET /users` 立即 403（见 UACA-028 证据），而系统里没有任何角色能拿到 `system:*`。
- 修复建议：迁移中补齐 `system:*` 权限点并绑定到 admin/运维角色；新增 `GET /permissions` 全量清单；穿梭框改用全量权限（已分配做右侧默认值）。当前状态意味着 uaca-pre 实质是"单 admin 系统"。
- 置信度：高

### UACA-005 【P1】软删除 + 唯一索引冲突：同名用户/同字典值重建返回 500（无错误映射）
- 位置：`services/uaca-pre/backend/src/services/user_service.py:142-147`（只查 `is_deleted=0`）与 `db/migration/V1__mysql_baseline.sql:217`（`uk_sys_user_username_active(username)` 未含 `is_deleted`）；`services/dict_service.py:56-61` 与 `V1:70`（`UNIQUE(dict_code,dict_value)`）；`services/user_service.py:167-178`（INSERT 未捕获 IntegrityError）
- 现象/触发条件：删除用户后立刻用相同用户名重建 → 应用层查重通过 → INSERT 撞唯一键 → 全局异常处理器返回 500「服务器内部错误」；字典项删除后重建同 `(dict_code,dict_value)` 同样 500。角色因无删除接口暂不可达，但索引结构相同。
- 根因：软删除模型与"活跃唯一"约束不匹配（唯一索引不含 `is_deleted` 或删除时间戳），且应用层把 DB 唯一冲突当未知异常。
- 证据：
  ```bash
  curl -s -X DELETE ".../users/9003" -H "Authorization: Bearer $T"        # 200
  curl -s -X POST ".../users" -H "Authorization: Bearer $T" -H 'Content-Type: application/json' \
       -d '{"username":"qa1022_user1","real_name":"重建","role_id":1,"password":"Test@12345"}'
  # => 500 {"code":500,"message":"服务器内部错误","data":null}
  # 日志：pymysql.err.IntegrityError: (1062, "Duplicate entry 'qa1022_user1' for key 'sys_user.uk_sys_user_username_active'")
  # 字典：
  curl -s -X DELETE ".../dicts/1" ...; curl -s -X POST ".../dicts" -d '{"dict_code":"qa1022_dict","dict_value":"v1",...}'  # => 500
  ```
- 修复建议：唯一索引改为 `(username, is_deleted)` 不可行（重复删除仍冲突）→ 采用 `deleted_at` 生成列/`username` 加删除后缀，或改用 `(username, COALESCE(deleted_at,0))`；应用层捕获 1062 返回 409；字典同法。
- 置信度：高

### UACA-006 【P1】令牌吊销不彻底：改密/重置/登出后旧 access token 仍可继续调用（无 jti 黑名单校验）
- 位置：`backend/src/core/dependencies.py:47-93`（只校验签名/类型/用户状态，从不查 `blacklist:{jti}` 或 refresh 世代）；`services/auth_service.py:226-228`（登出把 access jti 写黑名单，但没有任何地方读）；`services/user_service.py:17-23,258-259,279-280`（改密只 bump refresh epoch）
- 现象/触发条件：用户改密、管理员重置密码、用户点"退出登录"之后，旧的 access token 在剩余有效期（30 分钟）内仍能访问所有接口（`/auth/me`、用户列表等）。
- 根因：吊销只作用于 refresh token（`rt-epoch`），access token 校验链路没有黑名单/世代校验；`logout` 的 `access_jti` 参数也从未被路由传入（`api/v1/login.py:26-30` 只传 refresh_token）。
- 证据：
  ```bash
  # 用旧 access token 在改密后调用
  curl -s -X PUT ".../users/9005/password" -H "Authorization: Bearer $T" \
       -d '{"old_password":"123456","new_password":"New@12345"}'   # 200
  curl -s ".../auth/me" -H "Authorization: Bearer <被改密用户的旧 access token>"   # => 200
  # 登出后
  curl -s -X POST ".../auth/logout" -d '{"refresh_token":"..."}'                     # 200
  curl -s ".../auth/me" -H "Authorization: Bearer <同用户登出前 access token>"       # => 200
  ```
- 修复建议：`current_user` 校验 Redis `blacklist:{jti}` 与 `rt-epoch`（access 载荷加 epoch）；logout 路由把当前 access jti 一起吊销；或把 access 有效期降到 5 分钟并强制刷新。
- 置信度：高

### UACA-007 【P1】登录失败计数"读-改-写"非原子，并发请求可绕过锁定（6 并发只记 2 次）
- 位置：`backend/src/services/auth_service.py:64-90`（先 `fetchrow` 取 `login_fail_count`，再 `UPDATE ... SET login_fail_count = $2`，无 `SELECT ... FOR UPDATE`/原子自增）
- 现象/触发条件：同一账号并发提交错误密码（6 个线程/连接），数据库最终 `login_fail_count=2`，未触发 5 次锁定；随后正确密码可正常登录，锁定形同虚设，可用于在线暴力破解。
- 根因：失败计数在应用层计算，多个请求读到相同旧值，后写覆盖先写；`UPDATE` 未使用 `login_fail_count = login_fail_count + 1`。
- 证据：
  ```bash
  # 6 路并发错误密码
  python - <<'PY'
  import concurrent.futures as cf, httpx
  def bad(i): return httpx.post("http://127.0.0.1:8002/api/v1/uaca/auth/login",
      json={"username":"qa1022_pwd2","password":f"wrong{i}"}).status_code
  with cf.ThreadPoolExecutor(6) as ex: print(list(ex.map(bad,range(6))))
  PY
  # => [401,401,401,401,401,401]
  mysql> select login_fail_count,locked_until from sys_user where username='qa1022_pwd2';
  # => 2, NULL            ← 应为 5 且已锁定
  # 之后正确密码登录仍 200
  ```
- 修复建议：改为原子 `UPDATE sys_user SET login_fail_count=login_fail_count+1 WHERE id=?` 后再读判定；或用 `SELECT ... FOR UPDATE` 包住整个校验；锁定判定与自增放入同一事务。
- 置信度：高

### UACA-008 【P1】密码策略形同虚设：6 位纯数字、6 个空格、与旧密码相同均可通过；创建/重置策略不一致
- 位置：`backend/src/services/user_service.py:246-247`（改密仅 `len<6`）、`:265-266`（重置仅 `len<6`）；`backend/src/api/v1/users.py:80-89`（`min_length=6`）；`backend/src/schemas/user.py:20-22`（创建时 `min_length=8`）
- 现象/触发条件：管理员重置任意用户密码为 `123456` 或 6 个空格 → 200 且能登录；用户把密码改成与旧密码完全相同 → 200；没有任何复杂度/字典/历史校验。前端新建用户提示"至少 8 位"，与重置/改密的 6 位互相矛盾。
- 根因：密码策略写死在两处且只校验长度，没有统一策略函数；最小长度 6 与创建接口 8 不一致；未做 trim/同值校验。
- 证据：
  ```bash
  curl -s -X POST ".../users/reset-password?user_id=9005" -H "Authorization: Bearer $T" \
       -d '{"new_password":"123456"}'                 # 200 密码已重置
  curl -s -X POST ".../auth/login" -d '{"username":"qa1022_pwd1","password":"123456"}'   # 200 登录成功
  curl -s -X POST ".../users/reset-password?user_id=9008" -d '{"new_password":"      "}' # 200
  curl -s -X POST ".../auth/login" -d '{"username":"qa1022_edge1","password":"      "}'  # 200
  curl -s -X PUT ".../users/9005/password" -d '{"old_password":"New@12345","new_password":"New@12345"}' # 200
  ```
- 修复建议：抽 `validate_password(policy)`：长度≥8、大小写/数字/符号至少 3 类、禁止与用户名/旧密码相同、禁止全空白；创建/重置/改密统一调用；必要时接入弱口令字典。
- 置信度：高

### UACA-009 【P1】`PATCH /roles/{id}/permissions` 对非法 `perm_code` 静默成功并把该角色权限清空（数据丢失）
- 位置：`backend/src/api/v1/roles.py:150-174`（先 `DELETE FROM sys_role_permission`，再 `INSERT ... SELECT ... WHERE JSON_CONTAINS(...)`；不存在的 code 匹配 0 行，事务照常提交）
- 现象/触发条件：提交任意拼错/失效的权限码（如 `system:user:manage_nonexistent`），接口返回 200「权限已更新」，该角色原有权限全部消失。
- 根因：权限码不做存在性校验，`INSERT ... SELECT` 的 0 行不视为失败；也没有"至少保留一项/仅允许缩减自身权限"的约束。
- 证据：
  ```bash
  curl -s -X PATCH ".../roles/4/permissions" -H "Authorization: Bearer $T" \
       -H 'Content-Type: application/json' -d '["system:user:manage_nonexistent"]'
  # => 200 {"code":200,"message":"权限已更新"}
  curl -s ".../roles/4" -H "Authorization: Bearer $T"   # => permissions: []
  # 对照：先分配 df:monitor:read 再重复上一步，同样被清空
  ```
- 修复建议：先 `SELECT COUNT(*) FROM sys_permission WHERE perm_code IN (...)`，数量不符返回 422 并列出非法码；DELETE 与 INSERT 之间校验影响行数；对 `is_system=1` 角色禁止缩减（见 UACA-025）。
- 置信度：高

### UACA-010 【P1】角色权限变更零审计：`sys_role_permission` 没有触发器，提权/降权不可追溯
- 位置：`backend/src/api/v1/roles.py:162-173`（写 `sys_role_permission` 前仅设置 `@app_module`）；`db/migration/V2__mysql_routines.sql`（触发器仅覆盖 `dict_item/sys_config/sys_role/sys_user`，无 `sys_role_permission`）
- 现象/触发条件：任意次 `PATCH /roles/{id}/permissions` 后，`audit_log` 中 `module='sys_role_permission'` 记录数为 0；而同期 `sys_role`/`sys_user` 变更都有记录。
- 根因：迁移只给主表建了审计触发器，关联表（权限映射）遗漏；`set_user_context` 设置了上下文但没有任何触发器消费它。
- 证据：
  ```bash
  mysql> select count(*) from audit_log where module='sys_role_permission';   -- 0
  mysql> select module,action,count(*) from audit_log group by module,action;
  # sys_role/CREATE、sys_user/UPDATE… 有；sys_role_permission 完全缺席
  # 本次审计期间对 role 1/2/4 做了多次权限整体替换，库中无对应记录
  ```
- 修复建议：为 `sys_role_permission` 建 INSERT/DELETE 审计触发器（记录 role_id、perm_id、操作人），或在 service 层显式调用 `sp_audit_log`；这是等保/审计的必查项。
- 置信度：高

### UACA-011 【P1】提权链：用户可修改自己的 `role_id`，权限分配也不校验"授予者是否拥有该权限"
- 位置：`backend/src/services/user_service.py:183-199`（任何 `system:user:manage` 持有者可改任意用户（含自己）的 `role_id`，无自我/等级校验）；`backend/src/api/v1/roles.py:150-174`（可把任意 `perm_code` 授给任意角色，包括调用者不具备的 `df:*`）
- 现象/触发条件：持有 `system:user:manage` 的账号 `PUT /users/{自己}` `{"role_id":2}` 即成为 `role_code='admin'`，`is_admin` 旁路拿到全部权限；持有 `system:role:manage` 的账号可给自己的角色追加任意权限（含其他服务的 `df:*`）。
- 根因：RBAC 只校验"有没有这个权限点"，不校验"目标角色/权限是否高于自己"；`is_admin` 由可写的 `role_id` 间接决定，形成自举。
- 证据：
  ```bash
  # 实测（admin 身份）可把任意账号改为任意 role_id，包括 admin：
  curl -s -X PUT ".../users/9007" -H "Authorization: Bearer $A2" -d '{"role_id":1}'   # 自降成功，随即 /users 403
  curl -s -X PUT ".../users/9007" -H "Authorization: Bearer $T"  -d '{"role_id":2}'   # 又升回 admin
  # 为自定义角色 4 授予 df:monitor:read（调用者并非该权限的授予方）：
  curl -s -X PATCH ".../roles/4/permissions" -H "Authorization: Bearer $T" -d '["df:monitor:read"]'  # 200
  ```
  当前因 UACA-004，非 admin 拿不到这些权限点，链路暂未打通；补齐权限点后即为可直接利用的垂直提权。
- 修复建议：禁止修改自己的 `role_id/status`；按角色 `level` 限制可操作对象；授权时校验被授权限 ⊆ 调用者权限，且系统角色（`is_system=1`）只允许超管维护。
- 置信度：高（自改 role_id 已实测；提权链为静态推导，中）

### UACA-012 【P1】密码过期只提示不拦截：过期仍可全量调用；`/auth/me` 的 `need_change_password` 恒 false；改密/重置不清过期时间
- 位置：`backend/src/services/auth_service.py:140-144`（只在登录响应里算 `need_change_password`）、`:231-267`（`get_current_user_info` 完全不算该字段）；`backend/src/services/user_service.py:235-282`（改密/重置的 UPDATE 不含 `password_expired_at`）；`db/migration/V1__mysql_baseline.sql:147`（`password_expired_at` 无任何写入点）
- 现象/触发条件：把 `password_expired_at` 置为过去时间后，登录仍成功、业务接口全部可用；登录响应 `need_change_password=true`，但同一 token 调 `/auth/me` 返回 `false`；改密/管理员重置后过期时间原样保留（永久"已过期"）。仓库中也没有任何代码写入该列（创建/重置都不设），密码实际永不过期。
- 根因：过期检查只在登录响应构造时算一次，既不做登录后拦截，也没有统一的"强制改密"依赖；`/auth/me` 漏算；改密路径未清空过期标记。
- 证据：
  ```bash
  mysql> update sys_user set password_expired_at='2026-01-01 00:00:00' where id=9005;
  curl -s -X POST ".../auth/login" -d '{"username":"qa1022_pwd1","password":"abcdef"}'
  # => 200，data.user.need_change_password=true
  curl -s ".../auth/me" -H "Authorization: Bearer <该 token>"
  # => 200，need_change_password=false；且后续 /users 等业务调用均 200
  mysql> select password_expired_at from sys_user where id=9005;   # 重置密码后仍是 2026-01-01
  ```
- 修复建议：在 `get_current_user` 增加过期校验（除 `/auth/me`、改密接口外一律 403 并返回错误码）；`/auth/me` 复用同一计算；改密/重置时 `password_expired_at = DATE_ADD(NOW(), INTERVAL 90 DAY)`；前端按 `need_change_password` 强制跳改密页。
- 置信度：高

### UACA-013 【P1】前端路由守卫对无权限用户重定向到 `/`，而 `/` 又 redirect 到 `/users` → 无限重定向（子应用白屏）
- 位置：`frontend/src/router/index.ts:9-12`（`path:'/'` → `redirect:'/users'`）、`:13-18`（`/users` 需要 `system:user:manage`）；`packages/shared/src/router/index.ts:96-98`（`if (!checkPerm) next({ path: '/' })`）
- 现象/触发条件：SSO 打开 uaca-pre 的非 admin 账号（如 `data_admin`）。`hasPerm` 对非 admin 只查 `permissions` 数组，而库里没有 `system:*`（UACA-004），任何页面都判无权限 → 守卫跳 `/` → `/` 重定向 `/users` → 再次判无权限 → 循环，Vue Router 抛 "Detected an infinite redirection"，内容区空白。
- 根因：权限失败的兜底目标 `/` 本身受同一权限体系约束，没有"403 页面/可访问首页"作为终点；`hasPerm` 没有为"无任何权限"提供降级。
- 证据（静态调用链，确定性）：
  ```
  /users  meta.perm=system:user:manage
  checkPerm=false → next({path:'/'})
  '/' → redirect '/users' → beforeEach → checkPerm=false → next({path:'/'}) → …
  ```
  实测该账号的 `/auth/me` 返回 `permissions` 仅 6 个 `df:*`（无 `system:*`），即必然进入该分支；后端对 `/users` 返回 403 与前端判断一致。
- 修复建议：无权限时跳转到独立的 403 页（`meta.public=true`）或"无权限提示"组件，禁止跳回受守卫保护的 `/`；守卫里对 `to.path==='/'` 直接放行到第一个可访问路由。
- 置信度：高

### UACA-014 【P1】SSO `postMessage` 接收 token 未校验 `event.origin`/`event.source`，且全站无 CSP/X-Frame-Options → token 注入/会话固定
- 位置：`packages/shared/src/sso/index.ts:59-70`（`window.addEventListener('message', …)` 只判断 `event.data.type==='SSO_AUTH'` 就把 `token/refresh_token` 写入 `localStorage`）；`services/uaca-pre/backend/src/main.py:58-85` 无安全响应头中间件
- 现象/触发条件：任意能拿到本应用 `WindowProxy` 的页面（`window.open` 打开的子窗口，或用 iframe 嵌入——响应头无 `X-Frame-Options`/`frame-ancestors`）都可以 `postMessage({type:'SSO_AUTH',token:<攻击者 token>})`，把受害者会话替换为攻击者身份（会话固定），或注入窃取来的 token 完成登录。
- 根因：消息来源未做 origin 白名单校验，也未校验 `event.source` 是否为门户窗口；token 直接落 `localStorage`，无一次性 nonce。
- 证据：
  ```js
  // 当前实现（sso/index.ts:59-63）
  window.addEventListener('message', (event) => {
    if (event.data && event.data.type === 'SSO_AUTH') {   // ← 无 event.origin 校验
      const { token, refresh_token } = event.data
      if (token) localStorage.setItem('access_token', token)
  ```
  ```bash
  curl -s -D - -o /dev/null http://127.0.0.1:8002/health | grep -i "x-frame\|content-security"   # 无输出
  curl -s -D - -o /dev/null http://localhost:3002/ | grep -i "x-frame\|content-security"          # 无输出
  ```
- 修复建议：校验 `event.origin` ∈ 门户 origin 白名单且 `event.source === window.opener`；加一次性 `state`/nonce；后端/网关补 `Content-Security-Policy: frame-ancestors 'self'` 与 `X-Frame-Options: DENY`。
- 置信度：高（共享包，影响 6 个前端）

### UACA-015 【P1】PII 加密使用仓库内占位密钥（28 字节补零成 32），手机号/身份证加密形同虚设
- 位置：`env.conf:29`（`ENCRYPTION_KEY=your_32_byte_aes_key_here!!!`，28 字节）；`packages/shared-python/ywjg_common/config.py:83-96`（不足 32 位时 `ljust(32,'0')` 并仅 `CRITICAL` 告警）
- 现象/触发条件：开发/测试环境实际使用的 AES-256 密钥是 `your_32_byte_aes_key_here!!!0000`——任何拿到仓库的人都能解密 `sys_user.phone_encrypted/id_card_encrypted`；生产若沿用同一 env 会因 `app_env!=production` 静默降级。
- 根因：密钥以占位值提交进 `env.conf`，兜底策略是"补零"而非启动失败（仅 production 才 raise）；无密钥版本/轮换机制。
- 证据：
  ```bash
  grep CRITICAL .logs/dev/uaca-pre-backend.log | head -1
  # => ENCRYPTION_KEY missing/too short: using insecure padded key (dev-only fallback)…
  python -c "k='your_32_byte_aes_key_here!!!'; print(len(k), k.ljust(32,'0')[:32])"
  # => 28 your_32_byte_aes_key_here!!!0000
  ```
- 修复建议：生成随机 32 字节密钥经环境/密钥管理注入，禁止入库；非 production 也应在密钥缺失时拒绝启动或使用明确标记的测试密钥；增加 `key_version` 列支持轮换，并重加密历史数据。
- 置信度：高

### UACA-016 【P2】`sys_config` 无任何种子数据且没有新增接口：系统配置页永远为空，任何更新都 404
- 位置：`backend/db/migration/V1__mysql_baseline.sql:74-86`（建表但无 INSERT）；`backend/src/api/v1/system.py:22-39`（只有 list/update）；`backend/src/services/config_service.py:51-58`（不存在即 404）；`frontend/src/views/SystemConfig.vue:89-96`
- 现象/触发条件：`GET /system/configs` 恒返回 `[]`；页面上无"新增配置"入口；对任意 key 调 `PUT /system/configs/{key}` 均 404，因此配置管理功能整体不可用。
- 根因：迁移缺少配置种子；API 只提供读+改，没有建/删，页面也没有创建表单。
- 证据：
  ```bash
  curl -s ".../system/configs" -H "Authorization: Bearer $T"    # => {"data":[]}
  curl -s -X PUT ".../system/configs/not_exist_key" -H "Authorization: Bearer $T" \
       -d '{"config_value":"x"}'                                # => 404 配置项不存在
  mysql> select count(*) from sys_config;                       # => 0
  ```
- 修复建议：补 `sys_config` 种子（如密码策略、会话、通知开关）并在迁移中初始化；提供 `POST/DELETE` 或管理端初始化脚本；前端空态提示"暂无配置"。
- 置信度：高

### UACA-017 【P2】审计查询日期/用户过滤缺陷：`end_date` 只到当天 00:00（丢当天数据）；`user_id=0` 过滤被忽略
- 位置：`packages/shared-python/ywjg_common/auth/audit_service.py:39-50`（原始字符串直接比较）、`:47-50`（`created_at <= ${end_date}`）、`:39-40`（`if user_id:` 对 0 为假）
- 现象/触发条件：前端传 `start_date=2026-10-01&end_date=2026-10-22`（el-date-picker 未设 `value-format`，实际还可能传 ISO 串）时，`created_at <= '2026-10-22'` 等价于 `<= 00:00:00`，当天全部记录丢失；传 ISO 串时 MySQL 只报 `Warning: Incorrect datetime value`，条件被静默弱化；`user_id=0` 查"系统操作"返回全部数据。
- 根因：日期参数不做解析/归一（未转 `date` 或补 `23:59:59.999`），直接交给 SQL 字符串比较；`user_id` 用真值判断而非 `is not None`。
- 证据：
  ```bash
  curl -s ".../audit-logs?start_date=2026-10-01&end_date=2026-10-22" -H "Authorization: Bearer $T"
  # => {"items":[],"total":0}   ← 当天有 100+ 条记录
  curl -s ".../audit-logs?start_date=2026-10-01T00:00:00.000Z&end_date=2026-10-22T23:59:59.000Z" ...
  # => 200 但日志：Warning: Incorrect datetime value: '2026-10-01T00:00:00.000Z' for column 'created_at'
  curl -s ".../audit-logs?user_id=0&page_size=1" ...   # => 返回 user_id=9008 的记录（过滤失效）
  ```
- 修复建议：后端用 `datetime.date.fromisoformat` 解析并校验，`end_date` 转 `次日 00:00` 用 `<`；前端 date-picker 加 `value-format="YYYY-MM-DD"`；`user_id` 判定改 `is not None`。
- 置信度：高

### UACA-018 【P2】审计日志 IP、User-Agent、角色三列恒为空：写入端从未采集请求上下文
- 位置：`db/migration/V2__mysql_routines.sql:173-203`（`sp_audit_log` 的 INSERT 未写 `request_ip/user_agent/user_role`，硬编码 `NULL`）；`backend/src/services/audit_service.py`（无请求上下文注入）；`frontend/src/views/AuditLogs.vue:45,57-58`（展示该三列）
- 现象/触发条件：所有审计记录 `ip_address=""`、`user_agent=""`、`user_role=""`，页面"IP/浏览器/角色"三列永远空白；安全事件无法定位来源。
- 根因：审计上下文只传了 `@app_user_id/@app_user_name/@app_module`，没有 `@app_ip/@app_ua/@app_role`；服务层也没有把 `Request` 信息传给触发器/写入过程。
- 证据：
  ```bash
  curl -s ".../audit-logs?page_size=3" -H "Authorization: Bearer $T" | jq '.data.items[] | {ip_address,user_agent,user_role}'
  # => {"ip_address":"","user_agent":"","user_role":""} ×3
  mysql> select count(*) from audit_log where request_ip is not null;   -- 0
  ```
- 修复建议：中间件/依赖把客户端 IP、UA、角色写入会话变量，`sp_audit_log` 读取并落库；`user_role` 由 `@app_role` 填充；代理场景取 `X-Forwarded-For` 首段。
- 置信度：高

### UACA-019 【P2】字典/配置变更审计的操作人被强制记为 `system`（触发器 `p_system=1` 覆盖上下文）
- 位置：`db/migration/V2__mysql_routines.sql:183-184`（`p_system=1` 时 `v_uid=0, v_uname='system'`）、`:208-215 / 232-242`（dict 触发器传 `1`）、`:252-258 / 274-283`（sys_config 传 `1`）；对照 `backend/src/services/dict_service.py:63-72`（已 `set_user_context`）
- 现象/触发条件：任何字典项、系统配置的增删改，审计记录都是 `user_id=0, user_name='system'`，尽管 service 已设置真实操作人；同表的用户/角色变更则能记录真实用户。
- 根因：触发器把最后一个参数固定为 1（系统操作），而 `sp_audit_log` 在该分支无条件丢弃 `@app_user_id/@app_user_name`；与 service 层的 `set_user_context` 设计冲突。
- 证据：
  ```bash
  mysql> select module,user_id,user_name,count(*) from audit_log
         where module in ('dict_item','sys_config') group by 1,2,3;
  # => dict_item | 0 | system | 7     （本次审计期间 7 次字典变更，全部丢操作人）
  curl -s ".../audit-logs?module=dict_item" -H "Authorization: Bearer $T" | jq '.data.items[0] | {user_id,user_name}'
  # => {"user_id":0,"user_name":"system"}
  ```
- 修复建议：字典/配置触发器改为传 1 时仅用于"确无会话"的兜底（`p_system` 语义改为 `fallback_system`，优先取 `@app_user_id`）；或在触发器内直接判断上下文是否存在。
- 置信度：高

### UACA-020 【P2】失败登录与成功登录的审计归属错误，且每次登录写 2 条全行记录（日志膨胀 2×/次）
- 位置：`backend/src/services/auth_service.py:70-90`（失败计数 `db.execute` 未设 user context）、`:93-102`（成功登录只更新 `last_login_at/login_fail_count`，却触发 `trg_audit_sys_user_upd` 全行 JSON）；`V2__mysql_routines.sql:371-383`
- 现象/触发条件：所有失败登录记为 `user_id=0/system`（无法识别爆破来源账号），成功登录也被记为一条 `module=sys_user, action=UPDATE` 的全行审计（含 `password_hash`，见 UACA-001），每次登录净增 2 条大 JSON。
- 根因：失败路径没有会话上下文且未把 `username` 传给审计；`sys_user` 的登录时间/计数更新与业务字段更新共用同一个 AFTER UPDATE 触发器，无法区分"登录心跳"与"资料变更"。
- 证据：
  ```bash
  mysql> select module,action,user_id,user_name,count(*) from audit_log
         where target_id='9002' group by 1,2,3,4;
  # => sys_user | UPDATE | 0    | system     | 32  ← 失败登录
  #    auth     | UPDATE | 9002 | user_admin | 28  ← 成功登录也被记
  mysql> select count(*) from audit_log where module='auth';   -- 33（仅本次审计期间）
  ```
- 修复建议：失败登录用独立审计调用（带尝试的用户名、IP，不写全行）；`trg_audit_sys_user_upd` 排除仅 `last_login_at/login_fail_count/locked_until` 变化的更新（比较其余列）；登录成功不写业务审计表或写精简登录日志。
- 置信度：高

### UACA-021 【P2】422 校验错误返回 FastAPI 原生 `detail` 数组，与业务错误 `{code,message,data}` 契约不一致 → 前端提示 `[object Object]`
- 位置：`backend/src/core/exceptions.py:72-79`（只注册 `AppException`/`Exception`，未注册 `RequestValidationError`）；`packages/shared/src/request/index.ts:99`（`const msg = data?.message || data?.detail || '请求失败'`，`detail` 是数组）
- 现象/触发条件：任何 Pydantic 校验失败（缺字段、长度/枚举越界、路径参数非整数）都返回 `{"detail":[{...}]}`，没有 `code/message`；前端拿数组拼错误提示，`new Error(msg)` 的 `message` 变成 `[object Object]`，用户看不到具体原因。
- 根因：未统一校验异常处理器；共享拦截器未处理 `detail` 数组。
- 证据：
  ```bash
  curl -s -X POST ".../users" -H "Authorization: Bearer $T" -H 'Content-Type: application/json' -d '{}'
  # => 422 {"detail":[{"type":"missing","loc":["body","username"],...}]}    ← 无 code/message
  curl -s -X POST ".../users" -d '{"username":"ab"}' ...
  # => 422 detail: string_too_short / missing ...
  # 前端：data.message 不存在 → 走 data.detail（数组）→ ElMessage.error(array)
  ```
- 修复建议：注册 `RequestValidationError` 处理器，转成 `{code:422,message:"参数校验失败",data:{errors:[{field,msg}]}}`；前端把 `detail` 数组格式化为字段级文案。
- 置信度：高

### UACA-022 【P2】用户名可枚举：登录耗时侧信道 385ms vs 1.4ms，且禁用账号返回专属提示
- 位置：`backend/src/services/auth_service.py:39-53`（不存在直接返回，不执行 bcrypt）、`:55-61`（`账户已被禁用，请联系管理员` 与"用户名或密码错误"区分）、`:66-67`（锁定提示含时间）
- 现象/触发条件：以错误密码探测，存在用户 ~385ms（bcrypt cost 12），不存在用户 ~1.4ms，可批量判断用户名有效性；已禁用账号返回不同文案，直接确认账号存在。
- 根因：统一文案只统一了"不存在/密码错"，未做恒时比较（dummy hash）；禁用状态在密码校验前暴露。
- 证据：
  ```bash
  # 3 次平均
  login timing user_admin:      [384.8, 385.0, 386.4] ms
  login timing no_such_user_xyz:[1.7, 1.4, 1.4] ms
  curl -s -X POST ".../auth/login" -d '{"username":"qa1022_pwd2","password":"x"}'
  # 禁用账号 => {"code":401,"message":"账户已被禁用，请联系管理员"}
  ```
- 修复建议：用户不存在时也执行一次固定 dummy bcrypt；禁用/锁定校验移到密码校验通过之后（或统一文案）；锁定提示只给"稍后再试"。
- 置信度：高

### UACA-023 【P2】前端字典"字典值"可编辑，但后端 `DictItemUpdate` 无该字段 → 保存 200 且值不变（静默无效）
- 位置：`backend/src/schemas/system_management.py:18-23`（无 `dict_value`）；`backend/src/services/dict_service.py:91-104`（UPDATE 不含 dict_value）；`frontend/src/views/DictManagement.vue:61-63`（编辑态仍渲染"字典值"输入框）、`:175-177`（提交整个 form）
- 现象/触发条件：编辑字典项时把"字典值"从 v1 改成 v2，点确定提示"更新成功"，刷新后仍是 v1；用户以为改了，实际未落库。
- 根因：前后端字段契约不一致；Pydantic 默认忽略未声明字段（不报 422），update SQL 也没有该列。
- 证据：
  ```bash
  curl -s -X PUT ".../dicts/4" -H "Authorization: Bearer $T" \
       -H 'Content-Type: application/json' -d '{"dict_value":"v2","dict_label":"L2"}'
  # => 200 {"message":"字典项更新成功"}
  curl -s ".../dicts/qa1022_dict2" -H "Authorization: Bearer $T"
  # => dict_value 仍为 "v1"（仅 dict_label 变了）
  ```
- 修复建议：编辑态隐藏/禁用"字典值"输入（值不可变），或后端支持并校验唯一性；schema 设 `extra="forbid"` 让契约错误显性化。
- 置信度：高

### UACA-024 【P2】字典分组无法新建：空库时只能创建 `dict_code=''`，删掉组内最后一项整组消失
- 位置：`frontend/src/views/DictManagement.vue:155-167`（`openCreate` 用 `activeDictCode` 作为 dict_code；空库时为 `''`）、`:10`（分组面板的"新建"也调用同一函数）；`backend/src/schemas/system_management.py:9-15`（`dict_code` 无 `min_length`）；`backend/src/services/dict_service.py:14-24`（分组由 `dict_item` 的 `DISTINCT dict_code` 派生）
- 现象/触发条件：`dict_item` 为空时点"新建"，弹窗无"字典编码"输入（新建态才显示，但值固定为 `activeDictCode=''`）→ 创建出 `dict_code=''` 的脏数据；想新增一个全新分组（如 `title`）没有入口；删除某组最后一项后该组从左侧消失，无法保留空分组。
- 根因：没有独立的字典分组实体/接口，前端把"建组"和"建项"混为一个动作；后端也未校验 `dict_code` 非空。
- 证据：
  ```bash
  curl -s -X POST ".../dicts" -H "Authorization: Bearer $T" \
       -H 'Content-Type: application/json' -d '{"dict_code":"","dict_value":"blank1","dict_label":"空编码"}'
  # => 200 {"message":"字典项创建成功","data":{"id":2,"dict_code":"","dict_value":"blank1"}}
  curl -s ".../dicts" -H "Authorization: Bearer $T"
  # => [{"dict_code":"","item_count":1},{"dict_code":"qa1022_dict","item_count":1}]
  ```
- 修复建议：新增 `dict_group` 表与 `POST /dicts/groups`；`dict_code` 加 `min_length=1` + 格式校验；分组列表以分组表为准（左连接计数），删除最后一项不影响分组存在。
- 置信度：高

### UACA-025 【P2】角色权限弹窗的"可分配权限"只含已分配项 → 永远无法新增权限；且无"新建角色"入口；`PATCH` 可清空系统内置角色权限
- 位置：`frontend/src/views/RoleList.vue:76-82`（`allPerms.value = detail.permissions`，穿梭框数据源=已分配）、`:19-23`（只有"配置权限"按钮，无新建/删除角色）；`frontend/src/api/role.ts:17-27`（无 createRole）；`backend/src/api/v1/roles.py:150-174`（PATCH 不校验 `is_system`，而 PUT 在 `:131-132` 禁止修改系统角色）
- 现象/触发条件：任意角色的穿梭框左侧只显示它已有的权限，无法把未分配的权限加进去（包括 `df:*` 和缺失的 `system:*`）；界面上无法创建新角色（后端 `POST /roles` 存在但无调用方）；对 `role_code='admin'` 调 PATCH 可把内置超管角色权限清空（PUT 却被拦截，策略自相矛盾）。
- 根因：缺少"全量权限清单"接口与前端数据源；角色管理页只实现了半套 CRUD；一致性校验只做在 PUT。
- 证据：
  ```bash
  curl -s ".../roles/4" -H "Authorization: Bearer $T" | jq '.data.permissions'   # => []（穿梭框为空）
  # 无法通过任何接口拿到全量权限（openapi 无 /permissions 路由）
  curl -s -X PATCH ".../roles/2/permissions" -H "Authorization: Bearer $T" \
       -H 'Content-Type: application/json' -d '["df:monitor:read"]'               # => 200（系统角色被改）
  curl -s -X PUT ".../roles/2" -d '{"role_name":"hack"}' -H "Authorization: Bearer $T"
  # => 422 系统预置角色不可修改   ← 与 PATCH 行为不一致
  ```
- 修复建议：新增 `GET /permissions` 并在穿梭框使用全量数据（右侧用角色已分配初始化）；补角色新建/编辑/删除 UI；PATCH 对 `is_system=1` 加同样的保护（或仅允许超管并强制审计）。
- 置信度：高

### UACA-026 【P2】科室树 `physician_count` 恒为 0（实际每科室 2 名医师），且树中不含机构维度
- 位置：`backend/src/services/department_service.py:29-50`（`"physician_count": 0` 硬编码）；`backend/src/sql/departments.py:19-21`（现成的 `DEPARTMENT_PHYSICIAN_COUNT` 查询从未被调用）；`sql/departments.py:4-10`（`DEPARTMENT_ALL` 无 `org_id` 列/过滤）
- 现象/触发条件：`GET /departments` 每个节点 `physician_count=0`，而 `admin.t_admin_physician` 中 901/902/903 各有 2 名在职医师；多机构下所有机构的科室混在同一棵树。
- 根因：实现留了 TODO 式硬编码，未关联医师表（跨库）；查询未带 `org_id`。
- 证据：
  ```bash
  curl -s ".../departments" -H "Authorization: Bearer $T" | jq '.data[] | {id,dept_name,physician_count}'
  # => 901…0, 902…0, 903…0
  mysql> select dept_id,count(*) from admin.t_admin_physician where is_deleted=0 group by dept_id;
  # => 901:2, 902:2, 903:2
  ```
- 修复建议：按 `org_id` 过滤后用一次聚合查询（`LEFT JOIN admin.t_admin_physician ... GROUP BY dept_id`）填充计数，避免 N+1；或调用已有的 `DEPARTMENT_PHYSICIAN_COUNT`（注意批量优化）。
- 置信度：高

### UACA-027 【P2】前端已声明的科室详情/汇总/医师列表/增删改接口，后端全部不存在（404/405）
- 位置：`frontend/src/api/department.ts:33-51`（`getDepartmentSummary` `/departments/summary`、`createDepartment` `POST /departments`、`updateDepartment` `PUT /departments/{id}`、`deleteDepartment`、`listDepartmentPhysicians` `/departments/{id}/physicians`）；`backend/src/api/v1/departments.py:13-26`（仅有 tree/flat 两个 GET）
- 现象/触发条件：任何页面/后续开发按 API 声明调用都会失败；科室维护能力（新建/改名/停用/查看医师）完全缺失。
- 根因：后端只实现了只读两个接口，前端 API 层先行声明，未对齐。
- 证据：
  ```bash
  curl -s -o /dev/null -w "%{http_code}\n" ".../departments/summary" -H "Authorization: Bearer $T"        # 404
  curl -s -o /dev/null -w "%{http_code}\n" ".../departments/901/physicians" -H "Authorization: Bearer $T" # 404
  curl -s -o /dev/null -w "%{http_code}\n" ".../departments/901" -H "Authorization: Bearer $T"            # 404
  curl -s -X POST ".../departments" -H "Authorization: Bearer $T" -d '{}' -o /dev/null -w "%{http_code}\n" # 405
  ```
- 修复建议：补齐科室 CRUD/汇总/医师列表（含权限点与审计），或删除前端未实现声明避免误用；`t_admin_physician` 跨库访问需按约定显式库名。
- 置信度：高

### UACA-028 【P2】新建用户 `org_id` 恒为 NULL 且无接口维护；`institution` 表为空导致登录返回的 `org_*` 全为 null
- 位置：`backend/src/services/user_service.py:140-178`（INSERT 列不含 `org_id`，`UserCreate`/`UserUpdate` 也无该字段）；`backend/src/services/auth_service.py:127-138`（查 `institution` 回填）；`db/migration/V1__mysql_baseline.sql`（无 institution 种子，表由其他域拥有）
- 现象/触发条件：通过 API 新建的用户 `org_id=NULL`，登录后 `org_id/org_name/org_level/org_type/org_bed_count/org_logo_url` 全部为 null；种子用户 `org_id=1` 但 `public.institution` 无记录，登录同样拿不到机构名（实测登录响应 `org_name:null`）。
- 根因：创建用户未继承操作人机构、也无入参；机构数据未初始化；`institution` 无记录时静默跳过。
- 证据：
  ```bash
  curl -s -X POST ".../users" -H "Authorization: Bearer $T" \
       -d '{"username":"qa1022_org1","real_name":"机构测试","role_id":1,"password":"Init@12345"}' >/dev/null
  mysql> select username,org_id from sys_user where username like 'qa1022%';   -- org_id=NULL
  mysql> select count(*) from institution;                                     -- 0
  curl -s -X POST ".../auth/login" -d '{"username":"user_admin","password":"Admin@2026!"}' | jq '.data.user|{org_id,org_name}'
  # => {"org_id":1,"org_name":null}   ← org_id=1 但 institution 无记录
  ```
- 修复建议：`UserCreate` 增加 `org_id`（默认取操作人机构）并校验机构存在；迁移补 `institution` 种子；`org_id` 为空时拒绝创建或显式标记"全局账号"。
- 置信度：高

### UACA-029 【P2】管理员可自降级/自禁用，且无"最后一个管理员"保护（可把系统锁死）
- 位置：`backend/src/services/user_service.py:183-228`（改自己 role_id 无限制）、`:285-296`（改自己 status 无限制）、`:299-313`（仅"不能删除自己"，不校验是否最后一个 admin）
- 现象/触发条件：管理员 A 把自己的 `role_id` 改为非 admin → 立即 403；或把 `status` 改为 0 → token 立即 401；删除其他 admin 也没有"至少保留一个 admin"的检查。若系统里只有一个管理员，上述任一操作都会让管理端不可用（且无自助恢复入口）。
- 根因：缺少自我操作保护和"最后管理员"约束；`delete_user` 只挡了自删。
- 证据：
  ```bash
  curl -s -X PUT ".../users/9007" -H "Authorization: Bearer <9007 的 token>" -d '{"role_id":1}'   # 200
  curl -s ".../users" -H "Authorization: Bearer <9007 的 token>"                                   # 403
  curl -s -X PATCH ".../users/9007/status" -H "Authorization: Bearer <9007 token>" -d '{"status":0}' # 200
  curl -s ".../auth/me" -H "Authorization: Bearer <9007 token>"                                     # 401 账户已被禁用
  ```
- 修复建议：禁止修改自己的 `role_id/status`；删除/降级/禁用前统计 `role_code='admin' AND status=1 AND is_deleted=0` 数量，≤1 时拒绝；提供超管恢复流程。
- 置信度：高

### UACA-030 【P2】`PUT /users/{id}/password` 无"只能改自己"校验（IDOR），且依赖旧密码导致语义混乱
- 位置：`backend/src/api/v1/users.py:91-99`（路径任意 `user_id`）、`backend/src/services/user_service.py:235-260`（用目标用户的 hash 校验 `old_password`，未校验 `user_id == operator_id`）
- 现象/触发条件：任何持有 `system:user:password` 的账号可对任意 `user_id` 发起改密；只要知道对方旧密码即可改掉（无需管理员角色）。接口注释写的是"用户修改自己的密码"。
- 根因：缺少 self 校验；把"管理员重置"和"本人改密"混在同一端点却用旧密码做门槛。
- 证据：
  ```bash
  # 管理员 token 对他人 id=9005 改密（旧密码已知）：
  curl -s -X PUT ".../users/9005/password" -H "Authorization: Bearer $T" \
       -H 'Content-Type: application/json' -d '{"old_password":"123456","new_password":"New@12345"}'
  # => 200 {"message":"密码修改成功"}
  ```
- 修复建议：该端点强制 `user_id == current_user.user_id`（管理员走 reset-password）；或改为 `/auth/password` 不带 user_id。
- 置信度：高

### UACA-031 【P2】管理员重置密码不解除锁定、不清密码过期标记（重置后用户仍被锁 15 分钟/仍"过期"）
- 位置：`backend/src/services/user_service.py:263-282`（UPDATE 只改 `password_hash/updated_at/updated_by`）
- 现象/触发条件：账号因 5 次失败被锁后，管理员重置密码 → 200，但用户仍收到"账户已锁定，请于 hh:mm 后重试"；同时 `password_expired_at` 保持旧值（若有），用户改完密码仍显示过期。
- 根因：重置语义未覆盖安全状态字段（`locked_until/login_fail_count/password_expired_at`）。
- 证据：
  ```bash
  # 连续 5 次错误密码后 login_fail_count=5, locked_until=+15min
  curl -s -X POST ".../users/reset-password?user_id=9005" -H "Authorization: Bearer $T" -d '{"new_password":"Reset@12345"}'  # 200
  curl -s -X POST ".../auth/login" -d '{"username":"qa1022_pwd1","password":"Reset@12345"}'
  # => 401 {"message":"账户已锁定，请于 00:55 后重试"}
  ```
- 修复建议：重置时 `login_fail_count=0, locked_until=NULL, password_expired_at=DATE_ADD(NOW(), INTERVAL 90 DAY)`；改密同理。
- 置信度：高

### UACA-032 【P2】`update_user` 不校验 `dept_id`（999999/0 直接落库），且无法清空科室（`None` 被跳过）
- 位置：`backend/src/services/user_service.py:196-199`（`if req.dept_id is not None` 才拼 SQL）、`:155-160`（create 有校验，update 没有）；`frontend/src/views/UserList.vue:86-90,180-186`（下拉可清空，提交 `dept_id: undefined/null`）
- 现象/触发条件：`PUT /users/{id} {"dept_id":999999}` → 200，用户挂到不存在的科室（`dept_name` 为 null）；把下拉清空 → 前端传 `null`/`undefined`，后端跳过该字段，科室永远清不掉；`dept_id:0` 也能创建（`if req.dept_id` 为假，INSERT 写 0）。
- 根因：更新逻辑用"非 None 才更新"实现局部更新，无法表达"置空"；关联字段无存在性/范围校验。
- 证据：
  ```bash
  curl -s -X PUT ".../users/9003" -H "Authorization: Bearer $T" -d '{"dept_id":999999}'
  # => 200，data.dept_id=999999，dept_name=null
  curl -s -X PUT ".../users/9003" -H "Authorization: Bearer $T" -d '{"dept_id":null}'   # 200，但 dept_id 仍 999999
  curl -s -X POST ".../users" -H "Authorization: Bearer $T" -d '{"username":"qa1022_edge2",...,"dept_id":0}'  # 200，dept_id=0
  ```
- 修复建议：请求体用 `model_fields_set` 区分"未传"与"显式 null"；`dept_id` 校验存在且 `is_deleted=0`；补外键或应用层约束；`0` 视为非法。
- 置信度：高

### UACA-033 【P2】用户手机号/邮箱无格式校验：`abc`、`not-an-email` 直接入库（电话还会被加密成不可用值）
- 位置：`backend/src/schemas/user.py:15-16`（仅 `max_length`）；`backend/src/services/user_service.py:162-164`（直接 AES 加密存储）
- 现象/触发条件：创建/更新时 `phone="abc"`、`email="not-an-email"` 均 200；手机号加密后列表脱敏为 `****`，但数据本身非法，后续短信/通知链路会失败。
- 根因：Pydantic 未使用 `EmailStr`/手机号正则；无归一化（去空格/分隔符）。
- 证据：
  ```bash
  curl -s -X POST ".../users" -H "Authorization: Bearer $T" \
       -d '{"username":"qa1022_edge1","real_name":"边界","role_id":1,"email":"not-an-email","phone":"abc","password":"Init@12345"}'
  # => 200，email="not-an-email"，phone 回显 "****"
  ```
- 修复建议：`email: EmailStr`、手机号正则 `^1[3-9]\d{9}$`（或可配置国际格式），入库前 trim；非法值返回 422 字段级错误。
- 置信度：高

### UACA-034 【P3】审计日志分区与仓库迁移不一致（现网多出 `p202612/p202701`），且无未来分区/清理策略
- 位置：`db/migration/V1__mysql_baseline.sql:29-55`（只定义 `p202608/p202609/pmax`）；现网 `information_schema.partitions` 存在 `p202612`（<2026-12-01）、`p202701`（<2027-01-01），仓库中无任何 `ADD PARTITION` 语句/脚本
- 现象/触发条件：新环境按仓库迁移只能得到 3 个分区，2026-10 之后的数据全部落入 `pmax`；现网则被人工加过分区 —— 环境间结构漂移；2027-01 之后同样无分区计划，`pmax` 会无限增长，且无法按时间快速归档。
- 根因：分区维护靠人工执行，迁移/运维脚本缺失；`pmax` 兜底掩盖问题。
- 证据：
  ```bash
  mysql> select partition_name,partition_description,table_rows from information_schema.partitions
         where table_schema='public' and table_name='audit_log';
  # => p202608 / p202609 / p202612(115 行) / p202701 / pmax
  grep -rn "ADD PARTITION" --include=*.sql --include=*.py .   # 无匹配
  ```
- 修复建议：把分区维护写成迁移/定时任务（每月滚动建分区 + 到期归档/删除）；禁止手工 DDL；在 `pmax` 与非空分区上 alarm。
- 置信度：高

### UACA-035 【P3】审计/用户列表深分页无上限：`OFFSET` 线性扫描 + 每页重复 `COUNT(*)`
- 位置：`packages/shared-python/ywjg_common/auth/audit_service.py:52-73`（`COUNT(*)` + `LIMIT/OFFSET`）、`backend/src/services/user_service.py:98-116`；`api/v1/users.py:20-21` 只限制 `page>=1`（无上限）
- 现象/触发条件：`?page=100000` 仍返回 200（空列表），服务端照常执行大 offset 扫描和全表 count；数据量上来后单请求可打满 DB。
- 根因：分页仅做参数下限约束，没有最大页/最大 offset；列表查询未做 keyset 分页或覆盖索引优化。
- 证据：
  ```bash
  curl -s ".../audit-logs?page=100000" -H "Authorization: Bearer $T"
  # => 200 {"items":[],"total":114,"page":100000,"page_size":20}
  curl -s ".../users?page=999999&page_size=100" -H "Authorization: Bearer $T"   # 200
  ```
- 修复建议：`page` 设上限（如 ≤1000）或改游标分页（`created_at,id <`）；`COUNT(*)` 结果缓存/异步；审计查询强制时间范围。
- 置信度：高

### UACA-036 【P3】`sys_role.is_deleted` 存在但列表/详情/刷新查询的 JOIN 不过滤，与鉴权查询口径不一致
- 位置：`backend/src/services/user_service.py:109,129`（`JOIN sys_role r ON u.role_id = r.id` 无 `r.is_deleted=0`）、`backend/src/services/auth_service.py:182`（同样缺失）；对照 `core/dependencies.py:71`（有 `r.is_deleted=0`）
- 现象/触发条件：角色一旦被软删除（当前无 API，但迁移/运维可直接改），同一用户会出现"列表能看到、携带 token 访问 401"的矛盾；`refresh` 又能为该用户签发新 token。
- 根因：软删除过滤没有统一视图/条件，散落在各 SQL。
- 证据（静态）：`deps.py:71` 与 `user_service.py:109`、`auth_service.py:182` 的 JOIN 条件不一致；`sys_role.is_deleted` 列存在（`V1:114`）。
- 修复建议：统一 `JOIN sys_role r ON ... AND r.is_deleted=0`；或建 `v_active_user` 视图供所有读路径复用。
- 置信度：高

### UACA-037 【P3】`role_code` 允许空字符串/无格式约束（可创建 `role_code=''` 的角色）
- 位置：`backend/src/api/v1/roles.py:16-20`（`Field(..., max_length=32)`，无 `min_length`/pattern）
- 现象/触发条件：`POST /roles {"role_code":"","role_name":"空代码角色"}` → 200 并入库；该角色无法被任何权限逻辑识别，前端列表显示空代码，后续若被分配给用户会造成角色判断歧义。
- 根因：缺少格式/非空校验（与用户名、`dict_code` 同类问题）。
- 证据：
  ```bash
  curl -s -X POST ".../roles" -H "Authorization: Bearer $T" -H 'Content-Type: application/json' \
       -d '{"role_code":"","role_name":"空代码角色"}'
  # => 200 {"code":200,"message":"角色创建成功","data":{"id":3}}
  ```
- 修复建议：`min_length=2` + `^[a-z][a-z0-9_]*$`，并禁止保留字 `admin`；同步校验 `role_name` 非空白。
- 置信度：高

### UACA-038 【P3】状态值 2（锁定）语义与登录提示"账户已被禁用"混淆，且没有解锁接口
- 位置：`backend/src/schemas/user.py:34-36`（允许 0/1/2，注释 2=锁定）；`backend/src/services/auth_service.py:59-61`（`status != 1` 一律提示"账户已被禁用"）
- 现象/触发条件：`PATCH /users/{id}/status {"status":2}` → 200，随后登录提示"账户已被禁用"（实际是锁定）；除再次 PATCH 外无"解锁"动作，管理员无法区分禁用与锁定。
- 根因：状态模型与提示文案未区分，缺少锁定/解锁专用操作（`locked_until` 与 `status=2` 两套机制并存）。
- 证据：
  ```bash
  curl -s -X PATCH ".../users/9003/status" -H "Authorization: Bearer $T" -d '{"status":2}'   # 200
  curl -s -X POST ".../auth/login" -d '{"username":"qa1022_user1","password":"Test@12345"}'
  # => 401 {"message":"账户已被禁用，请联系管理员"}   ← 实际 status=2 锁定
  ```
- 修复建议：状态枚举与提示一一对应；锁定只走 `locked_until`，禁用才用 `status=0`；提供"解锁"按钮（清 `login_fail_count/locked_until`）。
- 置信度：高

### UACA-039 【P3】`POST /users/reset-password` 用 query 传 `user_id`、body 只放密码，契约与其余 REST 端点不一致
- 位置：`backend/src/api/v1/users.py:102-110`（`user_id: int` 无 `Body`，FastAPI 视为 query 参数）
- 现象/触发条件：按常规 `POST /users/reset-password {"user_id":9002,"new_password":"..."}` 调用 → 422 `loc:["query","user_id"]`；必须写成 `?user_id=9002`。前端没有该接口调用，联调时容易踩坑。
- 根因：参数位置声明不统一（同类路径参数都放在 path）。
- 证据：
  ```bash
  curl -s -X POST ".../users/reset-password" -H "Authorization: Bearer $T" \
       -H 'Content-Type: application/json' -d '{"new_password":"123456"}'
  # => 422 {"detail":[{"type":"missing","loc":["query","user_id"],...}]}
  ```
- 修复建议：改为 `/users/{user_id}/reset-password` 或把 `user_id` 放进请求体；同步补前端入口（当前无任何改密/重置 UI）。
- 置信度：高
