# 审计汇总与修复总账（2026-10-22）

> 审计基线：master @ 50eca8b · MySQL 五库 · 6 服务本地运行中
> 各单元明细见同目录 `<unit>.md`；修复记录见 `fix-log/`。

## 一、审计结果

| 单元 | 总数 | P0 | P1 | P2 | P3 |
|---|---:|---:|---:|---:|---:|
| cooperation-main | 32 | 2 | 5 | 16 | 9 |
| uaca-pre | 39 | 4 | 11 | 18 | 6 |
| administration | 23 | 6 | 12 | 4 | 1 |
| quota | 30 | 4 | 8 | 9 | 9 |
| bern-drg | 23 | 2 | 9 | 9 | 3 |
| data-front | 33 | 3 | 11 | 12 | 7 |
| shared-packages | 36 | 1 | 11 | 15 | 9 |
| infra | 31 | 3 | 9 | 14 | 5 |
| **合计** | **247** | **25** | **76** | **97** | **49** |

## 二、跨单元同根因（修一处生效）

- R1 `/auth/me` 取不存在列 `org_logo_url` → SHR-001 = CM-001（×6 机构用户登录 500）
- R2 审计日志泄漏 `password_hash`/PII 密文 → CM-002 = UACA-001 = SHR-007
- R3 审计 `end_date` 当天查不到 → SHR-018 = CM-003
- R4 登出黑名单死代码/refresh 竞态/内存降级 → SHR-002/003/005/011/012
- R5 登录失败计数非原子 → SHR-004 = UACA-007
- R6 SSO postMessage 无 origin 校验 → SHR-010 = UACA-014 = CM 对应项
- R7 权限点未播种 sys_permission 仅 6 条 df:* → UACA-004 = ADMIN-006
- R8 ods_ba 触发 MySQL 8126 行上限（本机 innodb_strict_mode=ON 无法建表，DF 环境）→ 迁移基线结构性缺陷

## 三、P0 修复队列（第一批必须全清）

1. R1 shr auth_service org_logo_url（SHR-001）
2. R2 审计脱敏（触发器 + 查询白名单 + 历史清洗迁移）（SHR-007）
3. CM-004 dashboard `/overview?dept_id` 500
4. ADMIN-001 MDT 审批状态死锁 · ADMIN-004 投诉转办主表不动 · ADMIN-005 问卷无发布接口
5. ADMIN-002 医师创建 org_id 错位 · ADMIN-003 导出越权
6. R7 权限播种（uaca 迁移 + 码表对齐）
7. UACA-002 多机构隔离 · UACA-003 update_user 幽灵 404
8. QUOTA-001/002 占位符错位 500 · QUOTA-003 导出契约 · QUOTA-004 PUT 部门 500
9. BERNDRG-001 anomalies int() 500 · BERNDRG-002 假 404 真写库
10. DF-001 大写标识符白名单 · DF-002 水位漏数 · DF-003 导入假成功
11. INFRA-001/002 生产 compose env_file+网络 · INFRA-003 网关静态资源 rewrite 顺序 · INFRA-005 真实口令入仓

## 四、修复批次与纪律

| 批 | 范围 | 验证 |
|---|---|---|
| B1 | `packages/shared-python` + `packages/shared`（R1-R7 + SHR 批） | pytest qa-tests + 各服务 /auth/me + 登录冒烟 |
| B2 | cooperation-main（CM-004 等） | 专属 curl + pytest |
| B3 | uaca-pre | 专属 curl + pytest |
| B4 | administration | 专属 curl + pytest |
| B5 | quota | 专属 curl + pytest |
| B6 | bern-drg | 专属 curl + pytest |
| B7 | data-front | 专属 curl + pytest |
| B8 | infra（脚本/compose/nginx/备份/文档） | bash -n / nginx -t(如可用) / 静态回归 |

纪律：
- 修复前先复核缺陷仍存在；不成立的记"未确认"。
- 每个单元一个 fix-log `<unit>-fix.md`（改动文件+验证证据）；最终由主会话汇总登记 `CHANGELOG-AI.md`。
- 只改本单元目录 + 对应 `db/migration`；**共享包只归 B1 批**。
- 业务码表/权限种子涉及迁移：新增 `V{n}__*.sql`，不改历史版本。
- 已应用迁移的校验和不可触碰；新增迁移允许。
