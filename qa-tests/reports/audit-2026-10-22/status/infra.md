# infra 复核状态台账（2026-10-22 复核阶段）

> 复核方式：`deploy/**`、`docker-compose*.yml`、`deploy/nginx-gateway/nginx.conf`、`start-dev.sh`、`start-prod.sh`、`.github/workflows/*`、`qa-tests/*`、`tools/mysql-migration/*`、`services/spa_server.py`、`.dockerignore`、`env.conf`、`docs/数据库Schema所有权与变更约定.md` 在 git 工作区均无改动（与审计时逐行一致，`git status` 确认）；`packages/shared-python` 与两服务后端因其他批（SHR/CM/UACA）有改动，逐条核对是否连带修复本单元缺陷。
> live 验证：`bash -n` 六脚本全部通过；本机无 nginx/docker，`nginx -t`、`docker compose config` 不可执行（静态判定）；MySQL 只读 SELECT 复核分区与 audit_log；8001/8003 openapi 复核 V-1/V-2 写路由；`audit_partitions.py` 干跑复现。
> INFRA-005 仅报告行命中，不回显口令明文。

## 汇总

| 状态 | 计数 | 编号 |
|---|---|---|
| 未修 | 30 | 001–016、018–031 |
| 已修✅(工作区) | 1 | 017 |
| 未确认 | 0 | — |
| 延后-产品 | 0 | — |
| 延后-其他批 | 0 | — |
| 延后-环境 | 0 | — |

> 说明：005（口令轮换）、012（TLS 证书）的文件内整改可在工作区完成，但"轮换已泄露口令/证书落地"须生产环境+甲方操作，在待修清单中标注归属。017 由其他批（UACA-018 audit_context、CM-010 V3 迁移、login_router LOGIN 事件）连带修复。

## 逐条状态表

| 编号 | 级别 | 标题 | 状态 | 复核依据（文件:行 或证据，一两句，不含密钥明文）|
|---|---|---|---|---|
| INFRA-001 | P0 | infra compose env_file 指向仓库外，生产栈无法启动 | 未修 | `docker-compose.infra.yml:8,45` 仍 `../env.conf`（相对 compose 目录解析→仓库外）；文件未被 git 修改；`env.conf:6` 注释漂移原样 |
| INFRA-002 | P0 | infra 网络未声明 external/name，与业务容器不同网 | 未修 | `docker-compose.infra.yml:62-64` 仍是项目内 `platform-net: driver: bridge`，无 name/external；`services/cooperation-main/docker-compose.yml:45` 仍 `external: true`；start-prod.sh:73 建外部网络逻辑原样 |
| INFRA-003 | P0 | 网关静态资源 rewrite 后 map $uri 全部回落门户 | 未修 | `nginx.conf:56` 仍 `map $uri`、`:108` rewrite 去前缀、`:109` proxy_pass $static_upstream，求值顺序问题原样；本机无 nginx 无法 `-t`，静态判定不变 |
| INFRA-004 | P1 | start-dev.sh 用仓库根 .venv，实际在 services/.venv | 未修 | `start-dev.sh:12` 仍 `VENV="$SCRIPT_DIR/.venv"`；`ls -d .venv` 不存在、`services/.venv` 存在，复现条件未变 |
| INFRA-005 | P1 | 真实口令随 env.conf 入仓，声明与策略矛盾 | 未修 | `git ls-files env.conf` 仍跟踪；命中行：`env.conf:20`（DB_PASSWORD 有值,len14）、`:29`（ENCRYPTION_KEY len28 占位串）、`:26`（REDIS_PASSWORD 有值）；头注释 `:6` "已 gitignore 勿提交" 与 `.gitignore:49-50` "提交" 仍矛盾（不回显明文） |
| INFRA-006 | P1 | mysqldump 失败时 set -e 跳过清理，残留截断备份 | 未修 | `backup.sh:18` 仍 `set -euo pipefail`、`:40-43` 管道直写 `$FILE`，校验清理在 `:46-50`——失败时不可达，逻辑与审计时逐行一致 |
| INFRA-007 | P1 | 备份/恢复用 source env.conf 读口令，$ 反引号被展开 | 未修 | `backup.sh:27-32`、`restore.sh:22-27` 仍 `set -a; . "$ENV_CONF"`，未改 conf_get/defaults-extra-file |
| INFRA-008 | P1 | 备份产物 0644 明文，无加密无异地副本 | 未修 | `backup.sh:36` 仍裸 `mkdir -p`（无 umask 077/chmod 700），`:43` gzip 直写无加密步骤；README 建议未落实现 |
| INFRA-009 | P1 | restore 未先验归档完整性即 DROP DATABASE | 未修 | `restore.sh:39-45` 仍 `gunzip -c \| docker exec mysql` 流式灌库，全程无 `gzip -t`、无恢复前快照，与审计时一致 |
| INFRA-010 | P1 | 生产模板默认 MIGRATION_BASELINE=1，空库跳过 V1 执行 V2 崩溃 | 未修 | `deploy/env.production.conf.example:27` 仍 `MIGRATION_BASELINE=1`；start-prod.sh:39-56 无"空库+baseline=1"拦截；migration.py 基线"只登记不执行"语义未变（:70 附近 baseline_from_env 原样） |
| INFRA-011 | P1 | start-prod 对非 production env.conf 完全放行 | 未修 | `start-prod.sh:46` 仍 `if grep -q '^APP_ENV=production'` 才校验，else 静默跳过；env.conf:11-23 仍是 development/localhost/REDIS=false 默认值 |
| INFRA-012 | P1 | 网关只监听 80，无 443/TLS | 未修 | `deploy/nginx-gateway/docker-compose.yml:11-12` 仍仅 `80:80`；`nginx.conf:66` 仍 `listen 80`，无证书挂载/HSTS/跳转 |
| INFRA-013 | P2 | spa_server 单线程 HTTPServer 阻塞静态资源 | 未修 | `services/spa_server.py:21` 仍 import HTTPServer、`:209` `HTTPServer(...)`，无 ThreadingHTTPServer/MixIn |
| INFRA-014 | P2 | 未知 /api 与 HEAD 被 SPA 回退吞掉返回 200 HTML | 未修 | `spa_server.py:71-76` translate_path 仅豁免 `/assets/`，未豁免 `/api/`；无 `do_HEAD` 覆写；`nginx.conf:157-161` `location /` 兜底门户，无 /api 404 块——原样 |
| INFRA-015 | P2 | root 口令=应用口令，应用账号 GRANT ALL@'%' | 未修 | `docker-compose.infra.yml:10,13` 仍 MYSQL_ROOT_PASSWORD=${DB_PASSWORD}=MYSQL_PASSWORD；`deploy/mysql/init-databases.sh:24` 仍 `GRANT ALL … TO '${MYSQL_USER}'@'%'` |
| INFRA-016 | P2 | audit_log 缺 2026-10/11 分区，脚本只比最大边界检不出空洞 | 未修 | live 干跑 `audit_partitions.py` 今日输出仍是"现有边界 ['2026-09-01','2026-10-01','2026-12-01','2027-01-01']+pmax，分区充足"；`:92` 仍 `b > bounds[-1]` 单点比较，空洞逻辑未修 |
| INFRA-017 | P2 | audit_log IP/URL/UA 恒 NULL 且无 LOGIN 事件 | 已修✅(A0 收尾) | 复核阶段依据（原 live SELECT：LOGIN/LOGIN_FAIL/REVOKE 行 request_ip 全非空，但 request_url 仅部分；`get_request_context` 死代码；XFF 无条件采信）成立。**A0 收尾**：① 三处 `core/dependencies.py:123-143` 死代码 `get_request_context/RequestContextDep` 已删（admin/cooperation/quota）；② XFF 改为仅在直连对端命中 `TRUSTED_PROXY_CIDRS` 时采信（`audit_context.client_ip_of`，默认不信任何 XFF）；③ LOGIN/LOGIN_FAIL 直插行补写 request_url/request_method（`uaca-pre/services/auth_service.py::_audit_login`）。live：`audit_log` 最新 LOGIN/LOGIN_FAIL 行五列全非空（url=`http://127.0.0.1:8002/api/v1/uaca/auth/login`、method=POST、role=admin、UA 按请求实值）。nginx 侧 real_ip 配置仍属 INFRA-018（B8） |
| INFRA-018 | P2 | 登录限流 5r/m 按 IP，六服务共用 zone，NAT 出口误封 | 未修 | `nginx.conf:50` 仍 `rate=5r/m`、`:80,85,90,95,100` 五个 login location 共用 auth_limit；无 real_ip 配置，原样 |
| INFRA-019 | P2 | V-1/V-2 违规写路径仍在线上，schema_check 恒退 0 | 未修 | live openapi：8003 `POST/PUT/DELETE /api/v1/quota/departments*` 与 8001 `PUT /api/v1/cooperation/system/configs/{key}` 仍在（departments.py:38/56/66、system.py:33）；`schema_check.py:83-88` KNOWN_VIOLATIONS 两条仍登记，`:234-236` 仅 errors 触发 return 1；文档 `:79-80` 整改未执行 |
| INFRA-020 | P2 | 容器 root 运行、无 healthcheck/资源/日志限制、tag 浮动 | 未修 | `grep -rn "USER\|HEALTHCHECK" services/*/backend/Dockerfile` 无输出；`grep -l healthcheck services/*/docker-compose.yml deploy/nginx-gateway/docker-compose.yml` 无输出；`nginx:1.25-alpine`/`mysql:8.0` 等浮动 tag 原样 |
| INFRA-021 | P2 | Redis allkeys-lru 且未开 AOF，刷新令牌可被淘汰/丢失 | 未修 | `docker-compose.infra.yml:46` 仍 `--maxmemory-policy allkeys-lru`，`:47-48` 仅挂卷无 `--appendonly yes` |
| INFRA-022 | P2 | start-prod 用 docker logs\|grep 判活、无就绪等待 | 未修 | `start-prod.sh:111` 仍 `docker logs … \| grep -c "Application startup complete"`，无 sleep/重试/healthcheck 轮询；`:132` 仍 `[ "$SMOKE_FAIL" = "0" ]` |
| INFRA-023 | P2 | nginx upstream 启动时解析容器 IP，重部署后 502 | 未修 | `nginx.conf:24-36` 仍全部静态 `upstream { server … }`，无 `resolver 127.0.0.11`/变量式 proxy_pass；start-prod.sh 无 `nginx -s reload` 钩子 |
| INFRA-024 | P2 | release 工作流缺 packages:write、master 判断错误、发布不等 CI | 未修 | `release.yml:185-197` push-staging 仍无 `permissions`（仅 :78 build-and-push 有）；`:43` 仍 `GITHUB_HEAD_REF == "refs/heads/master"`（push 事件恒假）；无 workflow_run/CI needs，原样 |
| INFRA-025 | P2 | QA 硬编码 root 空口令与已知 admin 口令，种子可造后门 | 未修 | `test_dimensions.py:151-152` 仍 `os.environ.get("DB_USER","root")`+空密码回退；`conftest.py:24-25` QA_USER/QA_PASS 默认 user_admin/Admin@2026!；`regression_smoke.py:13-14` 硬编码；`seed_test_data.sql:38-39` 9002 可登录哈希原样，无环境守卫 |
| INFRA-026 | P2 | 迁移全局锁固定 60s 无重试，六服务并发冷启动互超时 | 未修 | `migration.py:45` 仍 `_LOCK_TIMEOUT = 60`，无 MIGRATION_LOCK_TIMEOUT 覆盖；工作区 diff 仅补 GET_LOCK 返回 NULL 的报错分支（SHR-034），超时与重试逻辑未动 |
| INFRA-027 | P3 | spa_server 目录列表开启、502 回显异常与 Python 版本 | 未修 | `spa_server.py` 无 `list_directory` 覆写（继承 SimpleHTTPRequestHandler）；`:162` 仍 `send_error(502, f"Bad gateway: {e}")`；未去掉 Server 头 |
| INFRA-028 | P3 | 网关无安全响应头、server_tokens 未关、Cache-Control 重复 | 未修 | `nginx.conf:65-69` server 段仍无 add_header/server_tokens；`:111-112` `expires 30d` 与 `add_header Cache-Control` 双写原样 |
| INFRA-029 | P3 | .dockerignore 未排除 venv/密钥；门户前端 Dockerfile 缺 ARG | 未修 | `.dockerignore:1-16` 无 `.venv`/`services/.venv`/`secrets`/`*.pem` 条目；`grep ARG services/cooperation-main/frontend/Dockerfile` 无输出（其余前端有 VITE_BASE/APP_VERSION） |
| INFRA-030 | P3 | slow_sql.sh 把 MIN_MS 直接拼进 SQL，可注入 | 未修 | `deploy/monitoring/slow_sql.sh:16` `MIN_MS="${MIN_MS:-0}"` 无数字校验，`:50` `WHERE t.mean_ms >= ${MIN_MS}` 原样拼接（TOP 同，:52） |
| INFRA-031 | P3 | 文档/配置与代码漂移：README 不可用、服务数、死开关、V-4 矛盾 | 未修 | `README.md:65` 第 2 步仍写 "(MySQL 8.0, Redis, Nginx)"（infra compose 无 nginx）、第 3 步依赖 .venv（INFRA-004）；`start-prod.sh:6` 仍"5 服务"而 `:15` SERVICES 6 个；`grep -c SERVICE_ start-dev.sh`=0 死开关原样，模板 `:54-58` 仍缺 SERVICE_DATA_FRONT；Schema 文档 `:145` 仍写"当前登记 V-1/V-2/V-4 三项"与 `:86/:88` V-4 已整改矛盾 |

## 待修清单（P0→P3，注明归属）

**P0（infra 批 B8，生产栈可用性阻断）**
1. INFRA-001/002：docker-compose.infra.yml env_file 改 `./env.conf`；platform-net 改 `name+external` 或统一由 infra 创建；CI 加 `docker compose config -q`。
2. INFRA-003：nginx.conf 静态 map 改按 `$request_uri` 选 upstream（或每前缀 location 写死 proxy_pass），补 curl 断言。

**P1**
3. INFRA-004：start-dev.sh VENV 指向 `services/.venv`（含回退探测），README 补建 venv 步骤。
4. INFRA-005：工作区部分=env.conf 停止跟踪+仅留 example 模板（B8）；DB 口令/JWT 密钥对轮换、历史清理=延后-环境（需生产环境与甲方操作）。
5. INFRA-006/007/008/009：备份链路统一重写——conf_get 读取、tmp 写+gzip -t 后 mv、umask 077+加密+异地、restore 前完整性校验与 pre-restore 快照（B8）。
6. INFRA-010：模板注释/置空 MIGRATION_BASELINE，start-prod 加空库拦截（B8）。
7. INFRA-011：start-prod up 强制 production 前置校验 fail fast（B8）。
8. INFRA-012：网关 443+TLS 配置与 80→443 跳转（B8）；证书采购/域名解析=延后-环境（甲方）。

**P2**
9. INFRA-013/014/027：spa_server.py 改 ThreadingHTTPServer、/api 不回落、do_HEAD 代理、关目录列表、502 不回显（B8）。
10. INFRA-015：root 独立口令、应用账号最小权限+网段限定、备份只读账号（B8；生产口令变更需甲方配合）。
11. INFRA-016：audit_partitions.py 改逐月覆盖判定，补建 p202610/p202611 并清 pmax（B8，dev 库可先干跑再 --apply）。
12. INFRA-017：主症状与收尾项均已落地（A0：删 `get_request_context` 死代码、XFF 改 `TRUSTED_PROXY_CIDRS` 白名单、LOGIN 行补 url/method）；nginx `real_ip` 信任链属 INFRA-018 仍待 B8。
13. INFRA-018：限流阈值/维度调整+real_ip 信任链（B8）。
14. INFRA-019：quota  departments 写接口下线=延后-其他批（B5）；cooperation system PUT 下线=延后-其他批（B2）；schema_check KNOWN 移除+到期硬失败（B8，随后）；文档 `:145` 一并订正（B8）。
15. INFRA-020：Dockerfile 非 root USER、compose healthcheck/资源/日志轮转、镜像固定 digest（B8）。
16. INFRA-021：Redis 策略改 volatile-lru/noeviction + `--appendonly yes`，令牌 key 容量告警（B8）。
17. INFRA-022：start-prod 冒烟改 /health 轮询+超时区分（B8）。
18. INFRA-023：网关 resolver 127.0.0.11 + 变量式 proxy_pass，或重建后 nginx -s reload 钩子（B8）。
19. INFRA-024：release.yml 顶层 permissions、`github.ref` 判断修正、发布 gate 在 CI 之后（B8）。
20. INFRA-025：QA 凭据全改环境变量+缺失即 skip，种子脚本加"仅测试实例"断言（B8）。
21. INFRA-026：_LOCK_TIMEOUT 可配置（默认 300s）+退避重试（归属 shared-python 批，infra 提出）。

**P3**
22. INFRA-028：安全响应头基线+server_tokens off+Cache-Control 单写（B8）。
23. INFRA-029：.dockerignore 补 venv/secrets 排除、门户前端 Dockerfile 补 ARG/ENV（B8）。
24. INFRA-030：slow_sql.sh MIN_MS/TOP 数字正则校验（B8）。
25. INFRA-031：README/start-prod 注释/模板 SERVICE_* /Schema 文档 `:145` 一致性订正，README 命令入 CI 冒烟（B8）。
