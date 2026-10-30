# B9 收口修复记录（2026-10-24，零散项与收尾登记）

执行者：修复子代理 · 分支 `fix/audit-2026-1022` · 范围：共享前端 CSV helper、administration 通知已阅、
uaca-pre 权限播种核验、QA 扫描器假阳性豁免，以及各单元台账收尾。
验证基线：六后端在线（8001/8002/8003/8004/8006/8007）、MySQL 3308、`user_admin` token。
测试数据：`QAB9_` 前缀 + 通知 id 临时行，收尾真表重算残留 0。

## 一、BERNDRG-032 / ADMIN-024 / QUOTA-035 / UACA-040：CSV 导出收敛为共享 helper

**根因**：`utils/export.ts` 在五个 SPA 各存一份。bern-drg（BERNDRG-017）与 cooperation-main（CM-031）
已补 `= + - @` 公式注入防护，administration / quota / uaca-pre 三份副本仍是裸转义——
用户可控文本以 `=` 开头时会被 Excel 当公式执行。

**改动**：
- 新增 `packages/shared/src/utils/export.ts`：BOM + CRLF + 引号/逗号/换行转义 + `/^[=+\-@]/` 前置 `'`。
- `packages/shared/package.json` 增 `"./export": "./src/utils/export.ts"`。
- 五个 SPA 的 `src/utils/export.ts` 统一改为 `export * from '@ywjg/shared/export'`
  （bern-drg / cooperation-main / quota / uaca-pre / administration），删除四份重复实现。
- 调用方不变的 7 个视图继续从 `@/utils/export` 消费，无感切换。

**验证（`.logs/qa/b9_verify.mjs` CSV-1~12）**：TypeScript 转译后执行真函数，不是字符串匹配——
`=1+1`→`'=1+1`、`+1/-1/@cmd|x` 同样加护、`a,b`→`"a,b"`、`say "hi"`→`"say ""hi"""`、
`1000.50` 不动、`=SUM(A1,A2)`→`"'=SUM(A1,A2)"`；`exportToCsv` 以桩 Blob/document 跑真流程，
断言 BOM 开头、CRLF 分行、`"'=SUM(A1,A2)","a,b"` 行、文件名补 `.csv`、Blob MIME 与 URL 回收。
五个 wrapper 逐个在 Node 里按 CJS 解析，确认只 re-export 共享实现且 `exportToCsv/escapeCell` 可调用。
六份 SPA `vue-tsc --noEmit` 全部 exit=0 且零输出。

## 二、ADMIN-006 / T-1：`training:question:manage` 播种残留关闭

**原待办**：B4 前端码表已对齐，但 uaca-pre V4 的 111 码早于该码诞生，唯一缺 `training:question:manage`，
非 admin 的题库管理者永久拿不到答案可见权。

**现状核验（live）**：
- `public.schema_migrations_uaca_pre` = 1,2,3,4,5,**6**（V6 已应用）。
- `sys_permission` = 112 行，`training:question:manage` 存在且 `is_deleted=0`。
- `sys_role_permission` 已把该码绑定内置 `admin` 角色。
- 脚本重扫：administration 后端 `require_permission` 全集、前端权限码全集均 ⊆ 已播种 112 码，差集 0；
  后端仍消费该码（`training.py` 的答案可见判定），播种后非 admin 角色可按需授予。

结论：T-1 关闭，ADMIN-006 由"复核通过(前端部分)"升级为已修（播种残留由 V6 兑现，B9 live 复核）。

## 三、ADMIN-023：已阅记录软删后重新标记可复活

**根因**：`notice_service.mark_read` 用 `INSERT IGNORE`，唯一键命中软删行时什么都不做；
已阅统计只读 `is_deleted=0`，用户重新打开通知也永远不出现在已阅列表，`read_count` 也不再增加。

**改动**（`services/administration/backend/src/services/notice_service.py`）：
1. 先 `UPDATE ... SET is_deleted=0, read_at=NOW(3) WHERE notice_id=? AND user_id=? AND is_deleted=1`；
2. 未命中再 `INSERT IGNORE`（并发首读时唯一键兜底）；
3. 仅上述两段之一真实命中时 `read_count + 1`，重复标记幂等。

**关键坑（本轮复验抓出）**：共享连接池启用 `CLIENT.FOUND_ROWS`（SHR-009），
`INSERT ... ON DUPLICATE KEY UPDATE` 在"值未变化"时也返回 1，第一版按影响行数判重会把重复已阅再计一次
（首轮 harness ADMIN023-4/8/10 实测 read_count 1→2→3→4）。因此复活语句必须带 `is_deleted=1` 条件，
插入用 `INSERT IGNORE` 的 0/1 语义，不能用 ON DUPLICATE 的 rowcount。

**验证（live，`.logs/qa/b9_verify.mjs` ADMIN023-0~11）**：
创建已发布通知 → 首读 200 且 `read_count=1`、read 行 `is_deleted=0` → 重复读后仍 1 →
SQL 置 `is_deleted=1` 后 read-stats=0/readers=[] → 再读后行复活、`read_at` 刷新、`read_count=2`、
read-stats=1 且 user_id=9002 → 再重复读仍 2。结束时删除探针通知与已阅行，真表重算残留 0。

## 四、T-2：GET 扫描器把 xlsx 下载判成"200 非 JSON"的假阳性

**改动**（`qa-tests/api/test_get_endpoints.py`）：新增 `DOWNLOAD_CONTENT_TYPES` 与
`is_download_response()`，按 `Content-Type`（xlsx/xls/pdf/zip/octet-stream/csv）或
`Content-Disposition: attachment` 豁免 JSON 结构校验；5xx 与堆栈泄露检查不变。

**验证（复用既有扫描套件，非新建）**：`pytest api/test_get_endpoints.py -q` → **1 passed**；
`reports/get-endpoint-scan.json` 独立重算：`total=164 / ok=164 / errors_5xx=0 / structure_issues=0 / problems=[]`，
`/admin/physicians/export` 不再是问题项（改前 1 条）。误报关闭，不计入 administration 缺陷。

## 五、ADMIN-013 / T-3：职称变更审批闭环转产品排期

核实：`api/v1/physicians.py` 仍只有 `POST /{id}/title-change`，无列表/审批端点；
`create_title_change` 只写 `status=0` 日志。补齐需要产品先定"审批角色 + 权限码 + 通过后回写哪些职称字段"，
不是可单方面落地的缺陷修复。本批**不改代码**，状态转 `延后-产品`。

## 六、T-7：ADMIN-020 fix-log 补登

ADMIN-020（培训模块事务缺 `set_user_context`）实际已修但 B4 fix-log 未登记；
本批在 `fix-log/administration-fix.md` 末尾补登 8 处 `set_user_context` 落点，避免后续误判未修。

## 七、验证汇总

| 项 | 命令 | 结果 |
|---|---|---|
| B9 harness | `node .logs/qa/b9_verify.mjs` | **PASS=52 FAIL=0 SKIP=0** |
| 单元测试 | `pytest qa-tests/unit -q` | **250 passed** |
| SPA 类型检查 | `vue-tsc --noEmit` ×6 | 六份均 **exit=0、零输出** |
| GET 扫描器 | `pytest api/test_get_endpoints.py -q` | **1 passed**；报告 164/164 无问题 |
| 真表重算 | MySQL 3308 SELECT | 探针通知/已阅行残留 0；V6 版本与权限行逐项核对 |

## 八、环境遗留与教训

- **Windows uvicorn 孤儿进程**：定向重启 administration 后，旧树的 `multiprocessing-fork` 子进程仍存活并
  继续服务同端口旧代码，导致首轮复验"代码已改但行为未变"。按命令行整树清理旧子进程后复验通过。
  后续任何"源码已改、live 未变"先查 `--multiprocessing-fork` 孤儿（`restart-backends.sh` 注释同源）。
- 本批无 DDL、无迁移新增；V6 为 B3 已有迁移，B9 仅做应用状态与播种结果的 live 复核。

## 九、改动文件

- `packages/shared/src/utils/export.ts`（新建）、`packages/shared/package.json`
- `services/{bern-drg,cooperation-main,quota,uaca-pre,administration}/frontend/src/utils/export.ts`
- `services/administration/backend/src/services/notice_service.py`
- `qa-tests/api/test_get_endpoints.py`
- 台账：`status/{administration,bern-drg,quota,uaca-pre,ARGUS}.md`、`fix-log/{b9-fix,administration-fix}.md`
- `CHANGELOG-AI.md`
