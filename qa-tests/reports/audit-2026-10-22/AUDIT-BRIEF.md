# YWJG 全量代码审计 · 统一简报（2026-10-22）

## 环境（已就绪）

- 仓库：`/Users/aden/PycharmProjects/aden-zw/Claudezw/YWJG`，分支 `master` @ `50eca8b`
- 后端正在运行（uvicorn，reload）：
  - cooperation-main `http://127.0.0.1:8001`
  - uaca-pre `http://127.0.0.1:8002`
  - quota `http://127.0.0.1:8003`
  - administration `http://127.0.0.1:8004`
  - bern-drg `http://127.0.0.1:8006`
  - data-front `http://127.0.0.1:8007`
- 前端 SPA 正在运行：3001/3002/3003/3004/3006/3007
- MySQL 8.0：`127.0.0.1:3306`，应用账号 `med_admin / MedAdmin@2026!`，库 `public/admin/quota/drg/datafront`
- Python：`services/.venv/bin/python`（已装 aiomysql/PyMySQL 等全量依赖）
- 登录账号：`user_admin / Admin@2026!`（role=admin）
  - 取 token：
    ```bash
    curl -s -X POST http://127.0.0.1:8001/api/v1/cooperation/auth/login \
      -H 'Content-Type: application/json' \
      -d '{"username":"user_admin","password":"Admin@2026!"}'
    ```
  - 所有服务共用该 JWT（RS256，各服务 secrets/ 下公钥）
- 日志：`.logs/dev/<service>-backend.log`
- 基线测试：`services/.venv/bin/python -m pytest qa-tests/api qa-tests/backend -q` → 44 passed / 1 failed（test_dimensions 用 root 无密码连库，测试自身 bug）

## 审计产出要求

每个审计单元输出到 `qa-tests/reports/audit-2026-10-22/<unit>.md`，结构：

```markdown
# <unit> 审计报告
## 概览
- 发现总数 / P0 / P1 / P2 / P3
## 缺陷清单
### <UNIT>-001 【P1】标题
- 位置：`path:line`
- 现象/触发条件：
- 根因：
- 证据：（命令/请求/响应/代码片段，必须可复现）
- 修复建议：
- 置信度：高/中
```

## 硬性规则

1. **只报可验证的真实缺陷**，不报风格、命名、注释、格式化问题。
2. 每条必须有精确 `文件:行号` 和可复现证据（静态调用链或真实请求响应）。
3. 禁止重复：同一根因在多个文件出现，合并为一条并列出所有位置。
4. 按严重度排序：
   - P0：功能不可用、数据错误/丢失、越权、SQL 注入、认证绕过
   - P1：主要功能受损、事务/并发错误、契约破裂、异常 500
   - P2：局部功能异常、边界条件、错误处理缺失、性能隐患
   - P3：低危隐患、可维护性导致的实际风险
5. 目标每个单元 **≥20 条**。若确实不足 20 条，补"技术债/隐患"小节并注明"非缺陷"。
6. **只读审计，禁止修改业务代码**（可以在 `/tmp` 写脚本、发请求、查库）。
7. 不要运行 `git checkout/clean/reset`，不要动未跟踪文件。

## 重点方向（按单元取舍）

- 接口层：路径/参数/响应契约与前端调用是否一致；状态码；空值与分页；越权 IDOR；未认证访问。
- SQL：表名/列名拼写、跨库限定、参数化、N+1、深分页、事务边界、`async with db.transaction()` 是否绑定 conn、异常回滚。
- 业务逻辑：状态机、幂等、并发、软删除过滤、时间/时区、金额精度、统计口径。
- 认证：JWT 校验、refresh 轮换/吊销、锁定计数、密码过期、权限码。
- 前端：`request` 拦截器解包契约、401 处理、SSR/路由守卫、内存泄漏（监听器/ECharts dispose）、XSS（v-html）、敏感信息。
- 共享包：被 6 个服务复用的代码，缺陷影响面 ×6。
- 基础设施：启动脚本、nginx、compose、CI、备份/恢复、迁移 Runner、QA 脚本。
