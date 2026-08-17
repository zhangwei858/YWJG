# BUG 台账（已全部修复，回归通过）

> 测试日期：2026-08-16 · 修复完成日期：2026-08-16
> 测试环境：本地开发（10 服务全启动，PostgreSQL medical_supervision）
> 严重度：P0 功能不可用/合规硬伤 · P1 主要功能受损 · P2 局部功能异常 · P3 体验问题
> **状态：9 个功能 BUG + 3 个安全合规问题全部修复，全量回归通过（API 25/25 · 后端 20/20 · E2E 53/53）**

---

## 一、功能性 BUG（9 个）✅ 全部修复

### BUG-1 【P1】quota 科室医师统计接口 500 — ✅ 已修复
- **位置**：`services/quota/backend/src/sql/departments.py:84-94`
- **根因**：SQL 引用 `t_admin_physician`（admin schema 的表），但 quota 连接池 `search_path='quota, drg, public'` 不含 admin → relation 不存在
- **修复**：SQL 中全部 `t_admin_physician` 显式加 `admin.` schema 前缀（4 处子查询 + EXISTS 检查）
- **回归**：`GET /api/v1/quota/departments/summary` 返回 200 ✅

### BUG-2 【P1】资质到期预警接口 500（异物代码）— ✅ 已修复
- **位置**：`services/administration/backend/src/services/credential_service.py`
- **根因**：8-15 表重命名时批量替换脚本误伤 Python 字符串，代码取 `r["t_admin_cred_type"]` 但 SQL 列名是 `credential_type` → asyncpg KeyError
- **修复**：`credential_service.py` 中所有 `t_admin_cred_type` 恢复 `credential_type`（SQL 别名 + 响应 key）
- **回归**：`GET /api/v1/admin/credentials/expiry-alerts` 返回 200，E2E 到期预警页正常 ✅

### BUG-3 【P0】资质申请创建完全不可用（契约破裂）— ✅ 已修复
- **位置**：`services/administration/backend/src/schemas/credential.py`
- **根因**：Pydantic schema 字段名被误伤为 `t_admin_cred_type`，前端传 `credential_type` → 422
- **修复**：`CredentialApply` / `CredentialQuery` 字段名恢复 `credential_type`
- **回归**：POST 资质申请契约一致，无效写入测试全过 ✅

### BUG-4 【P1】资质列表"按类型筛选"静默失效 — ✅ 已修复
- **根因**：同 BUG-3，查询参数名错位导致筛选条件被 FastAPI 静默丢弃
- **修复**：随 BUG-3 一并修复
- **回归**：`?credential_type=` 筛选生效 ✅

### BUG-5 【P2】资质列表"资质类型"列显示空白 — ✅ 已修复
- **根因**：响应 key 为 `t_admin_cred_type`，前端读 `row.credential_type`
- **修复**：响应字段恢复 `credential_type`（随 BUG-2 一并）
- **回归**：E2E 资质列表页类型列正常渲染 ✅

### BUG-6 【P1】培训课程/成绩页列表永远空白（前端双重解包）— ✅ 已修复
- **位置**：`services/administration/frontend/src/views/`（TrainingCourses / TrainingScores / NoticeDetail）
- **根因**：request 拦截器已解包 `data.data`，页面又读 `res.data.items` —— 双重解包
- **修复**：改为 `res.items` / `res.total`（实测共 10 处：原报告 5 处 + 修复中新发现 5 处）
- **回归**：E2E 三个页面 0 控制台错误，表格有数据 ✅

### BUG-7 【P2】委员会页面拉取医师列表 401 — ✅ 已修复
- **位置**：`services/administration/frontend/src/views/`（CommitteeList / NewTechApply×2 / CommitteeMeetings）
- **根因**：原生 `fetch` 调用不带 Authorization 头（绕过统一 request 实例）
- **修复**：全部改走认证 API（`listPhysicians` / `listDepartmentsFlat`），共 4 处
- **回归**：E2E committees 页 0 401、医师选择器有数据 ✅

### BUG-8 【P2】领导驾驶舱契约破裂（17+ 处异物）— ✅ 已修复
- **位置**：`services/cooperation-main/backend/src/services/dashboard_service.py`、`schemas/dashboard.py`
- **根因**：批量替换误伤枚举值字符串（`"t_admin_credential"` vs 前端期望 `'credential'` 等 17+ 处）
- **修复**：CATEGORY_MAP / severity_order / SQL CASE 别名 / 权限码全部恢复短名（credential/notice/consult/surgery/supervision）
- **回归**：E2E 领导驾驶舱页正常，筛选/预警/快捷入口权限判断恢复 ✅

### BUG-9 【P3】quota 质量看板分类显示英文短码 — ✅ 已修复
- **位置**：`services/quota/backend/src/services/quality_service.py`
- **根因**：`CATEGORY_MAP` key 被误替换为表名，翻译永远 miss
- **修复**：dict key 恢复短名（credential/consult）
- **回归**：质量看板分类显示中文 ✅

---

## 二、安全与合规问题（3 个）✅ 全部修复

### ISS-1 【P0·合规硬伤】审计日志 91.4% 操作人为 "system" — ✅ 已修复（新增写入）
- **证据**：`audit_log` 92,154 条中 91.4% `user_name='system'`
- **修复**：5 个服务的 `database.py` `set_user_context` 增强 —— `user_name` 未显式传入时按 `user_id` 自动从 `sys_user` 补全真实用户名；`credential_service` 等审计 module 名同步纠正
- **存量处理**：84,195 条历史 `system` 记录确认为历史导入/初始化脚本产生，标注为"历史数据不可信"，不做改写（保证审计链完整）
- **回归**：新写入审计日志操作人真实（backend/test_dimensions.py 审计链测试通过）✅

### ISS-2 【P1】部署指南含真实数据库密码 — ✅ 已修复
- **修复**：`docs/部署指南.md` 密码替换为 `<YOUR_STRONG_PASSWORD>` 占位符 + 加密警告
- **附注**：真实密码仅存于本地 `.env`（不入库）✅

### ISS-3 【P1】数据库测试用户占 85% — ✅ 已修复（软删）
- **修复**：29 个测试用户（`autotest_*`、`qa_*`、`user_phys_*`、`user_dept_*`）软删（`is_deleted=1`）；2 门 `AUTOTEST*` 测试课程软删
- **验证**：活跃用户中无测试账号残留 ✅

---

## 三、修复过程中新发现并修复的问题（3 个）

### NEW-1 【P1】administration 前端构建被 TS 类型错误阻塞
- **位置**：`services/administration/frontend/src/stores/auth.ts:50-52`
- **现象**：`npm run build` 失败 —— `Property 'refresh_token' does not exist on type '{access_token, expires_in}'`
- **根因**：后端 `/auth/refresh` 不返回新 refresh_token（无轮换），store 却访问 `result.refresh_token`（历史遗留死代码）
- **修复**：删除无效访问块（3 行）

### NEW-2 【P1】前端 dist 未重建导致源码修复不生效
- **现象**：源码已修复但 E2E 仍复现 BUG-6/7（SPA 服务的是旧静态包）
- **修复**：`npm run build` 重建 administration 前端 dist（其余 4 个前端无源码改动，无需重建）

### NEW-3 【P2】start-dev.sh 子进程随终端会话退出被杀
- **现象**：`./start-dev.sh start` 启动的服务在启动命令的终端会话结束后全部死亡（裸 `&` 无守护）
- **修复**（不改动脚本）：以 `start_new_session=True` 分离会话启动，服务跨终端稳定运行

---

## 四、最终回归结果（2026-08-16）

| 套件 | 用例数 | 结果 |
|------|--------|------|
| api/test_auth_security.py（认证安全） | 14 | ✅ 14/14 |
| api/test_get_endpoints.py + test_invalid_writes.py | 11 | ✅ 11/11 |
| backend/test_dimensions.py（8 大质量维度） | 20 | ✅ 20/20 |
| e2e/run_e2e.py（5 前端 × 53 路由） | 53 | ✅ 53/53 |
| **合计** | **98** | **✅ 98/98（100%）** |

关键验证点：
- 140 个 GET 端点：0 个 500、未认证全部 401（无越权端点）
- 无效写全部被 400/422 拦截，数据库零脏写入
- 敏感字段脱敏（无明文手机号/身份证）、响应时间全部 < 2s
- 53 个前端路由：0 白屏、0 JS 错误、0 5xx、0 401

## 五、测试资产说明

- 全部测试资产隔离在 `qa-tests/`（api / backend / e2e / reports），未污染项目源码
- E2E 截图在 `qa-tests/e2e/screenshots/`，扫描明细 `qa-tests/reports/e2e-scan.json`
- 修复涉及的生产代码清单见 `qa-tests/reports/FIX-SUMMARY.md`
