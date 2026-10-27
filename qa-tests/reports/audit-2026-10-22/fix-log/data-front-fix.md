# data-front 修复记录（2026-10-23 · B7a 批：同步 / 导入写侧）

执行者：修复子代理 · 基线 `fix/audit-2026-1022` @ df5a8a8（B6 之后）
范围：`services/data-front/backend/{src/engine,src/api/v1,src/sql,db/migration}` + 单测 `qa-tests/unit/test_datafront_sync_engine.py`。**含一条 DDL 尾迁移 V4**（`df_watermark.watermark_pk`），已在 3308 验证库应用。B7b（配置/调度/监控）与 B7c（前端契约/数据面）另批。

## 本轮切分与总体结论

15 条同源缺陷一次收口，根因高度集中在三处：

- **"配置里存的是源端名字"没人当真**：DF-001（白名单只认小写，23 条大写种子读得出、存不回）、DF-005（`columns=["*"]` 被当列名过白名单，试跑恒 500）、DF-024（`uniq_field` 可以填没映射的列、目标列可以重复、幽灵列直通）、DF-033 的一半（DDL 用源端字段名拼索引）。修法是**两套标识符命名空间**：源端走大小写宽容的单段白名单，目标端只认小写，中间靠 `df_field_map` 解析（`sync_runner.py:245 _target_col`）。
- **"增量"没有游标右半 + 写路径逐条往返**：DF-002（`wm > :v` + OFFSET + 先推水位，同水位跨页永久漏拉）、DF-032（每页新建源连接、事务内 for 循环逐条 execute）、DF-020（驱动零超时，一个挂住的视图能吃满 `to_thread` 线程池）、DF-026（`DISTINCT … LIMIT 5000` 无排序，第 5001 组起永久拉不到）。修法是 keyset 复合游标（`(水位, 唯一键)`，配套 V4 列）+ 一次跑批一个 `SourceSession` + 一页一条多值 upsert。
- **"导入成功"没有语义**：DF-003（逐行自动提交，第 3 行报错前两行已落库却判 success）、DF-015（同哈希一律拒绝，被拒文件永不可重试且重传撞唯一键冒 500）、DF-016（`.xls`/GBK 声明支持实际必失败）、DF-017（`required/pk/trim/upper` 全未实现，缺列静默按 NULL 写）、DF-009（整份文件先进内存再判上限、hash+解析在事件循环里）、DF-022（导入批次记 `task_type='sync' + task_id=0`，重跑按钮提示"已触发"但 `_run_with_lock(0)` 静默 return）。修法是单一权威取值层 `value_ops.py` + 整批一事务 + 台账先于解析 + 导入批次真实归属。

闸门：**`.logs/qa/b7_verify.mjs` 55/55 PASS · 0 FAIL · 6 登记待修（DF-005b / 009b / 011 / 014 / 021 / 029）**；`pytest qa-tests/unit -q` **131 passed**（本批新增 `test_datafront_sync_engine.py` 38 条）；`qa-tests/schema_check.py` **ERROR=0 / KNOWN-VIOLATION=5 / exit 0**。

**file:line 闸门（沿用 B6 纪律）**：`.logs/qa/b7_anchor_gate.mjs` 本批末尾 **70/70 唯一定位 · 0 FAIL**（首轮 44/64 · 20 FAIL，逐条订正后转绿；散文里描述"改前"的历史锚点已改成不带 `路径:行号` 的叙述，否则闸门会拿当前文件去核一个已经不存在的行位——这一条在复跑时又触发过 2 FAIL）。做法：从两份 md 抽全部 `路径:行号`，在 `services/data-front` + `packages/shared-python` 两棵索引树里按后缀匹配——**命中多份即判 FAIL**（`api/v1/` 与 `sql/` 下同名文件是真实存在的，取第一份会给出"行号非空但指向另一个文件"的假绿）、区间越界与整段空白也判 FAIL、每条 PASS 都打印实际行内容供人工对语义。首轮 20 FAIL 自审出三类问题：① 裸文件名在 `api/v1/` 与 `sql/` 各有一份（views / batches / tasks / imports / preview / connections），统一加 `api/v1/` 前缀；② 行号漂移——`sql/views.py` 的 DELETE 从 66 漂到 73、DF-033 的两处从 229-233 / 240-246 漂到 333-337 / 344-350、DF-011 与 DF-031 的兜底 handler 已随 B1 收敛到 `packages/shared-python/ywjg_common/exceptions.py:221-234`（本单元那份只是 32 行的 shim，原锚点早已越界）；③ 指向已消失的实现位置——DF-014 的同步期校验、DF-021 曾在 `file_importer.py` 里找 org_id，B7a 后唯一来源是 `sync_runner.py:71` 的 `_CONST_COL`，导入侧经 `file_importer.py:270` `value_plan` 复用。教训在 B6 那条之上再加一条：**大改之后行号必漂，静态台账里"未修"行的锚点也要同趟复核**，且**同名文件必须带目录前缀**，否则下一批照着行号去看的是无关代码或另一个文件。

**工具形态**：harness 用 Node 写（用户定案）。`.logs/qa/b7_lib.mjs`（Portal 登录后调 :8007 + `mysql2` 真表重算 + `scenario`/`check`/`register`）、`.logs/qa/b7_engine.py`（**引擎场景驱动器**）、`.logs/qa/b7_verify.mjs`。本机无 Oracle/SQL Server 实例，也没有可用 HIS：驱动器只替换最外层的 `SourceSession`（喂夹具行），`sync_runner` / `file_importer` / `value_ops` / 生成的 SQL / MySQL 3308 全部真实执行——断言的是引擎真的发出了什么语句、库里真的变成了什么。

**探针集**（`QAB7` / `QAB7R*` 标记）：探针连接 1 条（用 :8007 同一把 AES 密钥加密，验证解密链路）、探针视图 5 条（19 schedule 增量 / 17 dict_dept 全量 / 21 drug_ddd 配置回归 / 22 brxx 文件导入 / 3 diag 整组刷新）、`ods_ba` 就诊号 5100 个（专门跨过改前的 `LIMIT 5000`）。`.logs/qa/b7_backup_viewdef.json` 存 23 条 `df_view_def` 原快照，`teardown` 还原被 PUT 改动的种子配置并回收全部探针行（B7-CLEAN / B7-CLEAN2 断言 5 张 ods 表与 df_* 台账零残留）。8 条种子 consume 批次保留；`public.audit_log` 只增不删。

---

## 一、配置与元数据（DF-001 / 004 / 005 / 024）

### DF-001 【P0】大小写白名单 ✅
- 根因：`IDENT_RE=^[a-z_][a-z0-9_]*$` 是**目标端**口径，却被拿去校验**源端**标识符。Oracle 数据字典里 `CMS_V_BA_CHS / RELATION_FIELD / UPDATE_DATE` 就是大写，23 条种子读得出、PUT 回传必 422，三模式同步在 `_src_safe` 就炸。
- 文件：`source_adapter.py:22` `IDENT_RE=^[A-Za-z][A-Za-z0-9_$#]{0,127}$`（只允许单段：不含点、引号、空白、分号，拼接进 SQL 安全）；API 侧 `api/v1/views.py:37 _SRC_FIELDS` 只对这四个键用 `:52 _safe_src_ident`，目标表/列仍走 `sync_runner.py:27 PG_IDENT_RE` 小写白名单；`generate_ddl` `api/v1/views.py:343` 把源端 `uniq_field` 解析成目标列再拼 `UNIQUE KEY`。
- 验证：live 001a PUT /views/21 原样回传 `CMS_V_DRUG_DDD`/`YPBM` → 200；001b `X; DROP TABLE ywjg.t` → 422；001c 大写源字段+小写目标列映射保存 → 200；001d DDL 文本含 `UNIQUE KEY (\`org_id\`, \`ypbm\`)` 且不含 `\`YPBM\``。单测锁"大小写都收、注入形态全拒"。

### DF-004 【P1】PUT 覆盖式更新清空未传字段 ✅
- 根因：`update_view` 用 `body.dict()`（未传字段是模型默认值），PUT 只改备注会把 `sync_mode` 抹成 `incremental`、`uniq_field` 抹成 `""`、`status` 抹成 `draft`——配置整条回退到初值，而接口回 200。
- 文件：`api/v1/views.py:158` 改 `body.model_dump(exclude_unset=True)`；`sql/views.py:55 update_view` 按传入键动态 SET；`api/v1/views.py:76 _validate_view_state` 校验**合并后的状态**（模式↔水位/关系字段一致性），不是只校验本次 payload。
- 验证：live 004 只 PUT `remark` → 200，`sync_mode/uniq_field/source_object/status` 四项与改前逐字节相同。

### DF-005 【P1】试跑恒 500 ✅（错误形状残留 → DF-005b/DF-011）
- 根因：`preview_run` 把 `columns=["*"]` 交给逐列 `_assert_ident`，`*` 必然不过白名单 → `AdapterError` 冒成裸 500。点"试跑"这个按钮从来没成功过。
- 文件：取样走独立语句 `source_adapter.py:155 sample_sql`（`SELECT * FROM {obj} FETCH FIRST n ROWS ONLY` / `SELECT TOP n`），只校验对象名，`*` 不进列白名单；`sync_runner.py:467 test_view_preview` 返回 rows/total/columns/空值率/耗时。
- 验证：live 005a 引擎场景 5 行 7 列、空值率与耗时齐全、SQL 文本即 `SELECT * FROM CMS_V_SCHEDULE FETCH FIRST 100 ROWS ONLY`。单测 `test_sample_sql_never_validates_star_as_a_column`。
- **残留**：HTTP 层错误形状（`AdapterError`→422/502 而非 500）本轮登记为 DF-005b，与 DF-011 同根，归 B7b。本机 live 只能得到 `DPY-6005 [WinError 10061]`（无 Oracle 实例），这是诚实的失败形状。

### DF-024 【P2】映射集合不校验 ✅
- 根因：目标列可重复（后一条覆盖前一条）、可填 ods 表里不存在的列（静默丢列）、`uniq_field` 可以不在映射里（运行期才炸）、增量模式可以没有水位字段、整组刷新可以没有 relation_field——**全部在配置期放行、在跑批期失败**。
- 文件：`api/v1/views.py:290 _validate_field_maps`（目标列集合唯一 + 目标列必须存在于 ods 真实结构，走 `information_schema`）；`api/v1/views.py:76 _validate_view_state`（`uniq_field` 必在映射源字段清单内、`incremental` 必有水位、`group_refresh` 必有 relation_field）；被拒的 PUT/POST 不落库。运行期 `sync_runner.py:245 _target_col` 用映射解析目标列，不再把源端字段名当列名拼 SQL。
- 验证：live 024a 重复目标列 422；024b 幽灵列 422；024c uniq 不在映射 422；024d 切增量无水位 422；024e 被拒 PUT 未落库（库里 `uniq_field` 仍是 `UNIQ_FIELD`）；024f 主键列为空整批拒绝（`file_importer.py:182`——唯一键成员为空时 MySQL 唯一索引判不相等，重复行会永久堆积）。

---

## 二、同步引擎（DF-002 / 006 / 020 / 026 / 032）

### DF-002 【P0】增量水位确定性漏数 ✅
- 根因（三个叠在一起）：① `WHERE wm > :v` + `OFFSET n` 翻页，同一水位值跨页时"等于当前水位"的行被 `>` 排除又不在下一页起点，**永久漏拉**；② OFFSET 没有稳定排序前提，源库返回顺序一变就重复或跳过；③ 先推进水位再写库，写失败也回不来。另外水位值按文本比较，`'2026-1-5' > '2026-01-06'` 这种字典序错觉。
- 文件：`source_adapter.py:164 page_sql` 生成 `(wm > :p1 OR (wm = :p2 AND key > :p3)) ORDER BY wm, key OFFSET 0 ROWS FETCH NEXT n`（keyset，每行恰好拉取一次）；`value_ops.py:120 dump_value` / `:132 cast_value` 按**源列类型**把水位文本还原成日期/数值绑定变量；`sync_runner.py:260 _run_incremental` 只在批次成功后推进、水位为 NULL 直接 `SyncError`、`:253 _cursor_of` 游标未推进守卫防死循环；迁移 `V4__df_watermark_keyset.sql` 补 `watermark_pk TEXT NULL`（幂等：information_schema 守卫 + PREPARE/EXECUTE，不改任何已应用版本）。
- 验证（batch_size=2、源端三条同水位跨页）：live 002a NULL 水位整批失败、零写入、水位记录不建；002b S1–S5 各一行，与页边界同水位的 S3 未漏；002c `watermark_value='2026-01-06 09:00:00'` + `watermark_pk='S5'`；002d 3 条分页语句全部带复合断言；002e 同水位重跑 0 新行、水位不回退（幂等）；002f 源端故意返重叠页 → `failed` 且"游标未推进"，行数与水位不变。单测锁 `page_sql` 纯函数形态与游标严格前进。

### DF-006 【P1】full 模式从不撤销消失行 ✅
- 根因：全量模式只做 upsert，`is_revoked` / `rows_revoked` 是从未被写入的死字段——源库删掉一个科室，ODS 里它永久可见。
- 文件：`sync_runner.py:309 _run_full` 拉全表后调 `:341 _revoke_absent`：`UPDATE … SET is_revoked=1 WHERE org_id=1 AND source_system=<view_code> AND sync_batch_id<>本轮 AND is_revoked=0`（只圈本视图写入的行；影子标记、不删数据）；`:84 _plan(with_revoked=True)` 把 `is_revoked=0` 写进同一条 upsert，源库又出现的行当场翻回；`rows_revoked` 由 `:59 _rowcount(status)` 从 `affected` 状态串如实统计。`max_rows_per_run` 截断的一轮跳过撤销判定（行没拉全就标撤销是误伤）。
- 验证：live 006a 源端删 D2 → 批次 `rows_revoked=1`、D2 `is_revoked=1`、其余仍 0；006b D2 再出现 → `is_revoked=0`；006c 截断轮 `revoked=0` 且批次表 `rows_revoked=0`。
- **残留**：下游消费侧统一过滤 `is_revoked=0` 归下游批（本轮不改别的服务的查询）。

### DF-020 【P2】源库驱动零超时 ✅（本批 live 复验抓到回归并修）
- 根因：`oracledb.connect()` / `pymssql.connect()` 不传超时，`call_timeout` 不设——源库视图不带索引时永久挂住，而每次挂住都占死一个 `asyncio.to_thread` 线程（池默认 `min(32, cpu+4)`），三个视图挂住就是**全服务变慢**，不是"这个任务失败"。
- 文件：`source_adapter.py:27-30` `CONNECT/LOGIN/QUERY_TIMEOUT_SECONDS` + `STATEMENT_TIMEOUT_MS`；oracle 分支 `tcp_connect_timeout=10` + `conn.call_timeout=120000`，mssql 分支 `login_timeout` + `timeout`。
- **复验中的回归**：第一版写成 `connect_timeout=10`（pymysql 习惯），`oracledb.connect()` 根本没有这个参数——live `POST /views/19/preview-run` 直接 500 `TypeError: got an unexpected keyword argument 'connect_timeout'`。症状从"连不上"变成"接口 500 且异常信息与网络无关"，比原缺陷更难查。改成 thin 模式的真名 `tcp_connect_timeout`（单位秒）。
- 防复发：单测 `test_oracle_connect_kwargs_match_driver_signature` 用 `inspect.signature(oracledb.connect)` 取驱动真实参数集，stub 掉 `sys.modules["oracledb"]` 捕获实参，断言 `not set(sent) - accepted`——**以后传错参数名在单测阶段就红**，不必等 live。另加 `test_mssql_connect_sets_login_and_query_timeouts`。
- 验证：live 020 断言四档超时值（connect/login/query 秒 + statement 毫秒）；引擎场景 opens/closes 各 1。
- **残留**：连接池化与"测试连接"限流未做（会话复用已由 DF-032 覆盖，池化收益下降）。

### DF-026 【P2】整组刷新圈不到第 5001 组 ✅
- 根因：`SELECT DISTINCT relation_field FROM ods_ba … LIMIT 5000` **无 ORDER BY**——当日超过 5000 个就诊号时，后面的组每一轮都排不到，表现为"这些病案的明细永远不刷新"，而批次照报 success。空清单 `return 0,0` 也被 `run_sync_task` 记成功。`len(rows), len(rel_list)` 当 scanned/upserted 返回是语义错位（一个是明细行数、一个是组数）。
- 文件：`sync_runner.py:356 _run_group_refresh` 按关系键 keyset 流式圈选（`rel > $1 ORDER BY rel LIMIT 1000`，逐圈推进 `last_rel`）；每组一个事务内 `:395` DELETE 旧明细 + `:399 write_chunked` 多值插入（同批删插，不留陈旧行）；`:402` 返回 `(scanned, inserted, revoked)` 三态各自独立；`run_sync_task:443` 对 `scanned==0 且 group_refresh` 记 `skipped` + `error_summary="当日主表无待刷新明细"`。`source_adapter.py:271 fetch_relations` 全量遍历清单、按 `_IN_CHUNK=500` 分批 IN（同时避开 SQL Server 2100 绑定变量上限），改前 `list(relations)[:take]` 会静默丢组。
- 验证：live 026a **5100** 个就诊号全部刷新（`ods_diag` 行数与 DISTINCT relation 均 =5100，含最后一组）；026b 预埋的陈旧 `STALE` 明细被清掉；032c IN 分批每片 ≤500 且累计覆盖 5100；026c 当日主表无数据 → 接口与 `df_batch.status` 均 `skipped`。

### DF-032 【P3】逐条往返 + 每页重连 + 深 OFFSET ✅
- 根因：源侧每页 `_get_conn()` 新建连接（建连开销 × 页数，Oracle listener 会被单任务打满）；写侧在事务里 for 循环逐条 `conn.execute`，1 万行 = 1 万次往返；翻页用深 OFFSET（与 DF-002 同根）。
- 文件：`source_adapter.py:212 SourceSession`（`:231 __aenter__` 把建连放进 `to_thread`，一次跑批一个连接）+ `sync_runner.py` 三处模式统一 `async with adapter.open_session(...)`；写侧 `:149 multi_upsert_sql` 一条语句写一屏，`:178 write_chunked` 按 `_PARAM_CAP=4000` 切块（`chunk = 4000 // 列数`），返回**真实写入行数**而不是 MySQL 的 affected（命中已存在行 affected 记 2，用它当"写入多少行"会让批次统计和列表页对不上）；`:205 _write_rows` 一页一个事务（要么整页落库要么整页回滚）。
- 一个刻意的设计：`:170` 的 ON DUPLICATE 更新列**不排除唯一键成员**——命中冲突的行键列取值必然与既有行相等，`键=键` 是空操作；这样写入路径不再需要知道"哪个列是键"，也就不会去把配置里的**源端** `uniq_field` 当目标列用（DF-001 大小写错配的那条根因链在这里被切断）。行值引用用 MySQL 8.0.19+ 的 `AS ywjg_new` 别名，不用已废弃的 `VALUES(col)`（每次跑批刷一条 deprecation warning）。
- 验证：live 032a 5 行只发 3 条语句、`nparams` 依次 22/22/11、每条都含 ON DUPLICATE；032b `opens=1 closes=1`；032d 同 `(org_id,bah,jzh)` 再导入走 upsert 改值（ods 3→4 行而非插重复行）。单测锁 `multi_upsert_sql` 占位符编号连续与切块宽度。

---

## 三、文件导入（DF-003 / 009 / 015 / 016 / 017 / 022）

### DF-017 【P2】transform / required / pk 全部未实现 ✅
- 根因：`df_field_map.transform_type` 有值、引擎不消费（trim/upper/lower/dict 一律当 direct），`required_yn/pk_yn` 建了列没人读，缺列静默按 NULL 写入——配置页看起来在做事，实际全是装饰。而"看着像数字的脏值"（`12,5O0`）交给 MySQL 静默截断。
- 文件：新增单一权威取值层 `engine/value_ops.py`——`:16 SUPPORTED_TRANSFORMS`、`:31 apply_transform`（trim/upper/lower/encrypt，空值不加密）、`:64 coerce_to_column`（日期/数字列严格解析，字符列原样保留、不越权 trim）、`:23 validate_transform`。类型口径取 **ods 真实列类型**（`sync_runner.py:214 _load_task_context` 读 `information_schema`），而不是配置副产品 `target_type`——后者是人工填的，会与实际表不一致。配置期 `api/v1/views.py:290` 拒 dict 转换与不存在目标列；运行期 `file_importer.py:179/:182` 按 `required_yn/pk_yn` 拒空。
- **行号口径**（写进代码注释）：`build_records` 报的是**文件物理行号**（表头占第 1 行），与运维在 Excel 里看到的行号一致，回执不再减 1 变成"数据序号"——差一行就是另一条数据。
- **口径**：`df_field_map.value_map_id` 指向单行，无法表达值域映射，`dict` 按"不支持"在配置期 422 拒收；该功能去留归产品（见残留）。
- 验证：live 017a 源端 `" 2026-01-0n "` trim 后 `^\d{4}-\d{2}-\d{2}$`；017b 中文+trim（`外科`/`WK`）；017c `upper` 后 5100 行 `diag_type` 全为 A/S；017d dict→422；017e DECIMAL/DATETIME 按真实类型入库；017f 行级错误带文件物理行号+列名；017g 缺已映射列整批拒绝。

### DF-003 【P0】部分失败判 success ✅
- 根因：导入逐行 `db.execute` 自动提交，第 3 行报错时前两行已在库里，批次仍记 success——月度回传留下半份数据，比整批失败更危险（下游按完整月份消费）。
- 文件：`file_importer.py:233 import_file` 整批一个事务（`db.transaction()` + `write_chunked`），先全量校验（`:160 build_records`）再写；任何一行不合规走 `:298 _reject` → 批次 `failed`、`rows_upserted=0`、导入记录 `rejected` 带 `error_msg`。
- **复验中的缺口**：`.xls`/形状非法（单元格数溢出表头）这类**解析期**异常发生在建台账与建批次之前，直接抛穿接口层冒成裸 500，导入台账连文件名和原因都没留。修法是把解析排进 `import_file` 的 try 里、且排在 `_claim_record` + `create_batch` 之后——形状都不对的文件也要在台账上如实可查。
- 验证：live 003a 3 行 imported；003b 第 4 行（物理行号）金额 `12,5O0` → 整批 rejected、ods 仍 3 行、`BAH001.jy` 保持前值（前两行未落半份）；003c 台账 8 条记录 status/error_msg/batch_id 齐，且 `(status==='imported') === !error_msg` 恒成立；003d 形状非法文件 → 200 + rejected + failed 批次 + 零写入（不再 500）。

### DF-015 【P2】幂等一刀切，失败文件永不可重试 ✅
- 根因：只按 `file_hash` 判重，被拒过的文件重传直接命中同一条记录 → 撞 `UNIQUE(view_def_id,file_hash)` 冒 500；修一个错别字再传，永远传不进去。
- 文件：`file_importer.py:197 _claim_record`——只有 `status='imported'` 才算既成事实返回 duplicate；被拒过的同哈希文件**复用原记录**（重置 parsing、清 `error_msg/batch_id`）重跑；INSERT 撞唯一键捕 `pymysql.IntegrityError` → `ConflictError` 409。
- 验证：live 015a 同一坏文件二次上传 → 200 + 如实 rejected、同哈希记录数=1；015b 已成功文件重传 → duplicate 且 ods 行数不变。

### DF-016 【P2】声明支持 .xls / GBK 实际必失败 ✅
- 根因：`_ALLOWED_EXT` 含 `.xls` 但仓库无 xlrd、openpyxl 只读 xlsx（收下必然失败）；CSV 按 utf-8 单码解码，医院回传的 GBK 文件必 `UnicodeDecodeError`；带 BOM 时首列列头被 `\ufeff` 污染，匹配不到映射。
- 文件：`file_importer.py:48 _decode_csv`（BOM→utf-8-sig、utf-8 失败退 gb18030（GBK 超集）、都不认才拒）；`:111 parse_file` 与 `api/v1/imports.py:16 _ALLOWED_EXT` 同步移出 `.xls`（不留"允许但必败"的口子）。
- 验证：live 016a GBK CSV 导入后 `xm=李四`、`dipmc=冠状动脉支架植入术-I25.103` 中文正确；016b 带 BOM 的 UTF-8 首列未被污染、匹配映射成功；016c `.xls` → 422 且提示另存为 xlsx。
- 顺带更正一处**夹具自身**的口径错误：`ods_dip_case.dz` 是 `DECIMAL(18,2)`（DIP **点值**），不是住址。第一版夹具把"北京市西城区"映进 `dz`，被新写的严格解析拒了——报错是对的，列是错的，改映 `dipmc`（VARCHAR(500)）。这条正好反证 DF-017 的严格解析在起作用。

### DF-009 【P1】导入阻塞事件循环 ✅（后台作业化残留 DF-009b）
- 根因：`await file.read()` 先把整份文件吃进内存**再**判 50MB 上限（超限请求已经打满内存才被告知拒绝）；sha256 + xlsx 解析 + 逐行折算全在事件循环里同步跑，一个 50MB 导入卡住整个服务的所有请求。
- 文件：`api/v1/imports.py:74` 先看 `file.size` 再 `_read_capped`（1MB 分块读、累计超限即刻 `ValidationError`）；`file_importer.py:240 sha256` 与 `:260 parse_file` 都在 `asyncio.to_thread` 内；openpyxl 走 `:87 read_only=True` 迭代；写入不再逐行往返（DF-032）。
- 验证：live 通过 5 次真实上传（xlsx / UTF-8 CSV / GBK / BOM / 形状非法）与坏行批次全程 :8007 接口仍可响应；**残留**：`build_records` 的逐行折算仍在事件循环内，整批"导入改后台异步作业"= DF-009b（本轮登记，属重构方向，随 B7c 一并评估）。

### DF-022 【P2】导入批次归属错误 + 假"已触发" ✅
- 根因：导入批次建成 `task_type='sync' + task_id=0`——运行监控里分不清是同步还是导入；点"重跑"时 `_run_with_lock(0)` 取不到任务**静默 return**，接口却提示"已触发重跑，请刷新批次列表查看"（提示与事实相反，运维会一直刷）；失败路径不回填 `batch_id`，导入记录指向空处。
- 文件：`file_importer.py:250-252` 建批前解析 `sync_<view_code>` 任务并以真实 `task_id` 建 `task_type='import'` 批次（成功与拒绝走同一条批次行），`file_importer.py:298 _reject` 在失败分支回填 `batch_id`（`:302-305`）并把批次记 failed，`:286` 成功分支回写 `df_sync_task.last_status/last_message`；`api/v1/batches.py:26-27` 列表放行 `task_type=import`，`api/v1/batches.py:83-85` 对 `import`/`consume` 一律 `ConflictError`（409）并给正确操作口径（导入=重新上传该文件，幂等复用记录）。
- 验证：live 022a `task_type=import`、`task_id=22`、导入记录 `batch_id` 齐；022b 被拒批次同样回填；022c 对导入批次重跑 → 409；022d `/batches?task_type=import` 可筛；022e 成功 = `文件导入 3/3 行`、022f 失败 = failed 且带行号。

---

## 四、复验中真实发现（不在原审计清单里）

| 编号 | 级别 | 发现 | 处置 |
|---|---|---|---|
| — | — | DF-020 第一版用 `connect_timeout=`（pymysql 习惯）传给 `oracledb.connect()`，live 试跑 500 `TypeError` | 本批改名为 `tcp_connect_timeout` + 新增 `inspect.signature` 单测闸门（见 DF-020 段） |
| — | — | 解析期异常（`.xls`/形状非法）在建台账前抛出 → 裸 500 且导入台账无痕 | 本批把解析排进 `import_file` 的 try、置于 `_claim_record`+`create_batch` 之后 + 新增 live 断言 DF-003d |
| DF-005b | P1 | `AdapterError` 在 HTTP 层仍是裸 500，无 422/502 区分 | 登记，归 B7b（与 DF-011 同根） |
| DF-009b | P1 | 导入整批仍是同步作业（`build_records` 在事件循环内） | 登记，重构方向，随 B7c 评估 |
| DF-011 | P1 | `limit=-1` 仍 500、FK 违约无映射 | 复核确认仍在，归 B7b |
| DF-014 | P1 | 元数据发现 `f["name"]` 直通 target + 事务内全量覆盖 | 复核确认仍在，归 B7b |
| DF-021 | P2 | org_id 全链路硬编码 1 | 复核确认仍在，**产品口径**延后 |
| DF-029 | P2 | `df_connection` 无 UNIQUE、ods 子表组合键 NON_UNIQUE | 复核确认仍在，迁移批延后 |

`df_value_map` 的 dict/value_map 功能去留、以及"唯一键命中是否覆盖已有非空值"（`ON DUPLICATE` 语义）都属**产品口径**，未在本批擅自改动：后者曾评估 `col=IF(VALUES(col) IS NULL, col, VALUES(col))` 的"空值不覆盖"方案，判定不做——存量数据本身允许 NULL、同步总是整行、文件导入没有"列子集"概念（部分 upsert 会静默丢行），且 `VALUES()` 已废弃。要改需产品先定口径。

## 五、残留与下一批

- **B7b（配置 / 调度 / 监控）**：DF-007 008 011（含 DF-005b）014 018 023 025 030 031 033 + 迁移 V5（`df_check_result` UNIQUE(batch_id,check_type)、`df_ddl_history.ddl_hash`、`df_connection.is_deleted/deleted_at` + UNIQUE(conn_name)）。
  - **DF-014 的接手要点**：本批把映射校验落在 `api/v1/views.py:290 _validate_field_maps`，只有 PUT `/views/{id}/fields`（调用点在 `:229`）走得到；`api/v1/views.py:194-200` 的**同名直通**（discover 自动生成映射）仍绕过它，落库仍会撞 MySQL 1054——B7b 要么在直通里复用同一函数，要么在 `sql/views.py:73` 落库前补校验（`data-front.md` DF-014 行与 DF-024 行"残留"已同步登记）。
  - **顺带同族**：`generate_ddl` 用 `m["target_column"]` 拼 `UNIQUE KEY`，`uniq_field` 指向未映射的源列时索引指向不存在/错误的列，与 DF-033 同源。
  - **DF-011 修复点在 `packages/shared-python/ywjg_common/exceptions.py:221-234`**（六服务共用），动它须同步共享层台账；本单元 `core/exceptions.py` 只是 re-export shim。
- **B7c（前端契约 / 数据面）**：DF-010（`FileImport.vue` STATUS_NAMES 缺 `imported/rejected`）、DF-013 019 027 + SHR-025；DF-009b 口径决策。
- **他批**：DF-012 → B8 infra（env.conf 占位密钥 + start-prod.sh 弱密钥校验）；DF-028 跨机必须 Redis 的启动强约束 → B8；DF-021/DF-029 → 产品口径 / 迁移批。

## 六、本批 harness/驱动器纪律（下批直接沿用）

1. **驱动器只替换最外层**：本机没有 Oracle/SQL Server，也没有 HIS。`.logs/qa/b7_engine.py` 只把 `SourceSession` 换成夹具（`page_sql` 生成的语句、绑定参数、连接开合次数都被记录进 `source_log`），`sync_runner`/`file_importer`/`value_ops` 与 MySQL 全部真实执行。判据因此可以是"引擎真的发出了什么"（`nparams 22,22/11`、`opens=1 closes=1`），而不只是"接口返回了什么"。
2. **夹具列必须对真实 ods 类型**：`ods_dip_case.dz` 是 `DECIMAL(18,2)` 的 DIP 点值，不是住址——第一版把"北京市西城区"映进 `dz`，被本批新写的严格解析拒收。这不是夹具的失败而是它的价值：**夹具类型错会被引擎如实拒绝**，但要在跑之前用 `information_schema` 核对，别把时间花在"以为是代码错了"。
3. **CSV 夹具用 `csv.writer`，不要 `",".join`**：本批故意造的错误值 `12,5O0` 含逗号，`join` 会把它撑成 8 列，"坏行"于是因错误的理由失败（列数不齐 ≠ 金额非法）。同一原因保留 `csv_ragged` 变体，专门验"形状非法也要在台账留痕"。
4. **mysql2 必须 `dateStrings: true`**：否则 DATETIME 回来的是 JS Date，和落库文本没法逐字节比（DF-017e 的 `rysj` 断言会因时区/格式假 FAIL）。
5. **清理语句要圈探针范围**：`df_watermark / df_import_file / df_ddl_history / df_batch` 都是全库共享台账，setup/teardown 用 `WHERE view_def_id IN (3,17,19,21,22)` 而不是裸 `DELETE FROM`——`df_batch` 里有 8 条种子 consume 批次（2026-10-22/23）必须存活。B7a 期间这类"顺手全清"的写法在复核中被抓出来改掉的，属于会造成**不可逆数据破坏**的那一类。
6. **驱动参数名以 `inspect.signature` 为准，不凭记忆**：`oracledb.connect()` 没有 `connect_timeout`（真名 `tcp_connect_timeout`）。单测拿驱动真实签名当闸门，写错参数名在单测阶段就红，不必等 live。
7. **`payload` 一类场景函数是同步的，`main()` 要 await-tolerant**（`inspect.isawaitable`），否则新加的 async 场景与既有同步场景不能共存。
8. **行号语义要写进代码注释**：`build_records` 报的是**文件物理行号**（表头占第 1 行）。harness 断言 `第 4 行` 而不是 `第 3 行`——这条口径必须"运维打开 Excel 能对上"，任何"减 1 更直观"的想法都会让人找不到出错行。
9. **台账 file:line 用机闸，不用人工注意**（`.logs/qa/b7_anchor_gate.mjs`，见开头闸门段）：索引根要同时含 `services/<单元>` 与 `packages/shared-python`，否则跨层收敛后的正确引用会被判成 FAIL。两点边界要记住：闸门只保证**定位到唯一文件 + 行区间非空**，语义对不对仍要读它打印的那行；描述"改前长什么样"的历史位置**不要写成 `路径:行号`**，闸门会拿改后的文件去核它。

---

# data-front 修复记录（2026-10-23 · B7b 批：配置 / 调度 / 监控）

执行者：修复子代理 · 基线 `fix/audit-2026-1022` @ 8245fbf（B7a 之后）
范围：`status/data-front.md` 的 10 条配置/调度/监控未修（DF-007 008 011 014 018 023 025 030 031 033）+ 尾迁移 **V5**（`db/migration/V5__df_audit_and_soft_delete.sql`）；DF-027（前端契约面）在本批出口改造里被顺带收口，一并登记，不算独立开发。

## 本轮切分与总体结论

三条口径决定了整批形状，先说结论：

- **调度锁不是 data-front 私有的 Redis 用法，而是共享包装器的租约原语。** 改前 `scheduler/__init__.py` 直接摸 `redis_client.client`，`REDIS_ENABLED=false` 时 `RuntimeError` 被接住、退化成进程内裸字典——单机多 worker 各持一把"只有自己看得见"的锁，同一任务双跑、水位互相覆盖。B7b 把 **NX / 续租 / CAS 释放**三个原语做进 `packages/shared-python/ywjg_common/redis_client.py:219 set_if_absent` / `:232 renew` / `:244 compare_delete`：Redis 路径走 Lua（比较-再删除/比较-再续期），降级路径走 SHR-005 的同机共享文件存储，两条路径同语义。**租约键豁免容量淘汰**（锁键被挤掉等于把正在跑的批次让给第二个 worker，比容量超限贵）。
- **错误出口分三层，5xx 必带关联号。** 源库异常 → 502（`backend/src/core/exceptions.py:45 register_service_handlers`，由 `main.py:95` 在共享注册之后挂载），配置违约 → 422，兜底 → 500 + `trace_id`（`packages/shared-python/ywjg_common/exceptions.py:221-234` 改 `logger.exception`，堆栈与 trace_id 同条日志）。`trace_id` 只由服务端 `audit_context.py:190 dispatch` 每请求生成，同时进 `data.trace_id` 与 `X-Trace-Id` 头；前端 `packages/shared/src/request/index.ts:254` 只转发不采信客户端传来的号。
- **列表信封只有两种形状。** 可翻页的用 `{total, page, page_size, items}`，规模有界的配置表用 `{total, items}`，统计类保持裸对象；入参一律 `Query(ge=1, le=500)`。改前是 `min(limit, 500)` 静默截断 + 只有 LIMIT 没有 OFFSET，`?limit=-1` 让 `range()` 吃负数直接冒 500（live 复验两次都撞到）。

闸门（全部独立复跑）：live `.logs/qa/b7b_verify.mjs` **63/63 PASS · 0 FAIL**；`pytest qa-tests/unit -q` **203 passed**（B7a 时为 131，本批净增 72 条：新文件 `test_datafront_scheduler_and_checks.py` 收集 55 条、`test_shared_lease_lock.py` 11 条，另在既有 `test_shared_exceptions.py`（9→14 个用例函数）与 `test_datafront_sync_engine.py`（38→39）补 6 条）；`qa-tests/schema_check.py` **ERROR=0 / KNOWN-VIOLATION=5 / WARN=0**；六份 SPA（administration / bern-drg / cooperation-main / data-front / quota / uaca-pre）`vue-tsc --noEmit` 各 **exit=0 且零输出行**；台账 file:line 闸门 **114/114 可解析 · 0 FAIL**（B7a 的 70 条锚点被本批改动漂走 20 余处，逐条订正并补上"同行相对引用"这一类闸门抓不到的锚点，见第八节）；**B7a 全量回归** live `.logs/qa/b7_verify.mjs` **55/55 PASS · 0 FAIL**——本批改了列表信封（DF-025）与异常出口（DF-011），旧 harness 读旧形状会假失败，同步订正见第八节第 6 条。

## 一、cron 校验与调度注册（DF-007 / 023 / 031）

- **症状**：`api/v1/tasks.py` 只数 cron 的段数，`0 3 * * * *`（6 段）能存、`99 99 * * *`（越界）也能存；注册时 `CronTrigger` 解析失败只 `logger.warning` 后 continue，接口照样返回"成功"。运维面表现为"任务启用了却永远不跑"，且没有任何地方说它没跑。
- **改法**：写入口用 APScheduler **实解析**当唯一裁判——`backend/src/scheduler/__init__.py:237 validate_cron`（段数 + 可解析 + 越界一并拒），`api/v1/tasks.py:23 _validate_cron` 把 `ValueError` 转 422，`api/v1/tasks.py:52 update_sync` 与 `:98 scheduler_reload` 回同一形状 `{registered, failed}`：`:195 reload_jobs` 返回 `(registered, failures)`，注册数等于"合法且启用的任务数"，非法 cron 逐条进失败清单（改前返回 `len(tasks)`，是"表里有几行"不是"注册了几个"）。
- **DF-023**：`api/v1/tasks.py:81 run_sync_now` 对禁用任务 409、视图未上线 422，成功时返回 `data.batch_id`；`api/v1/batches.py:83 rerun_batch` 复用同一入口。后台执行统一走 `backend/src/scheduler/__init__.py:45 spawn`（持有引用 + `:53 _task_done` 记异常）——`asyncio.create_task` 的返回值被丢弃时任务可能被 GC、异常永不浮现，改前正是这个形态。`:158 trigger_sync_now` **先落一条 `status='queued'` 批次**再后台跑（`sql/batches.py:5 create_batch` 加 status 参数、`:28 mark_batch_running` 起跑时翻 running），`engine/sync_runner.py:415 run_sync_task` 接受调用方预建的 `batch_id`。
- **DF-031**：僵尸回收 `sql/batches.py:84 mark_zombie_batches` 只圈 `task_type IN ('sync','import')` 的 `running/queued`（消费批次的 running 是别的进程现场，不替人收尾），`COALESCE(NULLIF(error_summary,''), …)` 保住原有错因，由 `backend/src/scheduler/__init__.py:249 reclaim_zombie_batches` 在 `main.py:62` lifespan 连库后、启调度前调用。`next_run_at` 改真回写：`sql/tasks.py:82 set_next_run_at` 新函数，`:223 reload_jobs` 逐个 job 写 `:177 _next_run_of`（APScheduler 的 `next_run_time` 转本地墙钟），cron 非法未注册的任务如实清空。
- **验证**：live B7B-007a/b/c/d（非法/段数错 422 且未落库、合法启用回注册数、reload 的 failed 清单点名非法任务）、031a/b（next_run_at 有值且与库内同一时刻）、023a–d（触发即刻有批次行、queued 被收尾、禁用 409、视图 draft 422 且不留挂起行）、031c–f（引擎造 2 条僵尸→判 failed、探针 consume 批次保持 running、8 条种子批次逐条同 id 同状态未被改写）。单测 `test_out_of_range_cron_is_rejected_at_write_time`、`test_trigger_sync_now_creates_the_queued_batch_first`、`test_spawn_keeps_a_strong_reference_and_logs_the_failure`、`test_zombie_reclaim_only_touches_datafront_own_batches`。

## 二、租约锁与 overlap_policy（DF-008）

- **症状**：`ttl=3600` 写死——进程崩溃后该任务最长空转 1 小时；释放是 GET 再 DEL 两步，中间窗口里别人的新锁会被误删；锁冲突只 `log` 一行就 return，不落批次；`overlap_policy` 在 API/SQL 里有列、引擎与调度器里没有消费点（grep 证实）。
- **改法**：`backend/src/scheduler/__init__.py:62 try_lock`（`set_if_absent` 带 token）、`:68 release_lock`（CAS，非持有者删不掉）、`:74 _renew_loop`（每 `ttl/3` 续租，长批次不被 TTL 截断、崩溃批次仍靠 TTL 自然释放）；TTL 改读 `packages/shared-python/ywjg_common/config.py:191 df_sync_lock_ttl`（默认 900s）。`:89 _acquire_lock` 按 `overlap_policy` 取锁：`skip` 直接失败，`queue` 在 `df_sync_queue_wait`（默认 300s，`DF_SYNC_QUEUE_WAIT`）内有界轮询等待，超时同样落 skipped；`:107 _record_skip` 无论哪种策略都**建一条 `status='skipped'` 批次**并回写任务状态，改前监控页看不到"这个时间点本该跑但没跑"。
- **口径**：`queue` 实现为"等上一批放锁"，不实现"排队补跑"——为补跑排队会与下一轮 cron 叠成不可预测的执行顺序，运维读不到"第几次跑的是哪一轮"。该取舍写进界面文案（`frontend/src/views/TaskCenter.vue` 重叠策略选项 + "等待上限为服务端配置，超时同样记一条 skipped 批次"），不留"选了 queue 就会补跑"的暗示。
- **验证**：live 008a–e（同任务并发触发只有一条真跑、另一条 skipped 且带原因、锁 token 不匹配时不误删、TTL 到期后可再拿锁、skipped 批次在 `/batches` 可筛）；进程内场景 `.logs/qa/b7b_engine.py` 驱动时间窗（HTTP 面无法驱动续租/过期，被测函数是真的，只把外层时钟与夹具换掉）。单测 `test_shared_lease_lock.py` 11 条（第二持有者拿不到、TTL 后复得、只有持有者能续/能删、超容量时锁键豁免、文件往返后租约标记仍在、豁免不干扰过期清扫）+ `test_skip_policy_records_a_skipped_batch` / `test_queue_policy_waits_until_the_previous_batch_finishes` / `test_queue_policy_timeout_records_skip` / `test_lock_is_released_with_the_holder_token`。

## 三、异常映射与资产信息脱敏（DF-011 / 030）

- **DF-011 症状**：源库连不上、驱动缺失、标识符非法一律 `AdapterError` → 兜底 → 客户端只看到"服务器内部错误"，日志里只有异常名没有堆栈；分页入参负数直接 500。
- **改法**：先在源头转译——`backend/src/engine/source_adapter.py:43 _call` 把 oracledb/pymssql 自己的 `OperationalError/DriverError` 包成 `AdapterError`（带动作与对象名），三个调用面（`_connect` / `discover` / `SourceSession._execute`）同口径；再映射出口 `backend/src/core/exceptions.py:45 register_service_handlers` → **502**（上游不可达），响应体经 `backend/src/core/redact.py:21 mask_error` 脱敏；`api/v1/views.py:326 preview_run` 等分页入参改 `Query(ge=1, le=500)`；共享层兜底 `packages/shared-python/ywjg_common/exceptions.py:221-234` 改 `logger.exception` + trace_id 进 body 与响应头（六服务同批受益，登记见 `status/shared-packages.md`）。MySQL 1062/1451 由共享 `IntegrityError` handler（`:193`）分别给 409 唯一冲突、409 外键拦截，不再冒 500。
- **DF-030 症状**：连接行物理 DELETE（历史批次指向悬空）、凭据变更零审计、`last_test_msg` 里存着驱动原文（`ORA-12541 TNS:no listener` 前后带 `HOST=/PORT=/SERVICE_NAME=/USER=`）并被列表接口原样回显——这是把院内资产拓扑交给任何能读监控页的人。
- **改法**：软删（`sql/connections.py:76 delete_connection` 改 `UPDATE is_deleted=1, deleted_at=UNIX_TIMESTAMP(NOW(3))*1000`，列与 `ix_conn_alive` 由 V5 建，读取路径一律 `WHERE is_deleted=0`）；删除守卫分家（`api/v1/connections.py:136 delete_connection` 先用 `sql/connections.py:40 count_views_using` 区分 404 不存在 / 409 被 N 个视图引用，改前两者共用一条消息）；审计走 `api/v1/connections.py:51 _audit_change` 显式 `CALL public.sp_audit_log`（df_* 域无触发器，V2 触发器只覆盖 public），before/after 由 `:70 _audit_view` 生成——**不含 `password_enc`**，凭据变更只记 `password_changed` 布尔；脱敏在**出口**（`:44 _conn_public`）与**落库前**（`:153 test_connection` 落库存掩本文、原文只进 logger）两处做，库里历史脏文本不回显但排障时仍在原位可读。
- **验证**：live 011a–e（无 Oracle 实例时探针连接 → 502 且毫秒级返回、`X-Trace-Id` 与 `body.data.trace_id` 同源、502 响应体不含口令/堆栈/SQL、测试连接失败回 200+ok=false 且落库文本已脱敏）、030a–h（被引用 409、历史 TNS 文本经 GET 五处资产信息全无而 `ORA-12541` 保留、改口令密文更换且不含明文、三类留痕齐、解绑后软删成功且列表不再返回）。单测 `test_adapter_error_maps_to_502_with_trace_id` / `test_adapter_error_502_body_is_redacted_of_asset_info` / `test_unknown_exception_still_maps_to_500_not_502` / `test_mask_error_*` 五条 / `test_connection_audit_carries_no_credential`。

## 四、元数据发现、对账与 DDL（DF-014 / 018 / 033 + V5）

- **DF-014 症状**：`discover` 出来的字段清单直接覆盖人工映射（同名直通、事务内 `replace_field_maps` 全量重写），且这条路径**绕过了 B7a 新加的映射校验**——同一张 `df_field_map` 两套口径：人工保存有校验、自动发现没有。
- **改法**：`api/v1/views.py:190 discover_fields` 改**增量补齐**——先读现有映射（`:208 existing`）原样保留，只对"源字段尚未映射"的同名直通追加；候选目标列先过 `:210 real_cols`（`sql/views.py:100 table_columns` 读 `information_schema`），ods 表里不存在的列进"待人工处理清单"而不静默写入（`:229` 判定），与人工路径 `:290 _validate_field_maps` 同一套事实来源。
- **DF-018 症状**：对账三条口径全错——行数检查拿 `WHERE sync_batch_id=$1` 的"命中行数"和批次登记数比（幂等重跑必然不等）、`failed` 批次也返回 `ok=True`、POST 每次裸 INSERT 累积重复结果；不存在的批次返回 200"完成 0 项"。
- **改法**：`backend/src/checker/__init__.py:36 check_batch` 先判批次状态，非 success 直接回 `:26 _na`（**只回给调用方、不落库**：`passed` 列是 SMALLINT NOT NULL，N/A 本来就不能落）；重复键检测按 `:105 _dup_key_columns` 取列——优先 ods 真实复合唯一键（`sql/views.py:137 first_unique_key`），退回映射解析出的目标列，改前 `GROUP BY {view['uniq_field']}` 拿**源端大写字段名**当目标列名（1054 或口径错位）；写入 `sql/batches.py:118 add_check_result` 改 `ON DUPLICATE KEY UPDATE`，唯一键 `UNIQUE(batch_id, check_type)` 由 `db/migration/V5__df_audit_and_soft_delete.sql:35` 建（先合并历史重复行，保留最大 id）；`api/v1/batches.py:72 run_checks` 对不存在批次 404，`api/v1/batches.py:57 batch_checks` 把表里的 0/1 转布尔，与 POST 出口同一形状。
- **DF-033 症状**：`generate_ddl` 只按单一 `uniq_field` 拼 `UNIQUE KEY`，与真表复合键永远不一致（live SELECT 复核 `ods_dip_case` 真实唯一键是 `(org_id, bah, jzh)`）；每次点击 INSERT 一条 `df_ddl_history`，无去重、无读端点。
- **改法**：唯一键三级取值 `api/v1/views.py:343 generate_ddl`（现表真实唯一键 > 映射 `pk_yn` > `uniq_field` 直通），缺 `org_id` 补齐租户列、键成员必须都在本次生成的列清单里（否则 422）、TEXT 成员按 191 前缀；返回体带 `{unique_key, unique_key_source, existing_unique_key, matches_existing}` 让"草稿与库内是否一致"一眼可见；去重 `ddl_hash = sha256(ddl)`（`:414`）+ `sql/views.py:149 add_ddl_history` 走 `INSERT IGNORE` + `V5:78` 的 `UNIQUE(view_def_id, ddl_hash)`；新增读端点 `api/v1/views.py:434 list_ddl_history`（`sql/views.py:166/178`）。V5 同时补 `df_connection.is_deleted/deleted_at`（`:83/:100`）与 `ix_conn_alive`（`:114`）。
- **验证**：live 014a–d（发现后人工映射原样、未映射列追加、指向不存在列的源字段进清单不落库、人工 PUT 与自动发现同一拒绝口径）、018a–g（真成功批次→连点两次不累加、行数与独立重算吻合、dup 按真表复合键、失败批 N/A 不落库、不存在批次 404）、033a–d（唯一键=真表 `(org_id,bah,jzh)` 且 `matches_existing=true`、首次 1 行、二次 `deduped=true` 且 `COUNT(DISTINCT ddl_hash)=1`、GET 历史分页）。单测 `test_dup_check_groups_by_target_columns_not_source_names` / `test_dup_check_keeps_org_id` / `test_check_result_write_is_an_upsert` / `test_first_unique_key_returns_the_whole_composite_index_in_order` / `test_add_ddl_history_reports_whether_the_hash_was_new`。

## 五、分页信封与前端契约（DF-025 / 027）

- **改法（后端）**：`api/v1/views.py:120 list_views`（`sql/views.py:5` 补 LIMIT/OFFSET + `:25 count_views`）、`api/v1/batches.py:18 list_batches`（`sql/batches.py:50` 补 OFFSET、`:70 count_batches`）、`api/v1/imports.py:22 list_imports`（改前硬编码 `LIMIT 200`，第 201 条既不显示也不告知）用 `{total, page, page_size, items}`；`api/v1/tasks.py:43 list_sync`、`:118 list_consume`、`api/v1/connections.py:80 list_connections` 用 `{total, items}`；`/batches/stats` 保持裸对象。
- **改法（前端）**：新增类型闸门 `frontend/src/api/types.ts:8` 的 `ListResult<T>/PageResult<T>`，六个列表调用点与 `BatchMonitor.vue` / `FileImport.vue` / `ViewList.vue` / `ConnectionList.vue` 的分页控件同批改（分页组件、页码回到 1、筛选变更重置页）；`api/batches.ts:40 CheckResult` 定住对账行形状。DF-027 三条随出口改造收口：`views/BatchMonitor.vue:214 triggerName` 认后端实际写入的 `cron`、`:207 checkName`/`:210 checkTag` 把 `passed=null` 渲染成"无可对账"（不是通过/不一致二选一）、`api/views.ts:107 PreviewResult.elapsed_ms` 对应 `engine/sync_runner.py:467 test_view_preview` 的真实返回（改前界面永远显示 `undefinedms`）。
- **验证**：live 025a–e（信封字段齐、`total` 等于真表 `COUNT(*)`、`page_size>500`/`page<1` 一律 422、`?limit=-1` 不再 500、stats 仍是裸对象）；前端一侧 `vue-tsc --noEmit` 六份全清 + 类型闸门，**未跑浏览器交互**（DF-027 属静态契约收口，浏览器验收留给 B7c 的 e2e）。单测 `test_view_listing_is_paginated` / `test_batch_listing_offset_follows_the_page_size`。

## 六、复验中真实发现（不在原审计清单里）

| 编号 | 级别 | 发现 | 处置 |
|---|---|---|---|
| — | — | 对账的 dup 检查把**源端大写字段名**当 ods 目标列名拼进 `GROUP BY`（DF-018 描述里只说"口径错误"，实际是 1054/静默空结果两种形态） | 本批按 `information_schema` 真实唯一键取列 + 单测锁住（`test_dup_check_groups_by_target_columns_not_source_names`） |
| — | — | `df_check_result.passed` 是 `SMALLINT NOT NULL`，"本批不可对账"这个三态在表里无处表达 | 口径定为 N/A **只在响应里回 `null`、不落库**；前端 `checkName(null)` 渲染"无可对账"。要落库需改列可空，属迁移批，未在本批擅自加列 |
| — | — | `df_connection.last_test_msg` 存的是驱动原文，含 `HOST/PORT/SERVICE_NAME/USER`，且列表接口原样回显（DF-030 只登记了"回显内部资产信息"，实际暴露面是任何有监控读权限的账号） | 出口 + 落库两处脱敏，库内保留原样（排障现场不丢）；`mask_error` 五条单测覆盖 TNS/URL/显式 conn 值/截断/非空 |
| — | — | `overlap_policy=queue` 若实现为"排队补跑"会与下一轮 cron 叠成不可预测顺序 | 定为**有界等待**（`DF_SYNC_QUEUE_WAIT`，超时落 skipped），口径写进界面文案与状态行 |
| — | — | 续租失败（锁已丢失）时本批仍在写 MySQL，强中断的代价是半批数据 | 如实 `logger.error` 后继续执行；批次完成时 `release_lock` 的 CAS 会跳过释放。重叠代价是幂等 upsert 可承受的重复，小于中断代价 |
| — | — | `asyncio.create_task` 返回值被丢弃时任务可能被 GC、异常永不浮现（DF-023 只写了"不持引用"） | 统一 `scheduler/__init__.py:45 spawn` 持引用 + `_task_done` 记异常，单测断言异常确实进日志 |

## 七、残留与下一批

- **B7c（前端契约 / 数据面）**：DF-010（`FileImport.vue:51/55/175-181` 仍判 `status==='success'/'partial'`、读 `total_rows/inserted/error_rows`，后端 `engine/file_importer.py:288` 实际回 `{status:"imported", imported, total, errors}`；`STATUS_NAMES` 缺 `imported/rejected`）、DF-013（`sql/preview.py:4` 子串脱敏，需产品定敏感列清单）、DF-019（预览 `SELECT *` + 全表 COUNT + 深 OFFSET）+ DF-009b（整批改后台异步作业）口径决策。DF-027 已随本批收口，不在 B7c 清单里。
- **B8 infra**：DF-012（`env.conf:29` 占位密钥仍在库、`start-prod.sh:52-54` 仍只校验长度）；**跨机部署必须 Redis 的启动强约束**（DF-008/DF-028 残留，prod 脚本目前只 WARN）。
- **迁移批**：DF-029（`df_connection UNIQUE(conn_name)`——软删行会占名，需与软删口径一起定；ods 子表组合键 NON_UNIQUE；`df_import_file.batch_id` / `df_batch.view_def_id` 无 FK）；`df_*` 域审计触发器（本批用 API 层 `sp_audit_log` 显式留痕替代，触发器建在 datafront 域属跨域动作，需另行评审）。
- **产品口径**：DF-021（org_id 贯通 vs 单机构断言）、`df_field_map.value_map_id`/dict 值域映射功能去留（B7a 已按"不支持"拒绝配置）。

## 八、本批 harness 补充纪律

1. **大改之后锚点必漂，改台账要跑机闸而不是回头人读**：B7a 落地的 70 条 `路径:行号` 在 B7b 改动后漂走 20 余处（`views.py` 加了校验函数、`source_adapter.py` 加了取样语句，整片下移）。订正用一个映射表脚本（`.logs/qa/b7_anchor_fix.mjs`，旧锚点→新锚点，命中即全量替换）比逐条手改可靠，且不会因为"同一锚点出现多次"漏改。
2. **闸门看不见两类错，要各补一道**：① **同行相对引用**（`` `:109 ix_conn_alive` ``、`` `:52 _safe_src_ident` ``）不带文件名，`路径:行号` 正则抓不到；② **语义漂移**——行号能定位且非空，但指向的是别的函数（`sync_runner.py:459` 漂到 `finish_batch` 调用行，闸门照样 PASS）。`.logs/qa/b7_anchor_context.mjs` 把"文中该锚点前后的正文"与"实际那一行"并排打印，专治这两类；本轮就是靠它抓出 6 处闸门放过的错位。
3. **索引根要跟着收敛走**：B7a 后兜底 handler 在 `packages/shared-python`，本批前端类型闸门在 `packages/shared`，`.logs/qa/b7_anchor_gate.mjs` 的索引根现在是三棵（`services/data-front`、`packages/shared-python`、`packages/shared`）。少一棵会把正确引用判成 FAIL——这是把人往错误方向带的 FAIL，比漏 FAIL 更坏。
4. **进程内场景补 HTTP 面驱动不到的四件事**：租锁时间窗、降级文件存储的实例态、僵尸回收与 `next_run_at` 的调度器入口、源端列清单。判据不变：**被测函数是真的**，只把最外层"外部 HIS/时钟"换成夹具（`.logs/qa/b7b_engine.py`），与 B7a 同一口径；能在 HTTP 面上验的一律不许用场景代替（018/025/030/031/033 全部走真接口 + 真表独立重算）。
5. **写路径探针统一标记并断言零残留**：本批新增 PUT 任务、POST 重载、POST 触发、连接 CRUD、映射 POST、generate-ddl、对账 POST 七类写口，探针统一 `QAB7B` 标记，`B7B-CLEAN…CLEAN5` 逐张台账表断言回到基线、17/19/21/22 四条任务与 3/17/19/21/22 五条视图种子还原、8 条种子 consume 批次存活；`public.audit_log` 只追加不删，清理脚本改为**报出本批新增行数**而不是抹掉痕迹（抹审计行等于毁现场）。
6. **改了契约要回头重跑上一批的 harness，旧断言会"假失败"**：DF-025 把 `GET /imports`、`GET /batches` 从裸数组换成分页信封，B7a 的 `.logs/qa/b7_verify.mjs` 直接 `impList.map(...)` 撞 `TypeError`——这不是 B7a 的缺陷回归，是契约搬家。订正只动读取形状（`data.items` + `data.total`，并把 `limit=200` 换成 `page=1&page_size=200`），断言语义一条不减：`DF-003c` 仍要求"10 次上传只留 8 条、状态两态、`status==='imported'` 与 `error_msg` 互斥"，`DF-022d` 仍要求能按 `task_type=import` 筛出批次。改完全量重跑：**55/55 PASS · 0 FAIL**。同一轮还发现崩溃会把 5 条 `QAB7` 探针行留在 `datafront.ods_schedule` 里，而 harness 的基线闸门拒脏库——单独跑一次 `.logs/qa/b7_teardown.mjs`（引擎 `teardown` 场景，顺带还原 3/17/19/21/22 五条视图种子）即可复用，不要手删数据。**登记口径同步**：B7a harness 里 `register('DF-011'…)`/`register('DF-014'…)` 原本写"B7b 批"，现已改为点名 B7b 的收口断言（B7B-011a~e、B7B-014a~e），避免台账说"已修"而 harness 还在喊"待修"。

# data-front 修复记录（2026-10-23 · B7c 批：前端契约 / 数据面）

## 本轮切分与总体结论

B7c 是 B7 的最后一段：DF-010（导入结果契约对不上）、DF-013（预览脱敏按子串）、DF-019（预览 `SELECT *` / 每页全表 COUNT / 深 OFFSET 无界）三条，加共享包 SHR-025（写死 `/auth/login`），以及 DF-009b 的口径决策。

三条同一病灶：**界面/数据面拿去判断的"事实"，和服务端真正产出的那份"事实"不是同一个**。DF-010 前端读 `status==='success'/'partial'` 与 `total_rows/inserted/error_rows`，后端 B7a 已改成 `imported/rejected/duplicate` 与 `imported/total/errors/batch_id/import_id`——结果是**三个状态全部落到 else 分支**：成功显示"导入失败"，拒绝显示"导入失败"，重复文件也显示"导入失败"，而成功导入的行数永远是 `undefined`。DF-013 脱敏按 `yb`/`dh` 子串命中，把 `fybl`（费用比例）、`yblx`（医保类型）、`ybjg`（医保机构）、`jybls` 一起打成 `****`，真正的 `xm`/`bah`/`patient_id`/`sfzh` 反而明文——**该藏的没藏，该看的看不见**。DF-019 单页 `SELECT *` 打在 217 列的 `ods_ba` 上、每翻一页一次全表 `COUNT(*)`、`page=9999999999999` 照跑。SHR-025 是同一形状的第五个实例：服务端没有 `/auth/login`，store 却毫无条件地打过去，用户看到的是 404 而不是"本服务由门户登录"。

三条的修法都按**单一事实来源**落：导入契约以后端返回体为准并把前端类型钉死；脱敏清单以 `information_schema` 取证出的真实列名为准（精确名单 + 字符类型闸门），不做子串猜测；预览的列、行数、可翻范围全部由服务端计算并随响应下发，前端只渲染。

结果：live `.logs/qa/b7c_verify.mjs` **25/25 PASS · 0 FAIL · 1 registered**（DF-009b 为决策登记）；`pytest qa-tests/unit -q` **250 passed**（B7b 时 203，本批净增 47）；六份 SPA `vue-tsc --noEmit` 各 **exit=0 且零输出行**；B7a harness **55/55**、B7b harness **63/63** 全量复跑无回归。

## 一、导入结果契约（DF-010）✅

**根因**：B7a 把后端从"部分成功 + 逐行计数"改成"整批三态"（`engine/file_importer.py:233 import_file`，`:244` 回 `duplicate`、`:288` 回 `imported`、`:313` 回 `rejected`），但前端没跟着搬：`FileImport.vue:51/55` 仍判 `'success'/'partial'`、读 `total_rows/inserted/error_rows`，`STATUS_NAMES` 也只认 `success/partial/failed`。**契约搬家只搬了一半，比不搬更坏**——改前至少成功会显示成功，改后三态全落 else。

**处置**：
- 类型层先钉死：`services/data-front/frontend/src/api/imports.ts:20` 定义 `ImportStatus = 'imported' | 'rejected' | 'duplicate'`，`ImportResult` 逐字段对齐后端（`status/imported/total/errors/batch_id/import_id`），`total` 允许 `null`（duplicate 不解析文件）。
- 展示层按三态各自成句：`FileImport.vue:146 RESULT_META` 给 `imported: success/导入成功`、`rejected: error/整批拒绝（未写入任何行）`、`duplicate: warning/重复文件（幂等跳过）`；`:54` 结果块改读 `total/imported`，duplicate 单独显示首次成功记录号（`import_id`），不再把"没解析"渲染成"0 行"。
- 历史表状态码补齐 `imported/rejected`（`FileImport.vue:137 STATUS_NAMES`），否则导入历史列对每条新记录都显示原始英文码。
- 上传接受列表收到 `.xlsx,.csv`（`FileImport.vue:33`）：服务端 DF-016 已把 `.xls` 明确拒绝（无 `xlrd`），前端不该再给这个选项。
- 三态消息按状态分派（`FileImport.vue:188`），成功消息带上 `imported/total` 两个真值。

**验证**：live `DF-010a`（成功返回六字段齐备）、`DF-010b`（`total_rows/inserted/error_rows` 三个改前字段**一个都不在**返回体里）、`DF-010c`（返回体字段集合与前端 `ImportResult` 声明逐项相等：多字段界面读不到、少字段是 `undefined`，两个方向都断言）、`DF-010d`（同哈希重传 → `duplicate` + `total=null` + 指向首次 `batch_id`）、`DF-010e`（坏文件 → `rejected`、`imported=0`、`total` 仍为解析到的行数、`errors` 非空）、`DF-010f`（源码闸门：`FileImport.vue` 里不再出现 `status === 'success'` / `'partial'` / `total_rows`）、`DF-010g`（前端类型的三态枚举与后端实现一致）、`DF-010h`（前端 `accept` 与后端 `_ALLOWED_EXT` 同步）。

**残留**：只做了静态契约收口 + live 接口断言，**未跑浏览器交互**（上传按钮 → 结果卡片的三态渲染没有逐个点过），浏览器验收留给后续 e2e 批；`vue-tsc` 能保证字段名对，保证不了"文案是否读得懂"。

## 二、预览脱敏（DF-013）✅

**根因**：改前按列名**子串**命中（`yb`、`dh`、`xm`…）就整列打码。两个方向的错都在：① 误伤——`fybl/yblx/ybjg/ybjsdj/rybf/cybf/jybls/ybdm/zzys_yb_code/xmgg/diag_name` 等业务列因含子串被打成 `****`，预览页对 DIP/医保分析基本不可用；② 漏打——`patient_id/visit_id/bah/sfzh/psn_no/setl_id/mdtrt_id` 这些真正的个人标识一个都不含那些子串，全部明文出院。

**处置**：
- 清单改**精确列名**，按 `datafront` 真实 schema 取证：`services/data-front/backend/src/sql/preview.py:30 SENSITIVE_COLUMNS` 分四组（身份/就诊标识、患者与联系人姓名、电话、详细住址），`zzys_xm/ysxm` 等医生姓名列**不在内**（执业信息不是隐私，科室/医生维度分析要用）。
- 加**字符类型闸门**（`sql/preview.py:53 is_sensitive`，`_TEXT_TYPES` 在 `:48`）：只有字符型列才谈得上"个人信息"。取证时发现 `ods_dip_case.dz` 是 `DECIMAL`，语义是**点数**而不是地址——同名不同义，按类型豁免。未知类型按 `is_sensitive` 的"给了类型但不在白名单"路径**不放行**（fail-closed）。
- 分类打码（`sql/preview.py:61 mask_value`）：姓名保留首字（`张**`），详细住址只留前 6 字符、不足 6 字符整段 `****`，其余标识长值保留前 3 后 4、短值整段 `****`；非敏感列**保持原类型**（数字/日期不被 `str()` 成字符串），只对超长文本截断 120 字符。
- 省/市/县三级粗粒度行政区**不脱敏**（区域分析要用），只打街道与完整地址——这条边界写进清单注释，免得下一轮有人"补全"。

**验证**：新建 `qa-tests/unit/test_datafront_preview.py` **47 条**，正反两侧都锁：每个敏感列名逐个断言脱敏形态、业务列逐个断言原样通过、`dz` 的 DECIMAL 类型豁免、未知类型 fail-closed、非敏感值类型不变。live `DF-013a`（姓名/病案号/就诊号脱敏）、`DF-013b`（`dz` 原值 + `fybl/yblx` 原样）、`DF-013c`（`ods_ba` 六个身份字段全部脱敏）、`DF-013d`（`yb` 子串业务列不再误伤——这条是**改前必错**：改前 `ybjg` 整列 `****`）、`DF-013e`（医保标识 `psn_no/setl_id/mdtrt_id/zyh` 脱敏）、`DF-013f`（源码闸门：脱敏判定不再出现子串匹配）。

**残留（流程约束，不是缺陷）**：精确名单是**当前 schema 的快照**。新增 ods 列若属个人信息，需要产品/安全复核后手工加入——这是刻意不做自动推断的代价，已写进清单注释。`df_field_map` 里配置的敏感源字段不在此列（ods 表结构才是唯一事实来源）。

## 三、预览数据面（DF-019）✅

**根因**：`SELECT *` 打在 217 列的 `ods_ba` 上（`dh` 是第 82 列、`dz` 第 90 列），单页响应可打爆网关；每翻一页一次全表 `COUNT(*)`；`page` 无下界、`page_size` 无上界，`page=9999999999999` 照跑深 OFFSET（全表扫 + 丢弃）。

**处置**：
- 服务端定边界：`sql/preview.py:22 PREVIEW_MAX_COLUMNS=80`、`:24 PREVIEW_MAX_OFFSET=10000`、`:26 COUNT_CACHE_TTL=30.0`。
- **显式列投影**（`sql/preview.py:78 preview_columns` 取前 80 列并回报总列数；`:87 preview_rows` 按列名拼 `SELECT`，`*` 彻底消失）；`_id` 是各 ods 表首列，天然落在前 80 内，排序仍稳定。
- **COUNT 短缓存**（`:99 count_rows`，按表 30 秒 TTL）：同步/导入落数后最多 30 秒看到旧值，换的是每翻一页少一次全表 COUNT；这是有意的取舍，不是 bug。
- **入参与深翻页**：`api/v1/preview.py:22 page: Query(1, ge=1)`、`:23 page_size: Query(50, ge=1, le=200)`、`:29` 当 `offset > 10000` 直接 422 并说明原因（改前静默执行）。
- **响应自描述**（`:44`）：除 `total/page/page_size/rows` 外，回 `columns`（服务端实际投影列）、`total_columns`、`columns_truncated`——前端不再自己猜有哪些列（改前用页内第一行的 key 当表头，空页就没有列）。
- 前端：`api/preview.ts:23` 的 `PREVIEW_MAX_OFFSET` 与后端对齐；`DataPreview.vue:79` 引用同一常量，`:96 pageTotal` 把分页上限夹到 `OFFSET_MAX + pageSize`，`:49` 列被截断时给警告条而不是让用户以为表只有 80 列；换表时清空 `cols`（改前上一张表的表头会残留）。

**验证**：live `DF-019a`（`ods_ba` 217 列 → 只投影 80、`total_columns=217`、`columns_truncated=true`）、`DF-019b`（响应行只剩投影列，`dh`/`dz` 不在内——`SELECT *` 已消失）、`DF-019c`（`total` 与 mysql2 独立 `COUNT(*)` 相等）、`DF-019d`（`page=2&page_size=1` 取到的正是真表 `_id` 降序第 2 行）、`DF-019e`（`page=9999999999999` / `page=0` / `page_size=201` 一律 422）、`DF-019f`（TTL 内插新行，`total` 不变）、`DF-019g`（等 31 秒后 `total` 回源看到新行）。单测另锁常量上下界、投影列数、SQL 不含 `*`、缓存窗口内外与按表隔离。

## 四、共享认证（SHR-025）✅

**根因**：`packages/shared/src/auth/index.ts` 无条件把登录打到 `/auth/login`。data-front 由统一门户下发 token，服务端**根本没有这个端点**——用户在 data-front 登录页点登录，拿到的是 404 "Not Found"，看不出"这个服务不提供本地账号"。

**处置**：`createAuthStore(apiBase, options)` 增 `AuthStoreOptions.enableLocalLogin`（`auth/index.ts:43`），`:53` 只把显式 `false` 当关闭（默认仍为 true，六个 SPA 的行为不因共享包升级而变），`:114` 关闭时抛一句能读懂的话："当前服务不提供本地账号登录，请从统一门户进入"。data-front 在 `services/data-front/frontend/src/stores/auth.ts:7` 显式传 `false`。

**验证**：live `SHR-025a` 真打 `/api/v1/df/auth/login` → **404**（坐实服务端确实没有这个端点，改前 store 就是往这里打）；`SHR-025b` 源码闸门断言选项存在、默认值语义正确、data-front 显式关闭。

**残留**：登录页入口本身是否隐藏属路由/门户层，本批只保证"调了会得到明确报错"，不替门户决定 data-front 是否还有登录页。

## 五、DF-009b 口径决策（不修，登记）

导入是否改后台作业：**保持同步，登记为已决策**。理由：单文件 ≤50MB，解析与写库已在线程池/单事务内完成，接口超时内的耗时可控；改后台作业需要任务队列、进度回传、断点续传三套契约，而现有 `df_batch` + 监控页只能表达"开始/结束"，表达不了"第 37% 行"。等真有 >50MB 需求时，按"新功能"立项而不是当缺陷修。live harness 以 `register('DF-009b', …)` 落这条决策，不给"待修"计数。

## 六、复验中真实发现（不在原审计清单里）

| 编号 | 级别 | 发现 | 处置 |
|---|---|---|---|
| — | — | 脱敏清单漏了 `visit_id`（23 张 ods 表**每张都有**）与 `csd`（出生地） | 补进 `SENSITIVE_COLUMNS` 与地址集合，单测与 live 探针同步加列。这是"按子串改精确名单"时最容易发生的**反向漏项**——改前 `visit_id` 不含任何敏感子串，一直是明文 |
| — | — | `ods_dip_case.dz` 是 `DECIMAL` 点数，与地址列同名 | 引入字符类型闸门，并加"未知类型 fail-closed"单测 |
| — | — | 预览改前用页内第一行的 key 当表头 | 服务端回 `columns`，空页也有表头；换表清空旧列 |
| — | — | 前端 `accept` 仍列 `.xls`，但服务端 DF-016 已明确拒绝 | 前端去掉 `.xls`，并加 `DF-010h` 断言两侧扩展名同步 |

## 七、残留与下一批

- **B7 单元残余清零**：DF-009b 已定案（不计未修）；台账 `data-front.md` 的未修仍为 **1**，即已移归 B8 infra 的 DF-012（env.conf 占位密钥 / 启动脚本弱校验），不属本单元。
- **B8 infra**：DF-012（`env.conf` 占位密钥 + `start-prod.sh` 只校验长度）与 DF-028 残留（跨机部署必须 Redis 的启动强约束目前只 WARN），加 30 条 INFRA 项。
- **迁移批**：DF-029（`df_connection UNIQUE(conn_name)` 与软删口径）、DF-030 同源的 `v_drg_mr_wide` 重建、DF-021（`org_id` 贯通）仍按原归属延后。
- **前端浏览器验收**：DF-010 三态卡片与 DF-019 截断提示只做了类型/live 接口级验证，未点过真实上传与翻页；与 B7b 的 DF-027 一起留给 e2e 批。

## 八、本批 harness 纪律

1. **源码闸门要避开"同名合法用法"**：`DF-010f` 最初用 `/success/` 判前端是否还在读旧状态，结果把 Element Plus 的 `type: 'success'`（三态卡片本来就要用）一起判红。改成 `!/status === 'success'/` 后才对准真正的旧判定。**闸门正则写宽了会把正确实现判成回归**，这类假 FAIL 会逼人改错代码。
2. **夹具要"生成一次、复用多次"**：xlsx 每次重新生成会写入新的内嵌时间戳，哈希就变了——"重复文件"场景因此永远走不到 duplicate 分支。改为 `goodXlsx` 生成一次复用，`DF-010d` 才真的命中幂等路径。
3. **`information_schema` 查询别用 `DATABASE()` 兜底**：mysql2 连接没有默认库时 `DATABASE()` 为 NULL，`DF-019a` 的列数断言因此假失败。显式写 `table_schema='datafront'`。
4. **断言不许有 `|| true`**：`DF-019d` 第一版是 `check(..., cond || true)`，形同虚设；且顺序错了（先查第 2 页、后插第 2 行）。改成先插入真第二行、再比对 `_id`，这条断言才有判别力。**写的时候就要问：改前会不会也 PASS？**
5. **TTL 类断言要真的等**：COUNT 缓存 30 秒，`DF-019g` 实测等 31 秒。用假时钟不算数（live 验的是装配好的真实进程），等待时长写进 harness 注释避免下次有人"优化"掉。
6. **探针零残留照旧**：本批写入 `ods_dip_case`/`ods_ba`/`ods_ba_index` 的 `QAB7` 探针、view-22 的映射与导入记录全部回收，五条视图种子回到 draft；跑完用引擎 `teardown` 复核，不手删。
