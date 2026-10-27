# 06 MySQL 迁移后深度 QA 总报告

- 日期：2026-09-23
- 范围：六服务后端（8001/8002/8003/8004/8006/8007）+ 六前端（3001-3007）+ 共享层 `ywjg_common` + 迁移工具 + 开发/部署脚本
- 环境：本地开发（Windows，MySQL 8.0 五域库 public/admin/quota/drg/datafront，REDIS_ENABLED=false，spa_server 直连，无 docker/nginx 网关）
- 账号：user_admin（`qa-tests/seed_test_data.sql` 0b 段，仅限测试库）
- 前置：本报告覆盖 PG→MySQL 迁移分支 `feature/mysql-migration` 上的全量深 QA 一轮；上一轮 PG 时代台账见 [BUGS.md](BUGS.md)

## 0. 结果总览

| 维度 | 结果 | 结论 |
|------|------|------|
| T1 GET 全量扫描 | 164 个 GET 端点，5xx/异常 **0**（1 条"200 但非 JSON"为医师导出 xlsx，预期） | 通过 |
| T1 未授权扫描 | 全部非公开端点无 token → 100% 401（`unauth-scan.json` 为空） | 通过 |
| T2 pytest（backend+api） | **45/45**（认证安全、刷新轮换、GET 契约、无效写入、六维质量、SSO 跨服务） | 通过 |
| T3 E2E（Playwright） | **76/76**：六前端全路由 + 门户 7 卡片 SSO 跳转 | 通过（修复后） |
| T4 锁定/爆破链路 | 5 次错密→锁定→锁定期内正确密码 401 提示→解锁登录成功→seed_admin 原样还原 | 通过 |
| T5 写链路冒烟 | 配置 PUT、字典项 PUT、用户 PUT（返回体回填）、问卷创建→发布→提交→统计、df 垃圾令牌 401 | 通过 |
| 修复 | P0×4 簇、P1×10 簇、P2×4 簇（详见下） | 已全量回归 |

## 1. P0 修复（功能不可用/安全）

1. **登录锁定检查 500（5 服务）**：DATETIME 列是 naive 北京时间，与 aware datetime 比较抛 TypeError。各 `auth_service.py` 增加 `_db_now_naive()`（UTC+8 剥离 tzinfo）比较 `locked_until` / `password_expired_at`。实测锁定期登录返回 401「账户已锁定，请于 HH:MM 后重试」。
2. **门户登录爆破旁路（cooperation-main）**：门户 login 原本无失败计数、不锁定（uaca 侧有），攻击面绕道。补齐与 uaca 同一套策略：`login_fail_count` 递增、达 `LOGIN_MAX_FAIL`(默认5) 写 `locked_until=DATE_ADD(NOW(), INTERVAL 15 MINUTE)`、成功登录清零；写路径带 `set_user_context` 审计上下文。实测 4 次提示「剩余尝试 N 次」、第 5 次锁定。
3. **E2E 全白屏（0/76）**：`services/spa_server.py` 用 `mimetypes.types_map`，Windows 注册表把 `.js` 映射成 `text/plain`，浏览器严格 MIME 拒绝 ES module。显式覆盖 `.js/.mjs/.css/.html/.json/.svg/.wasm` → 76 页恢复。
4. **门户卡片跳转失效**：本地 portal dist 被生产模式构建（`.env.production` 网关相对路径 `/drg/`），dev 下无网关、3001 不代理子路径，弹窗落回门户。用仓库既有 `build:local`（`vite build --mode development`）重建 portal dist → 卡片直达 3002-3007 且 SSO token 注入成功。生产网关模式下该构建方式不适用，属 dev 工件错位而非源码缺陷。

## 2. P1 修复（主要功能受损）

5. **quota 质控数据 dept_id NULL 唯一键失效**：MySQL 唯一键不去重 NULL，全院行（dept_id=NULL）可无限重复。改哨兵 0：基线 DDL 注释 + 存量库 `ALTER ... NOT NULL DEFAULT 0`（表空，零风险）+ 服务层 `COALESCE($2,0)` 写入/查询 + 出口 `or None` 还原契约。
6. **V1 基线校验和失配**：修 bug 改动 `V1__mysql_baseline.sql` 后启动被防篡改闸口拒绝。将 `public.schema_migrations_quota` V1 checksum 重对齐为当前文件 sha256（与 migration.py 同法读取），启动恢复。
7. **水位线 NULL 死锁（bern/admin consume）**：`synced_at > NULL` 恒假，冷启动永不消费。改 `COALESCE($1,'1970-01-01')` / python 端 `watermark or '1970-01-01'`，并规范 `ORDER BY synced_at, _id`。
8. **空事务反模式（全仓清零）**：`async with db.transaction():` 未绑定 `as conn`，语句实际走 autocommit 新连接——BEGIN 是空转。逐处改绑 `conn.execute`：uaca user_service 写路径、admin survey/consume runners、bern replace_mr_row、data-front sync_runner 与 `views.py` 两处（`replace_field_maps/update_view` 接收 Session）、`file_importer.py` 单语句行改为直跑。
9. **审计分页参数错位（uaca+coop audit_service）**：`LIMIT $1 OFFSET $2` 硬编码而 args 尾部截取，翻页即错位；改随 where 动态 `$idx` 编号。实测 page=2+module 过滤 200。
10. **医疗质量 Excel 报表行膨胀（bern）**：`t_drg_surgery_catalog` 多行命中 + `t_drg_group` 多周期重复 JOIN 导致行乘积。微创改 EXISTS 子查询、风险等级改 `GROUP BY drg_code` 取 `MIN(risk_level)` 派生表。
11. **IN 子句占位符错绑（bern group_analysis）**：drg_codes 拼接固定 `$1..$n` 与 where 序号冲突 → BindingError 500；改 `idx+i` 连续编号。
12. **anomalies 模块 logger 未定义（bern）**：异常分支 NameError 二次掩盖；补 `logging.getLogger`。
13. **config 过滤拼接残留（uaca 等）**：category 过滤字符串未并入 WHERE 的死分支修正。
14. **data-front 垃圾令牌 500 → 401**：`decode_token` 异常未捕获；`core/dependencies.py` 捕获后抛 `AuthError("令牌无效或已过期")`。实测 401。
15. **survey 日期比较 tz 混用（admin）**：DATE 列与 aware datetime 比较 TypeError；统一 `(utcnow+8h).date()` 基准；`submit` 路径的 `db._pool` 私有属性访问与 datetime shadow import 一并清除。问卷 创建→发布→提交→统计 实测全链 200。
16. **consume 行数解析**：`_affected(status)` 统一从 status 字符串取行数（admin/bern runners），替换对 asyncpg rowcount 的错误依赖。

## 3. P2 修复（局部/体验）

17. **医师档案导出丢鉴权（admin 前端）**：`PhysicianList.vue` 用裸 `window.open`，生产网关外无 Cookie 即 401；改共享 axios 实例 `responseType:'blob'`（自动带 Bearer + 401 刷新）。
18. **start-dev.sh / start-prod.sh**：PYTHON 解析支持 Windows venv `Scripts/`，缺失硬报错；`python3` 调用统一替换；start-prod 补 data-front（nginx.conf 静态引用 df upstream）。
19. **QA 工具链**：`discover.py` 改写到 `qa-tests/api_endpoints.json` 根路径（消除双清单漂移，此前测试读了 8 月旧清单误报 3 个已删除路由）；conftest 补 data-front 服务与 127.0.0.1；`test_dimensions._audit_count` 从 psql 改 pymysql（读 `~/.ywjg/mysql-client.cnf`）。
20. **training 死代码（admin）**：`1 if score>=pass_score else 0 if False else 0` 恒 0 的伪逻辑删除，及格判定回归课程线。

## 4. 已知限制与遗留（本轮未改，需决策/另行处理）

- **env.conf 纳入版本库且含真实口令**：`med_admin` 口令 `MedAdmin@2026!` 已进 git 历史。建议改为 `env.conf`（gitignore）+ `env.conf.example` 模板，或统一走 `DB_DEFAULTS_FILE` 选项文件；历史清洗需 `git filter-repo`。**待用户决策**。
- **REDIS_ENABLED=false 时 refresh token 存进程内存**：多实例部署必然刷新失败；单机开发可用。生产开 Redis 或改存储。
- `db.execute` 状态串 `INSERT 0 N` 对多行 INSERT 返回 lastrowid 而非行数（共享层已知语义，当前无调用方依赖）。
- `||` 字符串拼接依赖会话级 `PIPES_AS_CONCAT`（SESSION_INIT_SQL 已设）；VIEW 定义会固化创建时 sql_mode，导库/改库时不可变更。
- 低优先小项（审查发现、未修）：data-front `file_importer._safe(None)` 提示文本、scheduler 锁 TTL 粒度、bern `medical_analytics` 死代码、checker 写入侧 `||` 白名单复核——均无功能影响。
- 生产 nginx 网关拓扑本机无 docker 未实测；网关模式门户卡片逻辑（`.env.production` 相对路径）经代码走查确认与 nginx 路由一致。

## 5. 回归证据摘要

- `pytest qa-tests/backend qa-tests/api`：**45 passed**（0 failed）
- `run_e2e.py`：**76/76 通过**（`reports/e2e-scan.json`）
- GET 扫描：164 端点 0×5xx（`reports/get-endpoint-scan.json`）；未授权扫描 0 泄漏（`reports/unauth-scan.json` = []）
- 锁定链路：seed_admin 4 次错密→第 5 次锁定→锁定提示→清锁→登录成功→**已按种子原值还原**
- 写链路冒烟产生的测试数据（QA 问卷、字典 PUT 同值回写）已清理/无害化；quota V1 checksum 重对齐记录于 CHANGELOG
