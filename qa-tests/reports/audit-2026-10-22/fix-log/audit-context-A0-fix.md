# 审计上下文收口修复日志（批次 A0，2026-10-22 15:10-15:41）

> 修复范围：审计请求上下文一条链路（共享包采集/写入/复位 + `public.sp_audit_log` 权威体 + 六服务接线），
> 对应 ARGUS 修复优先级队列第 ①② 项与 CM-010 / SHR-017 / UACA-018 残留 / INFRA-017 收尾 / ADMIN O-3。
> 原则：**命名只有一个权威、写入只有一个入口、复位只有一个清单**——三件事分家正是本次回归的根因。
> 环境：MySQL `127.0.0.1:3308`（root 空口令，`D:/ywjg-mysql-audit/my.ini`），六后端 8001/8002/8003/8004/8006/8007
> 由 `reports/baseline/restart-backend.sh` 重启加载新代码；Redis 未启用（`REDIS_ENABLED=false`）。

## 缺陷根因（复核结论复述）

| 现象 | 根因 |
|---|---|
| `audit_log.request_url/request_method/user_role/user_agent` 恒空（仅 request_ip 有效） | 共享例程 `public.sp_audit_log` 被两份内容不一致的迁移先后 DROP/CREATE：cooperation V3 写 url/method 并读 `@app_ua/@app_user_role`，uaca V3 不写 url/method 且读 `@app_user_agent/@app_role`。后应用者胜出 → 另一套会话变量无人消费 |
| 连接池串号风险 | `ywjg_common/database.py` `_CTX_VARS` 只列 3 个变量，事务退出只复位这 3 个；请求侧新增的 `@app_ip/@app_user_agent/@app_role` 随连接回池残留 |
| administration/quota/data-front/bern-drg 审计请求列全空 | 这三个"有写路径"的服务从未有过请求上下文写入方（`get_request_context` 是无人调用的死代码） |
| 审计 IP 可伪造 | uaca 中间件无条件采信 `X-Forwarded-For` 首段 |

## 已修（含验证证据）

| # | 缺陷 | 文件:行 | 改动摘要 | 证据 | 状态 |
|---|---|---|---|---|---|
| 1 | CM-010 / SHR-017 | `packages/shared-python/ywjg_common/audit_context.py`（新增） | 8 个审计会话变量的唯一命名清单 `AUDIT_CONTEXT_VARS`（`@app_user_id/@app_user_name/@app_module/@app_role/@app_ip/@app_user_agent/@app_url/@app_method`）+ 列宽截断 `_MAX_LEN` + `AuditContextMiddleware`（采集 role/ip/ua/url/method 入 contextvars，采集异常不拖垮请求）+ `capture()/current_request_context()/add_audit_middleware()` | `qa-tests/unit/test_audit_context.py` → 9 passed | 已修 ✅ |
| 2 | SHR-017 复位缺口 | `packages/shared-python/ywjg_common/database.py:32,46-49,327-352` | `_CTX_VARS = AUDIT_CONTEXT_VARS`（写入清单与复位清单同源）；`set_user_context` 由 3 变量扩为一条 SET 写满 8 项，请求侧取 contextvars、缺项显式写 NULL（防残留继承），新增关键字参数 `role=`（登录等无 token 场景覆盖） | 单测 `test_set_user_context_writes_all_eight_variables` 断言 SET 的变量名序列严格等于 8 项清单；`test_transaction_reset_covers_every_context_var` 断言两清单同集 | 已修 ✅ |
| 3 | CM-010 DB 侧 | `services/{cooperation-main,uaca-pre,administration,bern-drg,quota,data-front}/backend/db/migration/V*__unify_audit_context.sql`（cooperation V4 / uaca V5 / administration V6 / bern-drg V4 / quota V4 / data-front V3，六份逐字相同） | 重建 `public.sp_audit_log`：INSERT 列恢复 `request_url/request_method`，统一读 8 项权威变量名，保留 `p_system=1` 系统归属分支与 `IFNULL(v_uname,'system')` 兜底；按 `docs/数据库Schema所有权与变更约定.md` 的"共享例程随各服务幂等冗余分发"落地，已应用版本（V2/V3/V4 旧体）字节与校验和未触碰 | 六库 `schema_migrations_*.unify_audit_context` 校验和同为 `86537659ca98…`；`information_schema.ROUTINES` 现体 `LIKE '%request_url%'=1`、`LIKE '%@app_role%'=1`、`LIKE '%@app_user_agent%'=1`、`LIKE '%p_system = 1%'=1` | 已修 ✅ |
| 4 | 六服务接线 | `services/*/backend/src/main.py`（CORS 之后 `add_audit_middleware(app)`） | 六服务统一挂共享中间件（此前只有 uaca 有本地中间件、cooperation 靠路由层手工传 `request_ctx`，其余四个服务无任何采集入口），使 administration/quota 的既有 `set_user_context` 写路径零改动即获得完整请求上下文；bern-drg/data-front 待各自补 `set_user_context` 时同样直接受益 | `python -c "import src.main; [mw.cls.__name__ for mw in app.user_middleware]"` 六服务均 `['AuditContextMiddleware','CORSMiddleware']`；live `PUT :8004/api/v1/admin/departments/901` 与 `PUT :8003/api/v1/quota/departments/901` 审计行五列全非空（UA 分别为 `qaA0-admin`/`qaA0-quota`） | 已修 ✅ |
| 5 | UACA-018 残留 | 删除 `services/uaca-pre/backend/src/core/audit_context.py`；`main.py:78-91`、`api/v1/roles.py`、`services/{auth,config,dict,user}_service.py` | 本地 contextvars/`apply_audit_session` 整套删除（14 处调用点），改由 `set_user_context` 统一写满；登录无 token → `role=row["role_code"]` 覆盖；`_audit_login` 直插行补 `request_url/request_method` 并改读 `current_request_context()` | live：`POST :8002/api/v1/uaca/auth/login` 成功/失败两行 `LOGIN/LOGIN_FAIL` 五列全非空（url=`http://127.0.0.1:8002/api/v1/uaca/auth/login`、method=POST、role=admin、UA=`qaA0/1.0`） | 已修 ✅ |
| 6 | CM-010 应用层 | `services/cooperation-main/backend/src/services/institution_service.py`、`api/v1/institutions.py` | 删除 `@app_ua/@app_user_role` 私有命名与 `_set_request_context/_REQUEST_CTX_VARS/request_ctx` 三层传参（含路由层 `request: Request` 依赖），写路径只调 `set_user_context` | live：`POST /api/v1/cooperation/institutions` → 审计行 user_role/request_url/request_method/user_agent 全非空（修前同请求四列 NULL）；随后不带 UA 的 `PUT …/2` 行 `user_agent=NULL` → 无跨请求继承 | 已修 ✅ |
| 7 | INFRA-017 收尾·死代码 | `services/{administration,cooperation-main,quota}/backend/src/core/dependencies.py:123-143` | 删除从未被消费的 `get_request_context()` 与 `RequestContextDep`（顺带清理各文件随之失效的 `Request` 导入） | `grep -rn "get_request_context\|RequestContextDep" services packages` → 0 命中；六服务 import 冒烟通过 | 已修 ✅ |
| 8 | INFRA-017 收尾·XFF 伪造 | `audit_context.client_ip_of()`、`config.py:123-129`（新增 `TRUSTED_PROXY_CIDRS`） | 仅当直连对端命中 `TRUSTED_PROXY_CIDRS` 白名单时才采信 `X-Forwarded-For` 首段，且首段必须是合法 IP；默认空 = 任何 XFF 都不信，取 socket 对端。设置项用 `str` 逗号分隔（pydantic-settings 对 `List[str]` 环境变量源强制 JSON 解析） | 单测：无白名单时 `203.0.113.9` 被忽略、命中网段时采信、非 IP 首段回退对端、非法网段告警忽略 | 已修 ✅ |
| 9 | 生成器一致性 | `tools/mysql-migration/gen_triggers.py:36` | 在 `AUDIT_PROC` 模板上方登记"V2 历史体 + 各服务 unify 尾巴迁移为准"的指向说明（模板体保持不变，避免改已应用 V2 的校验和） | 静态核对：模板仍为 V2 历史体；新体只出现在 6 份新迁移 | 已登记 ✅ |

## 专项验收：连接池串号（修后必测）

`.logs/qa/pool_reset_check.py`（同一池内先带完整请求上下文写、再裸写）：

- 带上下文事务：`user_role=qa_role / request_ip=9.9.9.9 / user_agent=pool-reset-check / request_url=http://probe/with-context / request_method=POST` 全部落库。
- 随后 `db.execute()` 裸写（复用回池连接，不调 `set_user_context`）：`user_name=system`，五项请求列**全 NULL**。
- 结论：`POOL RESET OK`，原"上一次请求的 IP/UA/角色串写进后续审计行"的隐患闭合并有回归断言（单测 #2）。

## 探针数据与环境回收

- `public.institution`：删除 `QA1022A0`(id=1)、`QA1022A1`(id=2) 两探针行，表回到 0 行基线；`audit_log WHERE target_type='institution'` 7 行一并清理（本日志引用的 id=38/39/40 数值为清理前读得）。
- `public.department` id=901：`dept_name` 由 `SEED_A0_probe` 改回 `SEED_种子科室一`（updated_at 前移属正常写痕）。
- `public.sys_user` user_admin(9002)：`login_fail_count=0 / locked_until=NULL`（失败登录探针已被成功登录复位）。
- 保留的真实审计行：`:8002` LOGIN/LOGIN_FAIL、`:8004`/`:8003` department UPDATE（属可信历史，不删）。

## 未动声明

- B5 quota / B6 bern-drg / B7 data-front 业务逻辑与 B8 infra 部署面零改动（这三门只在 `main.py` 挂中间件）。
- 任何**已应用**迁移（含 uaca V3、cooperation V3、各服务 V2 例程）的字节与校验和未触碰；本次只新增版本。
- `audit_log` 表结构与分区、触发器 `trg_audit_*` 未改（列早已存在，缺的是消费方）。
- 前端零改动；`packages/shared`(JS) 零改动。
- uaca 其余未修项（UACA-005/015/022/027/039 与 6 条部分修复）留待 B3 批，本批只闭 UACA-018 残留。
- bern-drg / data-front 没有 `set_user_context` 写路径（其审计"操作人"缺失）属 B6/B7 范围，本批不代修。
