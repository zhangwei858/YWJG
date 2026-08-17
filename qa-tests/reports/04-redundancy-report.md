# 04 · 冗余 / 异物 / 生产污染残留审查报告

> 审查日期：2026-08-16 · 方式：文件系统扫描 + git 状态核查 + 数据库实查 + 源码静态分析
> 用户要求：罗列历史测试残留、代码书写异物、无效与污染生产环境的内容，**供后续删除决策**
> 结论先行：**最大污染源不是测试残留，而是 8-15 表重命名批量替换留下的 81 处异物代码（已致 8 个 BUG）+ 34 个用户中 29 个测试账号**

---

## 一、删除决策总表（按处置建议分组）

### A 组 · 建议直接删除（测试残留 / 缓存，无保留价值）

| # | 项 | 位置 | 体量 | 性质 |
|---|---|---|---|---|
| A1 | `.pytest_cache/` | 项目根 | 24K | 原测试文件已删，缓存残骸（内含 `lastfailed`/`nodeids` 指向已不存在的用例） |
| A2 | `.vite/` | 项目根 | 8K | Vite 构建缓存，应进 .gitignore 而非留工作区 |
| A3 | `qa-tests/`（本次） | 项目根 | ~200M（含 Playwright 浏览器） | 本次测试资产。**报告确认后可整体删除或保留**；其中 `.playwright-browsers/` 占 99% 体积 |

### B 组 · 数据库测试数据（上线前必须清理）

| # | 项 | 实查证据 | 处置建议 |
|---|---|---|---|
| B1 | 29 个测试用户（占 34 个用户的 85%） | `autotest_u1/au1`（8-15 活跃）、`qa_walker`、`user_phys_0001~0020`（20 个）、`user_dept_*`（5 个）+ `user_dept_head` | `UPDATE ... SET is_deleted=1 WHERE username ~ '^(autotest_|qa_|user_phys_|user_dept_)'` 或硬删 |
| B2 | `[AUTO-TEST]课程` 等测试业务数据 | `course_code='AUTOTEST_C1'` | 同批清理 |
| B3 | 91.4% 审计日志 user_name='system'（ISS-1） | 84,195/92,154 条 | 不可删（审计留痕），但需修复写入链 + 存量标注不可信 |

### C 组 · 代码异物（批量替换误伤，功能性 BUG 根因，**修不是删**）

| # | 项 | 范围 | 后果 |
|---|---|---|---|
| C1 | Python 字符串/枚举值被误替换为 `t_admin_*` 表名 | **58 个文件**含 t_admin_ 字符串，其中**约 81 处**处于非 SQL 上下文（Pydantic 字段名、枚举值、dict key、响应别名） | 直接造成 BUG-2/3/4/5/8/9（含 P0 的资质申请不可用）。典型：后端期望 `t_admin_cred_type` vs 前端全线 `credential_type` |
| C2 | 死 SQL 常量风险点 | `sql/credentials.py` 仅 2 常量均被引用，**当前无死代码** | 无需处理（核查结论，非问题） |

> C1 的处置不是删除而是**逆向恢复**：把非 SQL 上下文的 `t_admin_cred*` / `t_admin_notice` / `t_admin_consult` 等恢复为 `credential` / `notice` / `consult` 短名。SQL 中的表引用（`FROM t_admin_physician`）是合法的，不能误伤。

### D 组 · 仓库卫生（不删，但要处置）

| # | 项 | 现状 | 风险/建议 |
|---|---|---|---|
| D1 | **94 个修改 + 27 个删除未提交** | git 工作区大量 M/D（8-15 批量替换产物，含全部异物代码） | 修复 BUG 前建议先提交一版"现状快照"，否则修复与异物混在一个 diff 里无法回溯 |
| D2 | 11 个未跟踪项 | `start-dev.sh`、`start-prod.sh`、`services/spa_server.py`、`docs/部署指南.md`、`市场调研/`、`归档文件/`、`资料库/`、`第三方数据对接规范.xlsx`、`qa-tests/`、`.vite/` | 功能性脚本（start-dev/spa_server）建议入库；业务资料目录建议移出仓库或入 .gitignore |
| D3 | `docs/部署指南.md` 含真实密码 | `'MedAdmin@2026!'`（ISS-2） | 改占位符后再入库，**严禁 git add 原文** |
| D4 | 根目录已删的旧文档 | `medical-supervision-设计书.md`、`说明书.md` 等 27 个 D 状态 | 确认废弃后正常提交删除 |

### E 组 · 结构性冗余（评估后定，非必删）

| # | 项 | 观察 | 评估 |
|---|---|---|---|
| E1 | 5 份 `requirements.txt`（每服务一份） | 内容高度重叠（fastapi/uvicorn/pydantic 等） | **微服务规范做法，不算冗余**，保留 |
| E2 | `services/.venv` 用 Python 3.14 | project_rules 要求 3.11+，3.14 满足下限但属前沿版本 | 提示项：依赖兼容性风险自担，非异物 |
| E3 | `services/spa_server.py`（244 行，纯标准库） | 自写静态服务器 + API 代理，5 个前端共用 | 无第三方依赖的轻量方案，**有效代码非异物**，但未跟踪状态应入库 |

## 二、"污染生产环境"专项结论

| 检查项 | 结论 |
|---|---|
| 源码中的硬编码测试开关 / debug 后门 | 未发现 |
| 源码中的硬编码密码/密钥 | 未发现（密码问题仅存在于 docs/部署指南.md，D3） |
| 测试文件混入 services/ 源码树 | 无（原测试已删净，只剩根目录缓存 A1） |
| 数据库测试数据 | **有，29 用户 + AUTOTEST 课程（B1/B2），上线前必清** |
| 生产启动脚本混入测试逻辑 | 无（start-dev.sh / start-prod.sh 分离清晰） |

## 三、处置优先级建议

1. **先提交现状快照**（D1）——否则后续任何修复都和异物混在一起
2. **修复 C1 异物代码**（81 处，直接对应 BUG-2~9，含 P0）——这是"异物"里唯一造成功能损伤的
3. **脱敏 D3**，再处理 D2 入库/隔离
4. **上线前清 B1/B2 数据库测试数据**
5. **删除 A1/A2**，A3 按你对报告的取舍决定
6. E 组全部保留（核查后确认非冗余）

## 四、审查方法与可复验命令

```bash
# 异物代码面
grep -rn "t_admin_cred\|t_admin_credential\|t_admin_notice\|t_admin_consult" \
  services/*/backend/src --include="*.py" | grep -vE "FROM|JOIN|INSERT INTO|UPDATE |DELETE FROM|__tablename__|table"
# git 卫生
git status --porcelain | awk '{print $1}' | sort | uniq -c
# 数据库测试用户（psql）
SELECT username FROM auth.t_auth_user WHERE username ~ '^(autotest_|qa_|user_phys_|user_dept_)';
```
