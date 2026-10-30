# 迁移批（M1）修复留证 · 2026-10-24

> 分支 `fix/audit-2026-1022`。范围：五个"延后-迁移"项（QUOTA-013 / BERNDRG-030 / UACA-034 / DF-029 / ADMIN-018）
> + 复验中新登记并同批修的 ADMIN-025（部门写接口迁移面回归）。
> 判定纪律：期望值一律由库内数据独立算出，不写死常量；写操作探针全部回收。
> harness：`.logs/qa/m1_verify.mjs`（Node，mysql2 + live HTTP），**31 PASS / 0 FAIL**。

## 一、BERNDRG-030 · 软删病案进入统计口径

**根因**：`drg.v_drg_mr_wide` 暴露 `mr.is_deleted` 但从不按它过滤；下游 `medical_record_fact`
与 quota / bern-drg 全部统计口径都经该视图取数，一条软删病案被计入出院人次、例均费用、病组例数等约 24 个服务点。

**修法**：新增 `services/bern-drg/backend/db/migration/V5__drg_mr_wide_exclude_deleted.sql`（已应用，历史版本第 5 版）。
MySQL 不支持对带 WHERE 的旧视图做 `CREATE OR REPLACE VIEW ... WHERE` 外层包裹（自引用），故整段重写视图体：
主体 SELECT 与 V1 逐字一致，仅末尾追加 `WHERE COALESCE(mr.is_deleted,0) = 0`；三个子查询
（诊断/手术/费用）各自的 `COALESCE(is_deleted,0)=0` 保持原样。

**live 证据**（`m1_verify.mjs` 段 A）：

| 断言 | 实测 |
|---|---|
| 030a 视图剔除软删病案 | 软删探针 id=960010 在视图内 **0 行** |
| 030b `medical_record_fact` 计数=基表活跃行 | fact=**12**，独立重算=12（基表全量 14） |
| 030c 修复可观测 | 全量−活跃 = **2**（非 0，改前必错） |
| 030d `:8006 /drg/statistics.case_count` | api=12 = 独立重算 |
| 030e `:8003 /medical-analytics/overview.kpi.total_discharges` | api=12 = 独立重算（共享视图下游） |

**harness 同步**：`.logs/qa/b6_verify.mjs` 的 `scope()` 默认改为 alive-only；014b/030 期望值改成
"全量集合 ≠ 存活集合"的判别式，保留"改前必错"。复跑 **88/88 PASS · 0 登记待修**。

## 二、DF-029 · Schema 约束缺失

**根因**：`df_connection` 仅主键，"同名连接靠代码预检"在并发/绕过接口时可写出两条活跃重名行；
`ods_diag/ods_oper/ods_oper_ext` 的组合键是非唯一索引，group_refresh 删除条件漏组时会重复堆积；
`df_batch.view_def_id`、`df_import_file.batch_id` 无外键，删视图/删批次后留下悬空指针。
审计中 `df_batch` 的索引项已证伪（V1 已建 task/time 两索引），本批不重复处理。

**修法**：新增 `services/data-front/backend/db/migration/V6__df_schema_constraints.sql`（已应用，第 6 版）：

1. `df_connection.conn_name_alive` 生成列：`IF(COALESCE(is_deleted,0)=0, conn_name, NULL)` STORED
   + `uk_conn_name_alive`。活跃行参与唯一、软删行取 NULL（MySQL 允许多个 NULL），
   因此"活跃同名不可重复"与"软删后可重建同名"同时成立。
2. 三张 ODS 明细表按 `(org_id, relation_field, diag_seq|oper_seq)` 建唯一键，
   先按 `MAX(_id)` 清同键重复；同列冗余非唯一索引随迁移删除。
3. 两个外键 `ON DELETE SET NULL`：批次与导入台账是运维证据，不随被引用行消失，只清指针。
4. 无序号列的 `ods_fee/ods_fee_yb/ods_fee_detail/ods_order/ods_icu/ods_blood_trans` **不建**唯一键
   （一次住院本来就对应多行，按 relation 建唯一会吞掉合法多行），继续由 group_refresh 整组删除保证幂等。

**live 证据**（`m1_verify.mjs` 段 B）：

| 断言 | 实测 |
|---|---|
| 029a~029d 接口建/重名/软删/同名重建 | 201 → **409** → 200 → **201** |
| 029e 绕过接口写活跃同名 | **1062** ER_DUP_ENTRY |
| 029f/029g 三表同键重复 / 换序号可写 | 均 **1062**；不同序号各 2 行 |
| 029h 冗余非唯一索引 | 残留 **0** |
| 029i/029j 悬空外键 | **1452** ER_NO_REFERENCED_ROW_2 |
| 029k 合法引用可写 | 1+1 行 |
| 029l 删批次后导入台账 | 行保留，`batch_id = NULL` |

## 三、ADMIN-018 · 核心制度执行记录判重 TOCTOU

**根因**：`create_execution` 在事务外 SELECT 判重、事务内 INSERT，两个并发请求都能通过判重；
`t_admin_core_exec` 只有主键，库层无兜底。

**修法**：新增 `services/administration/backend/db/migration/V7__core_exec_unique.sql`（已应用，第 7 版）：

1. **存量重复预检**：存在同制度/同科室/同日的活跃重复组时，以 SQLSTATE 45000 中止并报组数，
   **不自动删业务台账**（保留哪条需业务确认，与审计原分类一致）；清理后可原样重跑。
2. `exec_slot_alive TINYINT GENERATED ALWAYS AS (IF(COALESCE(is_deleted,0)=0,1,NULL)) STORED`
   + `uk_core_exec_slot(system_config_id, exec_dept_id, exec_date, exec_slot_alive)`：
   活跃行唯一、软删历史可堆任意多条。
3. 应用层 `sql/core_systems.py:113` 的预检改 `COALESCE(is_deleted,0)=0`，与唯一键同口径；
   并发落库 1062 由共享异常层映射 409，事务外预检继续把常见情况变可读的 422。

**live 证据**（`m1_verify.mjs` 段 C）：

| 断言 | 实测 |
|---|---|
| 018a 并发双写 | `[200, 409]`（只成功一条） |
| 018b 库内活跃行 | **1** |
| 018c 绕过接口写重复活跃行 | **1062** |
| 018d 软删后同日同科重建 | 200 |
| 018e 软删行与活跃行共存 | total=2 / alive=1 |

## 四、UACA-034 · 审计分区漂移与滚动策略

**根因**：`public.audit_log` 的 RANGE COLUMNS 分区不会自动扩展；原脚本只看"最大边界"，
中间月份出现洞也判为覆盖；live 分区为 p202608/09/12/202701/pmax，**缺 2026-11 边界**。

**修法**：`tools/mysql-migration/audit_partitions.py`

- 覆盖判定改为**逐月边界集合**：本月起连续 N 个月，每个月都必须存在 `VALUES LESS THAN ('YYYY-MM-01')`。
- 中间洞用 `REORGANIZE` 切"边界大于缺失月份的第一个现有分区"，不再只切 pmax；
  同一宿主分区的多个缺失边界合并为一条 ALTER。
- 分区命名约定 `audit_log_p<边界年月>`；旧手写命名与边界不一致时打 WARNING，但覆盖判定只按边界集合。
- `.github/workflows/ci.yml` 新增三步闸门：干跑必须 exit 1（证明能发现缺口）→ `--apply` → 再跑必须 exit 0。

**live 证据**：

- 2026-10-24 对 live `public.audit_log` 执行 `--apply`，边界集合变为
  `2026-09-01 / 2026-10-01 / 2026-11-01 / 2026-12-01 / 2027-01-01 + pmax`（补上 11-01）。
- `m1_verify.mjs` 段 E（期望值由当前日期独立算出，不用脚本自身函数）：
  - **034a** 本月与下月各有专属分区边界：需求 `2026-11-01,2026-12-01`，实有含两者，缺 `[]`；
  - **034b** 边界序列无中间洞且以 pmax 收尾：洞 `[]`，pmax=true；
  - **034c** 判定对缺边界敏感：删掉本月边界的反事实集合判为不覆盖。

## 五、QUOTA-013 · `t_drg_cn_catalog` 迁移链缺口（归属查证关闭）

**查证结论**：该表由 **bern-drg `V1__mysql_baseline.sql:57`** 在共享 `drg` schema 建
（`CREATE TABLE IF NOT EXISTS`）；quota 的 V3 只负责 `t_drg_cn_drg` 与 `t_drg_cn_drg_weight`。
五域库共享 `drg` schema，全栈 fresh install 由 bern-drg 迁移链负责该表，因此"quota 迁移链缺表"
不是缺口；复核期"手工建"的现场判断随之失效。
并且 QUOTA-029/034 已把 quota 的目录 JOIN 全部换到 `t_drg_cn_drg`，
`grep t_drg_cn_catalog services/quota/backend/src` 只剩一条注释 —— fresh install 即使没有该表也不会 500。

**live 证据**（`m1_verify.mjs` 段 D）：013a `drg.t_drg_cn_catalog` 存在；013b `drg.t_drg_cn_drg` 存在。

## 六、ADMIN-025 · 部门写接口迁移面回归（M1 复验新登记）

**发现**：B8d 按 INFRA-019 把部门写路径从 quota 部门 API 迁到 `:8004/api/v1/admin/departments`，
administration 侧未带上 QUOTA-004/011/016 的三项保护——PUT 全量覆盖会清空未传字段、
父科室/环路不校验、必填项显式 null 不拦截；查询/更新/删除也没有 `org_id` 归属过滤（跨机构 IDOR）。
这是修复批自引入的回归，不是审计原始缺陷。

**修法**：

- `services/administration/backend/src/sql/departments.py`：ALL/SUBTREE/GET/HAS_CHILDREN/SOFT_DELETE/SUMMARY
  全部内联 `($n IS NULL OR org_id = $n OR org_id IS NULL)`；`build_update` 按传入列动态 SET。
- `services/administration/backend/src/services/department_service.py`：
  `_get_scoped` 统一前置存在性；`_assert_parent_valid`（自指/父不存在/父落在自身子树）；
  `update_department` 用 `model_dump(exclude_unset=True)`，空改动 422、必填项显式 null 422。
- `api/v1/departments.py`：所有处理器传 `user.org_id`。

**live 证据**：`.logs/qa/b5_verify.py` Q1 组 13/13 PASS——局部 PUT 只改目标字段、坏父科室 422、
空名称 422、跨机构 GET/PUT/DELETE 404 且库内未动。

## 七、回归总账（本批执行）

| 套件 | 结果 |
|---|---|
| `.logs/qa/m1_verify.mjs` | **31/31 PASS** |
| `.logs/qa/b6_verify.mjs` | **88/88 PASS**（原 87/87 + 新增 030 判别式；0 登记待修） |
| `.logs/qa/b5_verify.py` / `b5_q3_verify.py` / `b5_q4_verify.py` | **42/42 · 48/48 · 100/100** |
| `.logs/qa/b7_verify.mjs` / `b7b_verify.mjs` / `b7c_verify.mjs` | **56/56 · 63/63 · 25/25** |
| `.logs/qa/b8a_verify.mjs` / `b8b` / `b8c` / `b8d` | **63/63 · 47/47 · 37/37 · 177/177** |
| `.logs/qa/b9_verify.mjs` | **52/52** |
| `.logs/qa/b1a_verify.py` / `b1a_pw_verify.py` / `b1b` / `b1c` / `b1e` / `b1e_cm029` | **24 · 15 · 62 · 18 · 27 · 10** 全 PASS |
| `.logs/qa/b2_verify.py` / `b3_verify.py` / `b3_role_pw_verify.py` | **38/38 · 19/19 · 11/11** |
| `pytest qa-tests/unit -q` | **250 passed** |
| `qa-tests/schema_check.py` | ERROR=0（KNOWN-VIOLATION=1，UACA-020 既有登记） |

未重跑：`.logs/qa/b2_portal_sso_verify.py`（Playwright，需门户前端 :3001；本次会话未启动前端，
首轮 B2 已全绿，本次改动不触及门户前端）。

## 八、环境与复验备注

- 3308 验证库为手工 `mysqld --defaults-file=D:/ywjg-mysql-audit/my.ini`，机器重启后需先起库再跑
  `.logs/qa/restart-backends.sh`。
- b5 Q4/E 组与 m1 段 A 依赖 b6 探针（软删病案 960010），跑 b5 前不要回收 b6 探针；
  b6 探针可用 `.logs/qa/b6_seed.mjs` 幂等重建。
- `m1_verify.mjs` 的所有写探针（QAM1_CONN / QAM1_REL / QAM1CFG）在 `finally` 中按标记删除，
  批次/导入台账随外键 `ON DELETE SET NULL` 只清指针，最后统一 cleanup。

## 九、M2 · 环境清理（2026-10-24）

**库内**：`.logs/qa/m2_cleanup.mjs` 按 b6 探针 id 段/前缀单事务回收，返回
`{"fee":13,"oper":5,"diag":5,"anomaly":9,"group":6,"mr":14,"dept":2}`，随后逐表断言残留
`{"fee":0,"oper":0,"diag":0,"anomaly":0,"group":0,"mr":0,"dept":0}`；真实种子未动
（`t_drg_cn_drg=674`、`t_drg_cn_weight=674`、`t_drg_hqms=10`、`t_drg_cn_catalog=0`）。
`.logs/qa/m2_inventory.mjs` 复扫仅命中 `public.audit_log`（QAB6 32 / QA_B5 154 / QAB7 27 / QAM1 8 / QA_B1 23），
该表为追加写审计、按纪律不删行。

**文件层**（删）：

- b6 一次性探查：`b6_cat/cols/deadcode/dx/findcol/keys/om/probe1/probe2/probe_catalog_shape/probe_mdc/probe_wide*`
  `b6_schema_probe/b6_shape/b6_views.mjs`、`b6_view_*.sql`；
- 单次改写助手：`b5_q3_splice.py`、`b5_q4_splice1.py`、`b2_dbg_logout.py`、`_tmp_view.py`、`req.json`（空文件）；
- 过程日志：`b6_restart*.out`、`b6_tsc.out`、`b6_seed_catalogs.out`、`_b7ctx.out`、`body.out`、`b1e_before.out`、
  `b2_prod.log`、`portal-vite.log`、`uaca-vite.log`、`m1_restart.log`、`restart*.out`、`b7b_restart.out`；
- **含明文令牌**：`b9_token.txt`、`ui_token.txt`、`ui_token_probe.txt`、`tmp/{b1_tok,b1_tok_8001,pt}.txt` 及 `tmp/` 整个目录；
- `__pycache__/`、`tools/nginx.zip`（保留解压好的 `tools/nginx-1.25.5`，b8b harness 依赖）；
- `.logs/` 下陈旧 `audit-*.log`/`audit-*.pid`（pid 与在跑进程不符）、`probe-procs.ps1`、`*-frontend.log`。

**保留**：全部 `*_verify.*`、`*_anchor_gate.mjs`、`*_lib.*`、`*_seed.mjs`、`*_engine.py`、`m2_*.mjs`、
`mig_probe.mjs`、`sql.py`、`pool_reset_check.py`（A0 fix-log 引用的证据脚本）、`api.sh`、`restart-backends.sh`、
`b7_backup_viewdef.json`、`b7b_backup_task.json`、全部 `.out` 证据。

**运行面**：六后端 `/health` 200；监听端口仅 8001/8002/8003/8004/8006/8007 + 3308（mysqld pid 3644）；
3001/3002 未启动；无残留进程/端口。
