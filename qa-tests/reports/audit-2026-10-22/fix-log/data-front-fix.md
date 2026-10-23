# data-front 修复记录（2026-10-23 · B7a 批：同步 / 导入写侧）

执行者：修复子代理 · 基线 `fix/audit-2026-1022` @ df5a8a8（B6 之后）
范围：`services/data-front/backend/{src/engine,src/api/v1,src/sql,db/migration}` + 单测 `qa-tests/unit/test_datafront_sync_engine.py`。**含一条 DDL 尾迁移 V4**（`df_watermark.watermark_pk`），已在 3308 验证库应用。B7b（配置/调度/监控）与 B7c（前端契约/数据面）另批。

## 本轮切分与总体结论

15 条同源缺陷一次收口，根因高度集中在三处：

- **"配置里存的是源端名字"没人当真**：DF-001（白名单只认小写，23 条大写种子读得出、存不回）、DF-005（`columns=["*"]` 被当列名过白名单，试跑恒 500）、DF-024（`uniq_field` 可以填没映射的列、目标列可以重复、幽灵列直通）、DF-033 的一半（DDL 用源端字段名拼索引）。修法是**两套标识符命名空间**：源端走大小写宽容的单段白名单，目标端只认小写，中间靠 `df_field_map` 解析（`sync_runner.py:245 _target_col`）。
- **"增量"没有游标右半 + 写路径逐条往返**：DF-002（`wm > :v` + OFFSET + 先推水位，同水位跨页永久漏拉）、DF-032（每页新建源连接、事务内 for 循环逐条 execute）、DF-020（驱动零超时，一个挂住的视图能吃满 `to_thread` 线程池）、DF-026（`DISTINCT … LIMIT 5000` 无排序，第 5001 组起永久拉不到）。修法是 keyset 复合游标（`(水位, 唯一键)`，配套 V4 列）+ 一次跑批一个 `SourceSession` + 一页一条多值 upsert。
- **"导入成功"没有语义**：DF-003（逐行自动提交，第 3 行报错前两行已落库却判 success）、DF-015（同哈希一律拒绝，被拒文件永不可重试且重传撞唯一键冒 500）、DF-016（`.xls`/GBK 声明支持实际必失败）、DF-017（`required/pk/trim/upper` 全未实现，缺列静默按 NULL 写）、DF-009（整份文件先进内存再判上限、hash+解析在事件循环里）、DF-022（导入批次记 `task_type='sync' + task_id=0`，重跑按钮提示"已触发"但 `_run_with_lock(0)` 静默 return）。修法是单一权威取值层 `value_ops.py` + 整批一事务 + 台账先于解析 + 导入批次真实归属。

闸门：**`.logs/qa/b7_verify.mjs` 55/55 PASS · 0 FAIL · 6 登记待修（DF-005b / 009b / 011 / 014 / 021 / 029）**；`pytest qa-tests/unit -q` **131 passed**（本批新增 `test_datafront_sync_engine.py` 38 条）；`qa-tests/schema_check.py` **ERROR=0 / KNOWN-VIOLATION=5 / exit 0**。

**file:line 闸门（沿用 B6 纪律）**：`.logs/qa/b7_anchor_gate.mjs` 本批末尾 **70/70 唯一定位 · 0 FAIL**（首轮 44/64 · 20 FAIL，逐条订正后转绿；散文里描述"改前"的历史锚点已改成不带 `路径:行号` 的叙述，否则闸门会拿当前文件去核一个已经不存在的行位——这一条在复跑时又触发过 2 FAIL）。做法：从两份 md 抽全部 `路径:行号`，在 `services/data-front` + `packages/shared-python` 两棵索引树里按后缀匹配——**命中多份即判 FAIL**（`api/v1/` 与 `sql/` 下同名文件是真实存在的，取第一份会给出"行号非空但指向另一个文件"的假绿）、区间越界与整段空白也判 FAIL、每条 PASS 都打印实际行内容供人工对语义。首轮 20 FAIL 自审出三类问题：① 裸文件名在 `api/v1/` 与 `sql/` 各有一份（views / batches / tasks / imports / preview / connections），统一加 `api/v1/` 前缀；② 行号漂移——`sql/views.py` 的 DELETE 从 66 漂到 73、DF-033 的两处从 229-233 / 240-246 漂到 333-337 / 344-350、DF-011 与 DF-031 的兜底 handler 已随 B1 收敛到 `packages/shared-python/ywjg_common/exceptions.py:203-213`（本单元那份只是 32 行的 shim，原锚点早已越界）；③ 指向已消失的实现位置——DF-014 的同步期校验、DF-021 曾在 `file_importer.py` 里找 org_id，B7a 后唯一来源是 `sync_runner.py:71` 的 `_CONST_COL`，导入侧经 `file_importer.py:270` `value_plan` 复用。教训在 B6 那条之上再加一条：**大改之后行号必漂，静态台账里"未修"行的锚点也要同趟复核**，且**同名文件必须带目录前缀**，否则下一批照着行号去看的是无关代码或另一个文件。

**工具形态**：harness 用 Node 写（用户定案）。`.logs/qa/b7_lib.mjs`（Portal 登录后调 :8007 + `mysql2` 真表重算 + `scenario`/`check`/`register`）、`.logs/qa/b7_engine.py`（**引擎场景驱动器**）、`.logs/qa/b7_verify.mjs`。本机无 Oracle/SQL Server 实例，也没有可用 HIS：驱动器只替换最外层的 `SourceSession`（喂夹具行），`sync_runner` / `file_importer` / `value_ops` / 生成的 SQL / MySQL 3308 全部真实执行——断言的是引擎真的发出了什么语句、库里真的变成了什么。

**探针集**（`QAB7` / `QAB7R*` 标记）：探针连接 1 条（用 :8007 同一把 AES 密钥加密，验证解密链路）、探针视图 5 条（19 schedule 增量 / 17 dict_dept 全量 / 21 drug_ddd 配置回归 / 22 brxx 文件导入 / 3 diag 整组刷新）、`ods_ba` 就诊号 5100 个（专门跨过改前的 `LIMIT 5000`）。`.logs/qa/b7_backup_viewdef.json` 存 23 条 `df_view_def` 原快照，`teardown` 还原被 PUT 改动的种子配置并回收全部探针行（B7-CLEAN / B7-CLEAN2 断言 5 张 ods 表与 df_* 台账零残留）。8 条种子 consume 批次保留；`public.audit_log` 只增不删。

---

## 一、配置与元数据（DF-001 / 004 / 005 / 024）

### DF-001 【P0】大小写白名单 ✅
- 根因：`IDENT_RE=^[a-z_][a-z0-9_]*$` 是**目标端**口径，却被拿去校验**源端**标识符。Oracle 数据字典里 `CMS_V_BA_CHS / RELATION_FIELD / UPDATE_DATE` 就是大写，23 条种子读得出、PUT 回传必 422，三模式同步在 `_src_safe` 就炸。
- 文件：`source_adapter.py:22` `IDENT_RE=^[A-Za-z][A-Za-z0-9_$#]{0,127}$`（只允许单段：不含点、引号、空白、分号，拼接进 SQL 安全）；API 侧 `api/v1/views.py:36 _SRC_FIELDS` 只对这四个键用 `:51 _safe_src_ident`，目标表/列仍走 `sync_runner.py:27 PG_IDENT_RE` 小写白名单；`generate_ddl` `api/v1/views.py:322` 把源端 `uniq_field` 解析成目标列再拼 `UNIQUE KEY`。
- 验证：live 001a PUT /views/21 原样回传 `CMS_V_DRUG_DDD`/`YPBM` → 200；001b `X; DROP TABLE ywjg.t` → 422；001c 大写源字段+小写目标列映射保存 → 200；001d DDL 文本含 `UNIQUE KEY (\`org_id\`, \`ypbm\`)` 且不含 `\`YPBM\``。单测锁"大小写都收、注入形态全拒"。

### DF-004 【P1】PUT 覆盖式更新清空未传字段 ✅
- 根因：`update_view` 用 `body.dict()`（未传字段是模型默认值），PUT 只改备注会把 `sync_mode` 抹成 `incremental`、`uniq_field` 抹成 `""`、`status` 抹成 `draft`——配置整条回退到初值，而接口回 200。
- 文件：`api/v1/views.py:150` 改 `body.model_dump(exclude_unset=True)`；`sql/views.py:41 update_view` 按传入键动态 SET；`api/v1/views.py:75 _validate_view_state` 校验**合并后的状态**（模式↔水位/关系字段一致性），不是只校验本次 payload。
- 验证：live 004 只 PUT `remark` → 200，`sync_mode/uniq_field/source_object/status` 四项与改前逐字节相同。

### DF-005 【P1】试跑恒 500 ✅（错误形状残留 → DF-005b/DF-011）
- 根因：`preview_run` 把 `columns=["*"]` 交给逐列 `_assert_ident`，`*` 必然不过白名单 → `AdapterError` 冒成裸 500。点"试跑"这个按钮从来没成功过。
- 文件：取样走独立语句 `source_adapter.py:134 sample_sql`（`SELECT * FROM {obj} FETCH FIRST n ROWS ONLY` / `SELECT TOP n`），只校验对象名，`*` 不进列白名单；`sync_runner.py:459 test_view_preview` 返回 rows/total/columns/空值率/耗时。
- 验证：live 005a 引擎场景 5 行 7 列、空值率与耗时齐全、SQL 文本即 `SELECT * FROM CMS_V_SCHEDULE FETCH FIRST 100 ROWS ONLY`。单测 `test_sample_sql_never_validates_star_as_a_column`。
- **残留**：HTTP 层错误形状（`AdapterError`→422/502 而非 500）本轮登记为 DF-005b，与 DF-011 同根，归 B7b。本机 live 只能得到 `DPY-6005 [WinError 10061]`（无 Oracle 实例），这是诚实的失败形状。

### DF-024 【P2】映射集合不校验 ✅
- 根因：目标列可重复（后一条覆盖前一条）、可填 ods 表里不存在的列（静默丢列）、`uniq_field` 可以不在映射里（运行期才炸）、增量模式可以没有水位字段、整组刷新可以没有 relation_field——**全部在配置期放行、在跑批期失败**。
- 文件：`api/v1/views.py:240 _validate_field_maps`（目标列集合唯一 + 目标列必须存在于 ods 真实结构，走 `information_schema`）；`api/v1/views.py:75 _validate_view_state`（`uniq_field` 必在映射源字段清单内、`incremental` 必有水位、`group_refresh` 必有 relation_field）；被拒的 PUT/POST 不落库。运行期 `sync_runner.py:245 _target_col` 用映射解析目标列，不再把源端字段名当列名拼 SQL。
- 验证：live 024a 重复目标列 422；024b 幽灵列 422；024c uniq 不在映射 422；024d 切增量无水位 422；024e 被拒 PUT 未落库（库里 `uniq_field` 仍是 `UNIQ_FIELD`）；024f 主键列为空整批拒绝（`file_importer.py:182`——唯一键成员为空时 MySQL 唯一索引判不相等，重复行会永久堆积）。

---

## 二、同步引擎（DF-002 / 006 / 020 / 026 / 032）

### DF-002 【P0】增量水位确定性漏数 ✅
- 根因（三个叠在一起）：① `WHERE wm > :v` + `OFFSET n` 翻页，同一水位值跨页时"等于当前水位"的行被 `>` 排除又不在下一页起点，**永久漏拉**；② OFFSET 没有稳定排序前提，源库返回顺序一变就重复或跳过；③ 先推进水位再写库，写失败也回不来。另外水位值按文本比较，`'2026-1-5' > '2026-01-06'` 这种字典序错觉。
- 文件：`source_adapter.py:143 page_sql` 生成 `(wm > :p1 OR (wm = :p2 AND key > :p3)) ORDER BY wm, key OFFSET 0 ROWS FETCH NEXT n`（keyset，每行恰好拉取一次）；`value_ops.py:120 dump_value` / `:132 cast_value` 按**源列类型**把水位文本还原成日期/数值绑定变量；`sync_runner.py:260 _run_incremental` 只在批次成功后推进、水位为 NULL 直接 `SyncError`、`:253 _cursor_of` 游标未推进守卫防死循环；迁移 `V4__df_watermark_keyset.sql` 补 `watermark_pk TEXT NULL`（幂等：information_schema 守卫 + PREPARE/EXECUTE，不改任何已应用版本）。
- 验证（batch_size=2、源端三条同水位跨页）：live 002a NULL 水位整批失败、零写入、水位记录不建；002b S1–S5 各一行，与页边界同水位的 S3 未漏；002c `watermark_value='2026-01-06 09:00:00'` + `watermark_pk='S5'`；002d 3 条分页语句全部带复合断言；002e 同水位重跑 0 新行、水位不回退（幂等）；002f 源端故意返重叠页 → `failed` 且"游标未推进"，行数与水位不变。单测锁 `page_sql` 纯函数形态与游标严格前进。

### DF-006 【P1】full 模式从不撤销消失行 ✅
- 根因：全量模式只做 upsert，`is_revoked` / `rows_revoked` 是从未被写入的死字段——源库删掉一个科室，ODS 里它永久可见。
- 文件：`sync_runner.py:309 _run_full` 拉全表后调 `:341 _revoke_absent`：`UPDATE … SET is_revoked=1 WHERE org_id=1 AND source_system=<view_code> AND sync_batch_id<>本轮 AND is_revoked=0`（只圈本视图写入的行；影子标记、不删数据）；`:84 _plan(with_revoked=True)` 把 `is_revoked=0` 写进同一条 upsert，源库又出现的行当场翻回；`rows_revoked` 由 `:59 _rowcount(status)` 从 `affected` 状态串如实统计。`max_rows_per_run` 截断的一轮跳过撤销判定（行没拉全就标撤销是误伤）。
- 验证：live 006a 源端删 D2 → 批次 `rows_revoked=1`、D2 `is_revoked=1`、其余仍 0；006b D2 再出现 → `is_revoked=0`；006c 截断轮 `revoked=0` 且批次表 `rows_revoked=0`。
- **残留**：下游消费侧统一过滤 `is_revoked=0` 归下游批（本轮不改别的服务的查询）。

### DF-020 【P2】源库驱动零超时 ✅（本批 live 复验抓到回归并修）
- 根因：`oracledb.connect()` / `pymssql.connect()` 不传超时，`call_timeout` 不设——源库视图不带索引时永久挂住，而每次挂住都占死一个 `asyncio.to_thread` 线程（池默认 `min(32, cpu+4)`），三个视图挂住就是**全服务变慢**，不是"这个任务失败"。
- 文件：`source_adapter.py:27-31` `CONNECT/LOGIN/QUERY_TIMEOUT_SECONDS` + `STATEMENT_TIMEOUT_MS`；oracle 分支 `tcp_connect_timeout=10` + `conn.call_timeout=120000`，mssql 分支 `login_timeout` + `timeout`。
- **复验中的回归**：第一版写成 `connect_timeout=10`（pymysql 习惯），`oracledb.connect()` 根本没有这个参数——live `POST /views/19/preview-run` 直接 500 `TypeError: got an unexpected keyword argument 'connect_timeout'`。症状从"连不上"变成"接口 500 且异常信息与网络无关"，比原缺陷更难查。改成 thin 模式的真名 `tcp_connect_timeout`（单位秒）。
- 防复发：单测 `test_oracle_connect_kwargs_match_driver_signature` 用 `inspect.signature(oracledb.connect)` 取驱动真实参数集，stub 掉 `sys.modules["oracledb"]` 捕获实参，断言 `not set(sent) - accepted`——**以后传错参数名在单测阶段就红**，不必等 live。另加 `test_mssql_connect_sets_login_and_query_timeouts`。
- 验证：live 020 断言四档超时值（connect/login/query 秒 + statement 毫秒）；引擎场景 opens/closes 各 1。
- **残留**：连接池化与"测试连接"限流未做（会话复用已由 DF-032 覆盖，池化收益下降）。

### DF-026 【P2】整组刷新圈不到第 5001 组 ✅
- 根因：`SELECT DISTINCT relation_field FROM ods_ba … LIMIT 5000` **无 ORDER BY**——当日超过 5000 个就诊号时，后面的组每一轮都排不到，表现为"这些病案的明细永远不刷新"，而批次照报 success。空清单 `return 0,0` 也被 `run_sync_task` 记成功。`len(rows), len(rel_list)` 当 scanned/upserted 返回是语义错位（一个是明细行数、一个是组数）。
- 文件：`sync_runner.py:356 _run_group_refresh` 按关系键 keyset 流式圈选（`rel > $1 ORDER BY rel LIMIT 1000`，逐圈推进 `last_rel`）；每组一个事务内 `:395` DELETE 旧明细 + `:399 write_chunked` 多值插入（同批删插，不留陈旧行）；`:402` 返回 `(scanned, inserted, revoked)` 三态各自独立；`run_sync_task:435` 对 `scanned==0 且 group_refresh` 记 `skipped` + `error_summary="当日主表无待刷新明细"`。`source_adapter.py:245 fetch_relations` 全量遍历清单、按 `_IN_CHUNK=500` 分批 IN（同时避开 SQL Server 2100 绑定变量上限），改前 `list(relations)[:take]` 会静默丢组。
- 验证：live 026a **5100** 个就诊号全部刷新（`ods_diag` 行数与 DISTINCT relation 均 =5100，含最后一组）；026b 预埋的陈旧 `STALE` 明细被清掉；032c IN 分批每片 ≤500 且累计覆盖 5100；026c 当日主表无数据 → 接口与 `df_batch.status` 均 `skipped`。

### DF-032 【P3】逐条往返 + 每页重连 + 深 OFFSET ✅
- 根因：源侧每页 `_get_conn()` 新建连接（建连开销 × 页数，Oracle listener 会被单任务打满）；写侧在事务里 for 循环逐条 `conn.execute`，1 万行 = 1 万次往返；翻页用深 OFFSET（与 DF-002 同根）。
- 文件：`source_adapter.py:191 SourceSession`（`:210 __aenter__` 把建连放进 `to_thread`，一次跑批一个连接）+ `sync_runner.py` 三处模式统一 `async with adapter.open_session(...)`；写侧 `:149 multi_upsert_sql` 一条语句写一屏，`:178 write_chunked` 按 `_PARAM_CAP=4000` 切块（`chunk = 4000 // 列数`），返回**真实写入行数**而不是 MySQL 的 affected（命中已存在行 affected 记 2，用它当"写入多少行"会让批次统计和列表页对不上）；`:205 _write_rows` 一页一个事务（要么整页落库要么整页回滚）。
- 一个刻意的设计：`:170` 的 ON DUPLICATE 更新列**不排除唯一键成员**——命中冲突的行键列取值必然与既有行相等，`键=键` 是空操作；这样写入路径不再需要知道"哪个列是键"，也就不会去把配置里的**源端** `uniq_field` 当目标列用（DF-001 大小写错配的那条根因链在这里被切断）。行值引用用 MySQL 8.0.19+ 的 `AS ywjg_new` 别名，不用已废弃的 `VALUES(col)`（每次跑批刷一条 deprecation warning）。
- 验证：live 032a 5 行只发 3 条语句、`nparams` 依次 22/22/11、每条都含 ON DUPLICATE；032b `opens=1 closes=1`；032d 同 `(org_id,bah,jzh)` 再导入走 upsert 改值（ods 3→4 行而非插重复行）。单测锁 `multi_upsert_sql` 占位符编号连续与切块宽度。

---

## 三、文件导入（DF-003 / 009 / 015 / 016 / 017 / 022）

### DF-017 【P2】transform / required / pk 全部未实现 ✅
- 根因：`df_field_map.transform_type` 有值、引擎不消费（trim/upper/lower/dict 一律当 direct），`required_yn/pk_yn` 建了列没人读，缺列静默按 NULL 写入——配置页看起来在做事，实际全是装饰。而"看着像数字的脏值"（`12,5O0`）交给 MySQL 静默截断。
- 文件：新增单一权威取值层 `engine/value_ops.py`——`:16 SUPPORTED_TRANSFORMS`、`:31 apply_transform`（trim/upper/lower/encrypt，空值不加密）、`:64 coerce_to_column`（日期/数字列严格解析，字符列原样保留、不越权 trim）、`:23 validate_transform`。类型口径取 **ods 真实列类型**（`sync_runner.py:214 _load_task_context` 读 `information_schema`），而不是配置副产品 `target_type`——后者是人工填的，会与实际表不一致。配置期 `api/v1/views.py:240` 拒 dict 转换与不存在目标列；运行期 `file_importer.py:179/:182` 按 `required_yn/pk_yn` 拒空。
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
- 文件：`file_importer.py:48 _decode_csv`（BOM→utf-8-sig、utf-8 失败退 gb18030（GBK 超集）、都不认才拒）；`:111 parse_file` 与 `api/v1/imports.py:14 _ALLOWED_EXT` 同步移出 `.xls`（不留"允许但必败"的口子）。
- 验证：live 016a GBK CSV 导入后 `xm=李四`、`dipmc=冠状动脉支架植入术-I25.103` 中文正确；016b 带 BOM 的 UTF-8 首列未被污染、匹配映射成功；016c `.xls` → 422 且提示另存为 xlsx。
- 顺带更正一处**夹具自身**的口径错误：`ods_dip_case.dz` 是 `DECIMAL(18,2)`（DIP **点值**），不是住址。第一版夹具把"北京市西城区"映进 `dz`，被新写的严格解析拒了——报错是对的，列是错的，改映 `dipmc`（VARCHAR(500)）。这条正好反证 DF-017 的严格解析在起作用。

### DF-009 【P1】导入阻塞事件循环 ✅（后台作业化残留 DF-009b）
- 根因：`await file.read()` 先把整份文件吃进内存**再**判 50MB 上限（超限请求已经打满内存才被告知拒绝）；sha256 + xlsx 解析 + 逐行折算全在事件循环里同步跑，一个 50MB 导入卡住整个服务的所有请求。
- 文件：`api/v1/imports.py:60` 先看 `file.size` 再 `_read_capped`（1MB 分块读、累计超限即刻 `ValidationError`）；`file_importer.py:240 sha256` 与 `:260 parse_file` 都在 `asyncio.to_thread` 内；openpyxl 走 `:87 read_only=True` 迭代；写入不再逐行往返（DF-032）。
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
  - **DF-014 的接手要点**：本批把映射校验落在 `api/v1/views.py:240 _validate_field_maps`，只有 PUT `/views/{id}/fields`（调用点在 `:229`）走得到；`api/v1/views.py:194-200` 的**同名直通**（discover 自动生成映射）仍绕过它，落库仍会撞 MySQL 1054——B7b 要么在直通里复用同一函数，要么在 `sql/views.py:73` 落库前补校验（`data-front.md` DF-014 行与 DF-024 行"残留"已同步登记）。
  - **顺带同族**：`generate_ddl` 用 `m["target_column"]` 拼 `UNIQUE KEY`，`uniq_field` 指向未映射的源列时索引指向不存在/错误的列，与 DF-033 同源。
  - **DF-011 修复点在 `packages/shared-python/ywjg_common/exceptions.py:203-213`**（六服务共用），动它须同步共享层台账；本单元 `core/exceptions.py` 只是 re-export shim。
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
