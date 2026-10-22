# 复核状态台账 · 总控（2026-10-22 复核阶段）

> 阶段目标（复核阶段）：**只复核、只记录，不修改业务代码**。所有缺陷状态以本目录 `status/<unit>.md` 为准，
> 每完成一个单元即刻落盘，会话中断后可从本表接续。修复阶段同样每批落盘：状态回写 + `fix-log/` 留证。
> **复核阶段已全部完成（8/8 单元落盘）。修复阶段进行中：范围经用户确认为"代码可修项全做"，
> 分支 `fix/audit-2026-1022`，每批一 commit；A0（审计上下文收口）已完成，其余按下方队列推进。**

## 状态词表

| 状态 | 含义 |
|---|---|
| 已修✅(工作区) | 未提交改动中已修复且有证据（读码+live 验证确认） |
| 已修✅(A0) / 已修✅(A0 收尾) | 修复阶段 A0 批（审计上下文收口）落地并 live 复验；"收尾"指复核时已判已修、本次闭其残留项 |
| 复核通过 | fix-log 声明已修，本批读码/live 抽查属实 |
| 复核不符 | fix-log 声明已修但现状与声明不符（回归/覆盖），需返工 |
| 未修 | 缺陷仍存在，待修复批处理 |
| 未确认 | 复核发现缺陷不成立或已自然消失 |
| 延后-产品 | 需产品/甲方口径，不可单方面修 |
| 延后-迁移 | 需 DB 迁移/清洗规则先行 |
| 延后-其他批 | 根因在其他单元/共享包 |

## 单元进度与计数（全部落盘）

| 单元 | 条数 | 复核通过/已修 | 部分修复 | 未修 | 复核不符 | 未确认 | 延后 | 台账 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| shared-packages | 36 | 25（含 A0：SHR-017） | — | 11（含 CM-023 转呈 LIKE） | 0 | 0 | 1（SHR-024） | status/shared-packages.md |
| cooperation-main | 32 | 14（含 A0：CM-010） | — | 5 | 0 | 0 | 13（其他批10/产品3） | status/cooperation-main.md |
| administration | 23 | 19 | — | 2（013 新功能/023 P3） | 0 | 0 | 0（016/018 归产品口径已计入未修列外，见台账） | status/administration.md |
| uaca-pre | 39 | 26 | 6 | 5 | 0 | 0 | 2（产品1/迁移1） | status/uaca-pre.md |
| quota | 30 | 0 | — | 24 | 0 | 2（027/030） | 4（产品3/迁移1） | status/quota.md |
| bern-drg | 23 | 0 | — | 22 | 0 | 0 | 1（产品） | status/bern-drg.md |
| data-front | 33 | 1（DF-028 共享层） | — | 30 | 0 | 0 | 2（产品1/迁移1） | status/data-front.md |
| infra | 31 | 1（INFRA-017） | — | 30 | 0 | 0 | 0 | status/infra.md |
| **合计** | **247** | **86** | **6** | **129** | **0** | **2** | **23+** | |

## 修复阶段优先级队列

> 状态：**修复阶段进行中**。① ②（审计上下文收口 A0）已于 2026-10-22 15:41 完成并 live 复验，
> 落点与证据见 `fix-log/audit-context-A0-fix.md`；其余批次按队列推进。

1. **（已完成·A0）回归项**：CM-010 —— B3 重建 `public.sp_audit_log` 覆盖掉 B2 修复：现体不写 request_url/method，且改读 @app_role/@app_user_agent，导致 cooperation-main 应用层 @app_url/@app_method/@app_ua/@app_user_role 无消费方（仅 request_ip 生效）。修法落地：新增共享 `packages/shared-python/ywjg_common/audit_context.py`（8 个会话变量的唯一命名权威 + 请求中间件），六服务分发逐字相同的 `V*__unify_audit_context.sql` 重建 `sp_audit_log` 补齐 url/method，各服务本地/重复实现（uaca `core/audit_context.py`、cooperation `_set_request_context`）删除。
2. **（已完成·A0）工作区新隐患**：`packages/shared-python/ywjg_common/database.py` `_CTX_VARS` 未复位 @app_ip/@app_user_agent/@app_role（连接池串号，审计行写错 IP/角色）——已与第 1 项合并修：`_CTX_VARS` 引用 `audit_context.AUDIT_CONTEXT_VARS`，`set_user_context` 一条 SET 写满八项（缺项显式 NULL），`transaction()` 退出全量复位；单测断言"写入清单=复位清单"。
3. **uaca-pre 收尾（B3）**：UACA-005 软删同名重建 500、UACA-015 占位密钥、UACA-022 登录枚举侧信道等 5 未修 + 6 部分修复；补写 fix-log/uaca-pre-fix.md；清理 qa1022v_* 残留数据。
4. **共享层转呈**：audit_service user_name LIKE 通配符转义（CM-023 转呈）；Portal.vue SSO_LOGOUT 发送侧 + interval 停发（B1 声明归 B2 未兑现）；CM-006/027/028（B1 未兑现，仍未修）。
5. **B5 quota**：24 未修，含 QUOTA-001（live 仍 500，错因转 1064 LIMIT 绑字符串）、002（$1 共用致 PF014 静默错值——症状掩盖型，最危险）、003 导出契约、004 部门 PUT 500。
6. **B6 bern-drg**：22 未修，P0 两条：001 anomalies int() 崩溃、002 假 404 真写库（先写后校验）；drg 库六表空，灌数据即爆发。
7. **B7 data-front**：30 未修，P0 三条原样：DF-001 大写标识符白名单、DF-002 水位漏数、DF-003 导入假成功。
8. **B8 infra**：30 未修，P0 三条：INFRA-001/002 compose env_file+网络、INFRA-003 nginx rewrite 顺序；INFRA-005 env.conf 口令在仓（行命中确认，未回显）。
9. **零散**：ADMIN-006 前端码表缺 `training:question:manage`（转 uaca V4 迁移补种）；ADMIN-013（新功能，产品排期）；ADMIN-023、physicians/export 扫描器误报（登记关闭）。

## 延后/关闭类登记（不当前修）

- 产品口径：QUOTA-017/019/020、BERNDRG-020、DF-021、CM-015/017/022(半)/024、ADMIN-016/018、UACA 1 条。
- 迁移先行：QUOTA-013、DF-029（df_batch 索引部分证伪）、ADMIN-018（唯一键撞存量重复）。
- 未确认（缺陷不成立）：QUOTA-027/030；UACA 触发面消失 0 条。
- 误报关闭：get-endpoint-scan "physicians/export 200 非 JSON" = xlsx 二进制，属扫描器断言缺陷（归 B8 扫描器侧）。
- fix-log 漏登补记：ADMIN-020（实际已修）、SHR-024（B3/V3 实质覆盖，待认领）。

## 已知工作区事实

- 六后端 8001/8002/8003/8004/8006/8007 均在线（/docs 200）。
- `reports/unauth-scan.json`=`[]`；`reports/get-endpoint-scan.json` 剩 1 条（已判误报）。
- fix-log 已有：administration / cooperation-main / shared-packages；uaca-pre 改动完成度 26/39 已修+6 部分，**fix-log 未写**。
- 本目录（status/）为复核阶段唯一权威台账；ARGUS.md 计数与 8 份单元台账一致。
