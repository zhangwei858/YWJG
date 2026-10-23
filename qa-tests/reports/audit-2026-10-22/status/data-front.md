# data-front 复核状态台账（2026-10-22 复核阶段）

> 复核方式：`services/data-front/**` git 工作区零改动（`git status` 复核，与审计时逐行一致，重点文件 views.py / sync_runner.py / source_adapter.py / file_importer.py / scheduler / checker 全文复读）；`packages/shared-python` 已修 SHR-005（redis_client 重写为同机共享文件降级存储）、SHR-014（AES 密钥字节计长+生产 fail-fast，dev 补零兜底保留）、SHR-006/009/013 等，涉及共享层的 DF-028/DF-012 按新行为重新判定。
> 环境事实：8007 运行中（`/health` ok, env=development）；`REDIS_ENABLED=false`、`ENCRYPTION_KEY=your_32_byte_aes_key_here!!!`（env.conf:29 占位符原样）。live 仅执行 GET/SELECT；POST/PUT/导入/同步类写路径按当前代码静态判定，未触发任何导入或同步任务。
> live/SELECT 佐证：GET `/df/views/2` → source_object=`CMS_V_BA_CHS`、uniq/relation=`RELATION_FIELD`（大写种子仍在，SELECT 复核 23/12/17/9 条大写 src/uniq/rel/wm）；GET `/df/batches?limit=-1` → 500；GET `/df/preview/ods_dip_case?page=9999999999999` → 200 空页；`SHOW INDEX df_batch` 已含 idx_df_batch_task/idx_df_batch_time（V1:1140/1145 落地，推翻审计"PRIMARY only"）；`df_watermark` 仅 watermark_value 无 pk 列；`df_connection` 仅 PRIMARY；`ods_diag` 组合键非唯一、`ods_dip_case` 真实唯一键 (org_id,bah,jzh)；GET `/df/tasks/sync` → next_run_at=null。
> **修复批次 B7a（2026-10-23）**：本表上方标 `已修✅(B7a)` 的 15 条为同步/导入写侧代码改动 + live 复验结论。环境事实随之变化：3308 验证库已应用 `db/migration/V4__df_watermark_keyset.sql`（`df_watermark.watermark_pk`）；**已执行写路径**（PUT 视图配置、POST 字段映射、generate-ddl、文件导入上传、引擎场景驱动跑批），探针数据统一 `QAB7`/`QAB7R*` 标记并在结束时回收（`.logs/qa/b7_verify.mjs` 的 B7-CLEAN/B7-CLEAN2 断言 5 张 ods 表与 df_* 台账零残留、23 条视图种子配置已还原），8 条种子 consume 批次与 `public.audit_log` 未触碰。本机无 Oracle/SQL Server 实例：源端只把 `SourceSession` 换成夹具（`.logs/qa/b7_engine.py`），MySQL、引擎、SQL 全部真实执行。闸门：`pytest qa-tests/unit -q` 131 passed、live 55 条断言全绿、`qa-tests/schema_check.py` ERROR=0。

## 汇总

| 状态 | 计数 | 编号 |
|---|---|---|
| 未修 | **15** | 007 008 010 011 012 013 014 018 019 023 025 027 030 031 033（012 归 infra/B8；其余按 B7b 配置调度监控 / B7c 前端契约两单元） |
| 已修✅(B7a) | **15** | 001 002 003 004 005 006 009 015 016 017 020 022 024 026 032（同步/导入写侧：引擎 + 配置接口 + live 真表重算 55 条断言全绿） |
| 已修✅(共享层) | 1 | 028（刷新 401 主症状，SHR-005；调度锁多进程面残留见待修） |
| 未确认 | 0 | — |
| 延后-产品 | 1 | 021（org_id 隔离需产品定多机构口径） |
| 延后-迁移 | 1 | 029（唯一键/FK 补齐属迁移批；df_batch 索引部分已被证伪） |
| 延后-其他批 | 0 | —（DF-012 的 env.conf/start-prod.sh 部分在待修清单标注 infra 归属） |

## 逐条状态表

| 编号 | 级别 | 标题 | 状态 | 复核依据（文件:行 或证据，一两句）|
|---|---|---|---|---|
| DF-001 | P0 | 标识符白名单只认小写，大写种子无法保存、三模式同步必败 | 已修✅(B7a) | 双白名单：源端对象/水位/唯一键/关系列走 `source_adapter.py:22` `IDENT_RE=^[A-Za-z][A-Za-z0-9_$#]{0,127}$`（API `api/v1/views.py:51 _safe_src_ident`、引擎 `sync_runner.py _src_safe`），目标表/列仍只认 `sync_runner.py:27` `PG_IDENT_RE` 小写。配置里存的是**源端**字段名，落 ods 靠映射解析目标列（`sync_runner.py:245 _target_col`）。live：PUT /views/21 原样回传 `CMS_V_DRUG_DDD`/`YPBM`→200（001a）、`X; DROP TABLE`→422（001b）、大写源字段+小写目标列映射保存→200（001c）、generate-ddl 把 uniq 解析成 `UNIQUE KEY (org_id, ypbm)`（001d，改前拼 `YPBM` 恒 422）。单测 4 条 + 引擎场景 full/inc/grp 全绿。 |
| DF-002 | P0 | 增量水位 `>`+OFFSET+先推水位确定性漏数 | 已修✅(B7a) | keyset 复合游标三处同修：`source_adapter.py:143 page_sql` 生成 `(WM > :p1 OR (WM = :p2 AND KEY > :p3)) ORDER BY WM, KEY OFFSET 0 ROWS FETCH NEXT n`；`value_ops.py:120 dump_value`/`:132 cast_value` 按源列类型把水位文本还原成日期/数值绑定值（不再 `str>str` 字典序）；`sync_runner.py:260 _run_incremental` 只在批次成功后推进、水位为 NULL 直接 SyncError、游标未推进守卫防死循环。迁移 `V4__df_watermark_keyset.sql` 补 `watermark_pk TEXT`。live 真表重算（batch_size=2、三条同水位跨页）：002a NULL 水位整批失败零写入且水位不建；002b S1–S5 各一行、与页边界同水位的 S3 未漏；002c `watermark_value='2026-01-06 09:00:00'`+`watermark_pk='S5'`；002d 3 条分页语句都带复合断言；002e 同水位重跑 0 新行不回退；002f 源端返重叠页→failed、行数与水位不变。 |
| DF-003 | P0 | 导入部分失败判 success：逐行自动提交、无整批事务 | 已修✅(B7a) | `file_importer.py:233 import_file` 整批一个事务（`db.transaction()` + `sync_runner.py:178 write_chunked`），先全量校验（`:160 build_records`）再写；任何一行不合规走 `:298 _reject` → 批次 failed、`rows_upserted=0`、导入记录 rejected 带 error_msg。live：003a 3 行 imported；003b 第 3 条数据金额 `12,5O0` → 整批 rejected、ods 仍 3 行、`residue.jy` 保持前值（前两行未落半份）；003c 台账 8 条记录 status/error_msg/batch_id 齐（imported 与 rejected 互斥成立）；003d 单元格数溢出表头的形状非法文件不再冒 500，如实落 rejected + failed 批次、零写入。 |
| DF-004 | P1 | PUT /views/{id} 覆盖式更新清空未传字段 | 已修✅(B7a) | `api/v1/views.py:150` 改 `body.model_dump(exclude_unset=True)`，`sql/views.py:41 update_view` 按传入键动态 SET；未传字段不再被抹成 `""/incremental/draft`，`api/v1/views.py:75 _validate_view_state` 用"合并后的状态"校验（模式↔水位/关系字段一致性，在 `:165` 调用点传入合并结果）。live DF-004：只 PUT `remark` → 200，`sync_mode/uniq_field/source_object/status` 四项与改前逐字节相同。 |
| DF-005 | P1 | 试跑 preview-run 恒 500：columns=["*"] 触发非法标识符 | 已修✅(B7a) | 取样改走 `source_adapter.py:134 sample_sql`（`SELECT * FROM {obj} FETCH FIRST n ROWS ONLY`，只校验对象名、`*` 不进逐列白名单），`sync_runner.py:459 test_view_preview` 返回 rows/total/columns/null_rate/elapsed_ms。live 引擎场景 005a：5 行 7 列、空值率与耗时齐全、SQL 文本即 `SELECT * FROM CMS_V_SCHEDULE FETCH FIRST 100 ROWS ONLY`；单测 `test_sample_sql_never_validates_star_as_a_column`。**残留**：HTTP 层错误形状（AdapterError→422/502 而非裸 500）属 DF-011，B7b 收口——本机 live 只能得到 `DPY-6005 拒绝连接`（无 Oracle 实例）。 |
| DF-006 | P1 | full 模式从不撤销消失行，is_revoked/rows_revoked 死字段 | 已修✅(B7a) | `sync_runner.py:309 _run_full` 拉全表后调 `:341 _revoke_absent`：`UPDATE … SET is_revoked=1 WHERE org_id=1 AND source_system=<view_code> AND sync_batch_id<>本轮 AND is_revoked=0`（只圈本视图写入的行，影子标记不删数据）；upsert 计划 `:84 _plan(with_revoked=True)` 把 `is_revoked=0` 写进同一条语句，源库又出现的行当场翻回。`rows_revoked` 由 `_rowcount(status)` 如实统计。live：006a 源端删 D2 → 批次 rows_revoked=1、D2 is_revoked=1、其余仍 0；006b D2 再出现 → is_revoked=0；006c 被 `max_rows_per_run` 截断的一轮跳过撤销判定（不误标）。 |
| DF-007 | P1 | cron 只校验 5 段，非法表达式落库静默不注册仍返回成功 | 未修 | `api/v1/tasks.py:25-28` 仍仅 `len(parts)!=5`；`scheduler/__init__.py:115-118` CronTrigger 失败只 warning+continue、`:124` 返回 `len(tasks)` 非注册数（PUT 写路径静态）。 |
| DF-008 | P1 | 调度锁 TTL 1h、释放非原子、overlap_policy=queue 未实现 | 未修 | `scheduler/__init__.py:75`（ttl=3600 写死）、`:50-58`（GET 后 DEL 非原子）、`:76-78`（锁冲突仅 log return 不落批次）；grep `overlap_policy` 仅 API/SQL 列，engine/scheduler 无消费。注：降级锁仍走 `.client` 裸接口（RuntimeError→进程内 `_mem_locks`），未被 SHR-005 文件存储覆盖。 |
| DF-009 | P1 | 导入在事件循环内同步 hash+解析+逐行写，阻塞全服务 | 已修✅(B7a) | `api/v1/imports.py:41` 先看 `file.size` 再 `:67 _read_capped`（1MB 分块读、超限即刻 ValidationError 拒收，不再"整份进内存才判上限"）；`file_importer.py:240 sha256` 与 `:260 parse_file` 都在 `asyncio.to_thread` 内，openpyxl 走 `:87 read_only=True` 迭代；写入不再逐行往返（DF-032 多值 upsert）。**残留**：`build_records` 的逐行折算仍在事件循环内，整批"导入改后台异步作业"= DF-009b（本轮登记，属重构方向，随 B7c 前端契约一并评估）。 |
| DF-010 | P1 | 前端导入结果契约不符：成功也弹"导入失败"、行数 undefined | 未修 | `FileImport.vue:51/55/154-158` 判 `status==='success'/'partial'`、读 `total_rows/inserted/error_rows`；后端 `file_importer.py:122` 返回 `{status:"imported",imported,total,errors}`；STATUS_NAMES(:118-121) 仍无 `imported/rejected`。 |
| DF-011 | P1 | 外部源/DB 异常统一裸 500，无提示无上下文日志 | 未修 | 兜底 handler 在 B1 已收敛到共享层，锚点随之搬迁：`packages/shared-python/ywjg_common/exceptions.py:203-213`（有 `logger.error` 但**无 traceback、无 trace_id**，客户端恒为"服务器内部错误"）；`api/v1/batches.py:29` `min(limit,500)` 允许负数——**B7a live 复验再确认** GET `/df/batches?limit=-1` → 500（`register('DF-011')`）；`AdapterError`（源库连不上/驱动缺失）与 FK 违约、超长文件名仍无映射。注：修复点在共享包，六服务同批受益，归 B7b 但需与 shared 台账对齐。 |
| DF-012 | P1 | HIS 口令用仓库占位密钥/开发态补零密钥加密，生产脚本只校验长度 | 未修 | `env.conf:29` 占位密钥（28 字符）原样在库；`start-prod.sh:52-54` 仍仅 KEY_LEN≥33；共享层 `config.py aes_key_bytes`（SHR-014）已修字节计长/超长报错/生产 fail-fast，但 **dev <32B 补零兜底被有意保留**（当前仍 CRITICAL 告警路径）→ 核心暴露不变。 |
| DF-013 | P1 | 预览脱敏按列名子串匹配：患者姓名/病案号/住址明文、业务字段误伤 | 未修 | `sql/preview.py:4` 子串 patterns 原样、`:16-29` `mask_value` 仍全值 `str()`+120 截断；`xm/bah/dz/patient_id` 不在清单、含 `yb/dh` 列被误伤。ods_ba 现 0 行无法 live 复现（插探针属写路径，禁做），静态成立。 |
| DF-014 | P1 | 元数据发现覆盖删除人工映射且同名直通不校验目标列 | 未修 | `api/v1/views.py:196-200` 仍把源字段名当同名小写目标列直通生成映射、`:201-203` 事务内 `replace_field_maps` 全量覆盖（**且这条路径绕过了 B7a 新加的 `:240 _validate_field_maps`**——人工保存有校验、自动发现没有，同一张表两套口径）；`sql/views.py:73` 首条 DELETE；"目标列是否存在"现在只在人工路径校验，发现路径仍可能生成指向不存在列的映射。**B7a live 复验再确认**（`register('DF-014')`）。 |
| DF-015 | P2 | 导入幂等按 hash 拒绝一切重复，失败文件永不可重试；并发竞态 500 | 已修✅(B7a) | `file_importer.py:197 _claim_record`：只有 `status='imported'` 才算既成事实返回 duplicate；被拒过的同哈希文件**复用原记录**（重置 parsing、清 error_msg/batch_id）重跑；INSERT 撞 `UNIQUE(view_def_id,file_hash)` 捕 `pymysql.IntegrityError` → `ConflictError` 409。live：015a 同一坏文件二次上传仍 200+rejected、同哈希记录数=1（不再永不可重试、不冒 500）；015b 已成功文件重传 → duplicate 且 ods 行数不变。 |
| DF-016 | P2 | 声明支持 .xls/GBK CSV 实际必失败 | 已修✅(B7a) | `file_importer.py:48 _decode_csv`：BOM→utf-8-sig、utf-8 失败退 gb18030（GBK 超集），都不认才拒；`:111 parse_file` 与 `api/v1/imports.py:14 _ALLOWED_EXT` 同步移出 `.xls`（仓库无 xlrd，收下必然失败）。live：016a GBK CSV 导入后 `xm=李四`、`dipmc=冠状动脉支架植入术-I25.103` 中文正确；016b 带 BOM 的 UTF-8 首列列头未被污染、匹配映射成功；016c `.xls` → 422 且提示另存为 xlsx。 |
| DF-017 | P2 | required/pk/value_map/transform(trim/upper/lower/dict) 全未实现，导入静默丢列 | 已修✅(B7a) | 新增单一权威 `engine/value_ops.py`：`:16 SUPPORTED_TRANSFORMS`、`:31 apply_transform`（trim/upper/lower/encrypt，空值不加密）、`:64 coerce_to_column`（日期/数字列严格解析，`'12,5O0'` 拒收而非交给 MySQL 静默截断；字符列原样保留不越权 trim）、`:23 validate_transform`。类型口径取 **ods 真实列类型**（`sync_runner.py:214 _load_task_context` 读 information_schema），不是配置副产品 `target_type`。配置期 `api/v1/views.py:240 _validate_field_maps` 拒绝 dict 转换与不存在目标列。live：017a 源端 `" 2026-01-0n "` trim 后 `^\d{4}-\d{2}-\d{2}$`；017b 中文+trim（`外科`/`WK`）；017c `transform=upper` 后 5100 行 diag_type 全为 A/S；017d dict→422；017e DECIMAL/DATETIME 按真实类型入库；017f 行级错误带文件物理行号+列名；017g 缺已映射列整批拒绝（改前按 NULL 静默写）。**口径**：`df_field_map.value_map_id` 指向单行无法表达值域映射，dict 按不支持拒绝，功能去留归产品（见 fix-log 备注）。 |
| DF-018 | P2 | 对账口径错误：批计数、失败恒通过、结果累积、不存在批次 200 | 未修 | `checker/__init__.py:25-30`（`WHERE sync_batch_id=$1`、failed→ok=True）、`:67-72` 每次 INSERT 无唯一键、`api/v1/batches.py:62-67` 不校验批次存在返回"完成 0 项"（POST 静态，代码原样）。 |
| DF-019 | P2 | 预览每页 SELECT *(217 列)+全表 COUNT+深 OFFSET | 未修 | `sql/preview.py:32-40` `SELECT * … LIMIT/OFFSET`、`count_rows` 无缓存；`api/v1/preview.py:28` 仅校验 page≥1 无上界——live GET page=9999999999999 → 200 且深 OFFSET SQL 已执行。 |
| DF-020 | P2 | 源库连接无 connect/login/statement 超时，可耗尽 to_thread 线程池 | 已修✅(B7a) | `source_adapter.py:27-31` 定义 `CONNECT/LOGIN/QUERY_TIMEOUT` 与 `STATEMENT_TIMEOUT_MS`；oracle 走 `:56 tcp_connect_timeout` + `conn.call_timeout`（**参数名按驱动真实签名核对**：`oracledb.connect()` 没有 `connect_timeout`，第一版写错导致每次建连 TypeError，live 复验抓到后修正，单测 `test_oracle_connect_kwargs_match_driver_signature` 用 `inspect.signature(oracledb.connect)` 当闸门）；mssql 走 pymssql `login_timeout`+`timeout`。会话复用归 DF-032。live：020 断言四档超时值 + 引擎场景 opens/closes 各 1。 |
| DF-021 | P2 | org_id 全链路硬编码 1，无组织隔离 | 延后-产品 | `sync_runner.py:71` `_CONST_COL={"org_id":1,…}` 是唯一写入源（`:95` 固定列清单、`:350`/`:397` 撤销与整组替换的 `org_id=1` 谓词）；文件导入不自己写 org_id，走 `engine/file_importer.py:270 runner.value_plan` 复用同一常量；`checker`/`preview` 无 org 过滤，原样。**B7a live 复验再确认**（`register('DF-021')`）。修复方向（多机构隔离 vs 单机构断言）依赖产品口径确认。归属：产品口径。 |
| DF-022 | P2 | 导入批次 task_id=0 假"已触发"重跑，失败批不回填 batch_id | 已修✅(B7a) | `file_importer.py:250-252` 建批前解析 `sync_<view_code>` 任务并以真实 `task_id` 建批（成功与拒绝两条路径同一条批次行），`:298 _reject` 在失败分支回填 `batch_id`（`:302-305`）并把批次记 failed，`:285` 成功分支回写 `df_sync_task.last_status/last_message`；`api/v1/batches.py:26-27` 列表放行 `task_type=import`、`:83-85` 对 `import`/`consume` 一律 409 并给正确操作口径——改前导入批次记成 `task_type='sync' + task_id=0`，重跑请求落到 `:86` `_run_with_lock(0)` 取不到任务静默 return，接口却照样回"已触发重跑"（`:87`），提示与事实相反。live：022a 导入批次 task_type=import/task_id=22/导入记录 batch_id 齐；022b 被拒批次同样回填 batch_id；022c 对导入批次重跑 → 409；022d `/batches?task_type=import` 可筛；022e/022f 成功=success「文件导入 3/3 行」、失败=failed 且带行号。 |
| DF-023 | P2 | 手动触发/重跑 create_task 不持引用、不落 queued；禁用任务静默 skip | 未修 | `api/v1/tasks.py:79`、`api/v1/batches.py:86` `create_task` 返回值丢弃；`scheduler/__init__.py:82-83` `not enabled` 直接 return 不写状态（静态）。 |
| DF-024 | P2 | 目标列可重复、uniq_field 可不在映射内，运行期报错或重复堆积 | 已修✅(B7a) | 配置期收口：`api/v1/views.py:240 _validate_field_maps` 校验目标列集合唯一（重复 422）、`:246` 读 `view_sql.table_columns`（information_schema）拒绝 ods 表里不存在的列（`:262` 报错点）、源字段重复与 transform 不可实现同批拒；`api/v1/views.py:75 _validate_view_state` 校验 `uniq_field` 必在映射源字段清单内、增量模式必须有水位、整组刷新必须有 relation_field（被拒的 PUT 不落库）。运行期 `sync_runner.py:245 _target_col` 用映射解析目标列，不再把源端字段名当列名拼 SQL。导入路径 `build_records` 按 `required_yn/pk_yn` 拒空（`file_importer.py:178`/`:181`，唯一键成员为空会导致重复行永久堆积）。live：024a 重复目标列 422；024b 幽灵列 422；024c uniq 不在映射 422；024d 切增量无水位 422；024e 被拒 PUT 未落库；024f 主键列为空整批拒绝。 |
| DF-025 | P2 | 列表接口无 offset/分页，limit 无下界 | 未修 | `api/v1/batches.py:23-29` limit 仅上限截断（live ?limit=-1→500）；`sql/batches.py:44` 仅 LIMIT 无 OFFSET；`api/v1/imports.py:33` 硬编码 LIMIT 200；views/tasks 列表无分页参数（静态+live）。 |
| DF-026 | P2 | group_refresh 固定 LIMIT 5000 无排序、0 关系记 success、统计错位 | 已修✅(B7a) | `sync_runner.py:356 _run_group_refresh` 改为按关系键 **keyset 流式圈选**：`SELECT DISTINCT rel FROM ods_ba WHERE DATE(synced_at)=CURDATE() AND rel > $1 ORDER BY rel LIMIT 1000`，逐圈推进 `last_rel`，改前 `LIMIT 5000` 无 ORDER BY 造成的"第 5001 组起永久拉不到"消失；每组一个事务内 `:395` DELETE 旧明细 + `:399 write_chunked` 多值插入（同批删插，不留陈旧行）。返回值 `:402 (scanned, inserted, revoked)` 三态语义各自独立（scanned=源侧行数、inserted=真实写入行数、revoked=删除明细行数，改前 `len(rows),len(rel_list)` 错位）。`run_sync_task:435` 对 `scanned==0 且 group_refresh` 如实记 `skipped` + `error_summary="当日主表无待刷新明细"`（不再假 success）。live：026a 5100 个就诊号全部刷新（ods_diag 行数与 DISTINCT relation 均=5100，含最后一组）；026b 预埋的陈旧 `STALE` 明细被清掉；026c 当日主表无数据 → 接口返回与 `df_batch.status` 均为 `skipped`、`error_summary` 写明原因。 |
| DF-027 | P2 | 前端监控/映射页契约不符：checks 字段名、cron 触发枚举、elapsed_ms | 未修 | `BatchMonitor.vue:184` 仍映射 `manual/schedule`（后端写 `cron`）、`:218-219` 把 POST check 的 `{check,passed}` 直接当 `check_type` 行；`ViewMapping.vue:189` 仍读 `previewData.elapsed_ms`，后端 `test_view_preview` 返回无该字段（静态）。 |
| DF-028 | P2 | Redis 关闭时 refresh 白名单进程内存，跨服务 refresh 必 401 | 已修✅(共享层) | `redis_client.py` 重写：REDIS 未启用降级为同机共享文件存储（get/set/delete/consume 跨进程可见），`auth.py:53` 走包装器即受益；SHR-005 实测 8001 登录→8007 刷新 200（原必 401）。残留：多 worker 调度锁走 `.client` 裸接口仍进程内互斥（计入 DF-008 待修面）；跨机部署仍需 Redis，prod 脚本仅 WARN。 |
| DF-029 | P2 | Schema 约束缺失：连接名无唯一键、batch/import 无 FK、ods 子表无唯一键 | 延后-迁移 | 部分证伪：live SHOW INDEX 复核 `df_batch` 已有 idx_df_batch_task/idx_df_batch_time（V1:1140/1145 已落地，审计"仅 PRIMARY"不成立）。仍缺：`df_connection` 仅 PRIMARY 无 UNIQUE(conn_name)；`ods_diag` 等组合键索引 NON_UNIQUE=1；`df_import_file.batch_id`、`df_batch.view_def_id` 无 FK。修复为补迁移 SQL，归属：迁移批。 |
| DF-030 | P2 | 连接硬删除、凭据变更无审计、last_test_msg 回显内部资产信息 | 未修 | `sql/connections.py:53-58` 仍物理 DELETE（有视图引用守卫但无软删）；`:61-68` 原始异常 msg[:500] 落库、`api/v1/connections.py:37-39` 列表原样返回；V2 触发器仅 `public` 域，df_* 无审计（审计触发器部分归迁移）。 |
| DF-031 | P3 | 兜底 500 无上下文日志；崩溃遗留 running 批次无回收；next_run_at 永不更新 | 未修 | 兜底 handler 在共享层（`packages/shared-python/ywjg_common/exceptions.py:203-213`，仅 `logger.error`、无 traceback/trace_id）；`main.py:48-65` lifespan 只跑迁移+连库+`start_scheduler()`，不清理僵尸 running 批次；`scheduler/__init__.py:94-101` 同样只做 reload；grep `next_run_at` 仅 SELECT（`sql/tasks.py:12`、`:88`），live GET /tasks/sync `next_run_at=null`（**B7a 复跑再次确认**）。 |
| DF-032 | P3 | 同步写路径逐条往返、每页重连源库、深 OFFSET | 已修✅(B7a) | 写侧：`:149 multi_upsert_sql` 一条语句写一屏（`INSERT … VALUES (…) (…) AS ywjg_new ON DUPLICATE KEY UPDATE c=ywjg_new.c`，不用已废弃的 `VALUES()`），`:178 write_chunked` 按 `_PARAM_CAP=4000` 切块（chunk = 4000 // 列数）并返回**真实写入行数**（不用 MySQL affected，命中已存在行 affected=2 会让批次统计和列表页对不上），`:205 _write_rows` 一页一个事务（要么整页落库要么整页回滚）。源侧：`source_adapter.py:191 SourceSession` + `:210 __aenter__`（`asyncio.to_thread` 建连），一次跑批复用一个连接，改前"每页新建连接"随页数线性放大；翻页走 keyset `OFFSET 0 ROWS FETCH NEXT n`（DF-002 同根，深 OFFSET 消除）。live：032a 5 行只发 3 条语句、`nparams` 依次为 22/22/11 且每条都含 ON DUPLICATE；032b `opens=1 closes=1`；032c relation 清单全量分批 IN、每片 ≤500、累计覆盖 5100；032d 同 `(org_id,bah,jzh)` 再导入走 upsert 改值（ods 3→4 行而非插重复行）。 |
| DF-033 | P3 | DDL 唯一键与真实 ODS 表不一致，ddl_history 无查询/无去重 | 未修 | `api/v1/views.py:333-337` 仍**只按单一 `uniq_field`** 生成 `UNIQUE KEY (org_id, <列>)`；live SELECT 复核 `ods_dip_case` 真实唯一键 `(org_id,bah,jzh)` → 复合键口径不一致仍成立（B7a 只把大小写解析修对：索引现在落在映射出的小写目标列上，见 001d；多列唯一键需读 `information_schema` 真实约束，归 B7b）。`api/v1/views.py:344-350` 每次点击都 INSERT 一条 `df_ddl_history`，无 `ddl_hash` 去重、无 GET 历史端点（POST 静态）。 |

## 待修清单（P0→P3，归属）

> 进度标记：`✅B7a` = 本批已修并通过 live + 真表独立重算；其余为本单元 B7b/B7c 或他批待办。**B7a 清了 15 条（001 002 003 004 005 006 009 015 016 017 020 022 024 026 032），同步/导入写侧已零未修。**

**P0（3，B7a 全清）**
1. ✅B7a DF-001 大小写标识符双白名单（源端 `source_object/uniq/relation/watermark_field` 用 `^[A-Za-z][A-Za-z0-9_$#]{0,127}$`，目标列保持小写）+ 23 条视图回归 —— 归属：本单元（若按"种子统一小写"方案则联动迁移批）。
2. ✅B7a DF-002 增量水位 keyset 化：`df_watermark` 加 `watermark_pk` 列 —— 归属：**本单元 + 迁移**（表结构，`V4__df_watermark_keyset.sql` 已随本批落地）；分页/推进逻辑归本单元。
3. ✅B7a DF-003 导入整批事务/staging + partial 状态口径 —— 归属：本单元（状态枚举终值需产品确认，见 DF-010）。

**P1（11，B7a 清 004/005/006/009）**
4. ✅B7a DF-004 PUT 改 exclude_unset 动态 SET —— 本单元。
5. ✅B7a DF-005 preview-run `*` 独立分支（取样走 `sample_sql`）—— 本单元；**残留**：`AdapterError→422/502` 的错误形状归 DF-011（B7b）。
6. ✅B7a DF-006 full 模式撤销语义（影子标记 `is_revoked` 双向翻回、rows_revoked 真实统计）—— 本单元；**残留**：下游消费侧统一过滤 `is_revoked=0` 归下游批。
7. DF-007 cron 保存前 CronTrigger 校验 422；reload 回报注册/失败数 —— 本单元（B7b）。
8. DF-008 锁心跳续租 + Lua CAS 释放 + overlap_policy 接线或删选项；顺带把降级锁改用 redis_client 包装器（文件存储面）—— 本单元（B7b，依赖 DF-028 残留面）。
9. ✅B7a DF-009 导入 to_thread/流式 + 体量上限预检 + openpyxl read_only —— 本单元；**残留**：整批改后台异步作业 = DF-009b（随 B7c 评估）。
10. DF-010 前端导入契约对齐（含 partial/imported/rejected 枚举终值）—— 本单元（B7c）+ 产品口径。
11. DF-011 AdapterError/IntegrityError 映射、limit Query(ge=1,le=500)、兜底 handler logger.exception+trace_id —— 本单元（B7b；handler 与 cooperation-main 的同构修复归其他批）。
12. DF-012 env.conf 占位密钥出库、start-prod.sh 拒已知占位符/弱密钥、密钥轮换 —— 归属：**infra/部署批 B8**（共享层 SHR-014 已半改，dev 补零为兼容存量密文的有意保留）。
13. DF-013 敏感列显式清单 + 角色分级 + 类型保持掩码 —— 本单元（B7c）+ 产品口径（清单需业务定）。
14. DF-014 元数据发现改 diff 预览确认制 + 目标列存在性预校验 —— 本单元（B7b）。

**P2（15，除已修 DF-028，B7a 清 015/016/017/020/022/024/026）**
15. ✅B7a DF-015 幂等仅拦 imported + INSERT 冲突捕获 + 被拒文件复用记录 —— 本单元。
16. ✅B7a DF-016 .xls 移出接受清单、CSV utf-8/gb18030/BOM 探测 —— 本单元。
17. ✅B7a DF-017 transform/required/pk 实现（dict 配置期 422）、导入禁静默丢列 —— 本单元；**残留**：value_map/dict 功能去留 = 产品口径。
18. DF-018 对账键集合快照/校验和、failed 批标 N/A、df_check_result 唯一键、404 —— 本单元（B7b）+ 迁移（唯一键，V5）。
19. DF-019 预览列投影 + count 缓存 + page 上界 —— 本单元（B7c）。
20. ✅B7a DF-020 源库驱动超时参数（按驱动真实签名核对）—— 本单元；**残留**：连接池化与测试连接限流未做（会话复用已由 DF-032 覆盖）。
21. DF-021 org_id 贯通或单机构断言 —— **产品口径**（延后）。
22. ✅B7a DF-022 导入 task_type='import' 分流 rerun、全路径回填 batch_id、不可重跑 409 —— 本单元。
23. DF-023 持引用+done_callback、queued 批次 202、禁用 409 —— 本单元（B7b）。
24. ✅B7a DF-024 映射集合校验（目标列唯一且必存在、uniq 必映射、模式↔水位/关系）—— 本单元。
25. DF-025 列表统一 page/page_size + 总数 —— 本单元（B7b）。
26. ✅B7a DF-026 group_refresh 全量流式 + 0 关系 skipped + 统计拆列 —— 本单元。
27. DF-027 前后端 DTO 归一（check 同构、trigger 枚举、elapsed_ms）—— 本单元（B7c）。
28. DF-029 df_connection UNIQUE、ods 子表唯一键、batch_id/view FK —— **迁移批**（延后；df_batch 索引项已证伪不需修）。
29. DF-030 连接软删+审计触发器、last_test_msg 脱敏 —— 本单元（B7b）+ 迁移批（触发器，V5）。

**P3（3，B7a 清 032）**
30. DF-031 启动回收僵尸 running 批次、next_run_at 回写、兜底日志 trace_id —— 本单元（B7b）。
31. ✅B7a DF-032 多值 INSERT、连接复用、keyset —— 本单元（SHR-013 已备事务化 executemany 底座；与 DF-002 同修）。
32. DF-033 DDL 读 information_schema 真实唯一键、历史 hash 去重 + GET 端点 —— 本单元（B7b）。

**共享层残留/联动**：DF-028 主症状已修✅；跨机部署必须 Redis 的启动强约束（prod 脚本仅 WARN）归 infra 批；DF-008 调度锁未接文件存储面，本单元待修时一并处理。
