# data-front 审计报告

## 概览

- 发现总数：33
- P0：3
- P1：11
- P2：16
- P3：3

审计对象：`services/data-front/backend/src/**`（32 路由：连接/视图/预览/导入/批次/任务 + engine/scheduler/checker）、`services/data-front/frontend/src/**`（8 页面）、`services/data-front/backend/db/migration/*.sql`（datafront 34 表）。

方法与限制：只读审计，未修改业务代码；外部 HIS 未连接（种子库中 `df_connection` 为空），同步链路通过直接调用真实函数并比对 MySQL 种子配置复现；所有临时写入（探针视图/连接/导入批次/ods 行）已清理还原，`df_view_def`/`df_sync_task`/`df_batch`/`df_import_file`/`ods_dip_case` 现均为审计前状态。token 取自 `user_admin`（admin）及按同一私钥签发的 `seed_admin`（data_admin），均按真实 HTTP 请求验证。

---

## 缺陷清单

### DF-001 【P0】标识符白名单只认小写，种子视图的 source_object/uniq_field/relation_field 全大写 → 视图配置无法保存、三类同步模式 100% 失败

- 位置：`services/data-front/backend/src/api/v1/views.py:32`（`_safe_ident`）、`views.py:101`、`sync_runner.py:24`（`PG_IDENT_RE = ^[a-z_][a-z0-9_]{0,62}$`）、`sync_runner.py:34`（`_pg_safe`）、`sync_runner.py:72`（uniq）、`sync_runner.py:161`（relation）、`file_importer.py:24`
- 现象/触发条件：
  - UI 打开任一视图点“保存配置”即 422；`PUT /views/{id}` 只要回传种子值就失败。
  - 即使绕过 API 直接把视图置 live，incremental/full 在构造 upsert 时、group_refresh 在取 relation 时立即 `SyncError`，任务批次全失败。
- 根因：同一个“目标端列名必须小写”的正则被复用到“源端标识符”语义。种子数据 `source_object` 23/23 为大写 `CMS_V_*`，`uniq_field` 12/23 为大写（`RELATION_FIELD`/`UNIQ_FIELD`/`YSDM`/`KSDM`/`YGBH`/`YPBM`），`relation_field` 17/23 为大写，但 `_safe_ident`/`_pg_safe` 只接受 `[a-z_]` 开头。
- 证据：
  ```bash
  # 1) 种子数据大小写（全部 23 条视图）
  select count(*) from df_view_def where binary source_object <> lower(source_object);       -- 23
  select count(*) from df_view_def where binary uniq_field  <> lower(uniq_field);            -- 12
  select count(*) from df_view_def where binary relation_field <> lower(relation_field);     -- 17
  # 2) 真实请求
  PUT /api/v1/df/views/2  {"source_object":"CMS_V_BA_CHS",...}
  -> 422 {"message":"source_object 非法: 'CMS_V_BA_CHS'"}
  PUT /api/v1/df/views/2  {"source_object":"cms_v_ba_chs","uniq_field":"RELATION_FIELD",...}
  -> 422 {"message":"uniq_field 非法: 'RELATION_FIELD'"}
  # 3) 直接调用真实引擎（不连 HIS，构造 upsert/取水位前即失败）
  await _run_incremental(task{view_def_id:2,uniq_field:'RELATION_FIELD'}, ctx, 0)
  -> SyncError 非法目标列名: 'RELATION_FIELD'
  await _run_group_refresh(task{relation_field:'RELATION_FIELD'}, ctx, 0)
  -> SyncError 非法目标列名: 'RELATION_FIELD'
  ```
- 修复建议：区分两类标识符——源端 `source_object/uniq_field/relation_field/watermark_field` 用大小写不敏感白名单（`^[A-Za-z][A-Za-z0-9_$#]{0,127}$`），目标列/表仍强制小写；或在迁移中把种子值统一小写并加校验。修复后为 23 条视图补一次回归（保存配置 + 三种 sync_mode 空跑）。
- 置信度：高

### DF-002 【P0】增量同步“水位 > + OFFSET 分页 + 先推进水位”确定性漏数

- 位置：`services/data-front/backend/src/engine/source_adapter.py:111`（`wm > :1`）、`:117`（`ORDER BY wm` 无 tie-breaker）、`:118`（OFFSET 分页）、`services/data-front/backend/src/engine/sync_runner.py:123`（取批内 max）、`:130`（max_rows 截断）、`:132`（提交水位）
- 现象/触发条件：
  1. `max_rows_per_run` 在某个 `UPDATE_DATE` 秒级同值分组中间截断：本批把水位推到该值，下批用 `>` 过滤，剩余同值行永久丢失（HIS 批量更新/补录常见同一时间戳）。
  2. 单次运行内用 `OFFSET skip` 翻页，源端在翻页期间发生插入/更新/删除时，页边界会跳过或重复行（`ORDER BY` 仅按水位，同值行的相对顺序没有稳定 tie-breaker）。
  3. 水位以字符串比较（`str(v) > str(max_wm)`，第 127 行），数值型水位（如 `id`/`lsh`）会按字典序判断（`"9" > "10"`）。
- 根因：水位语义应当是“已完整提交的最大 (watermark, pk)”，当前只存一个可重复的 watermark 标量，且用 `>` 而非“`>=` + 去重”或 keyset 分页；`max_rows_per_run` 提前 break 时仍推进到当前批最大值。
- 证据：代码路径如上；`df_watermark` 仅存 `watermark_value`（`V1__mysql_baseline.sql:126`），无主键 tie-breaker 字段；`fetch_page` 的 SQL 经真实函数捕获为：
  ```
  SELECT col_a FROM CMS_V_X WHERE UPDATE_DATE > %s
  ORDER BY UPDATE_DATE OFFSET 0 ROWS FETCH NEXT 5000 ROWS ONLY
  ```
- 修复建议：keyset 分页（`WHERE (wm,pk) > (:last_wm,:last_pk) ORDER BY wm,pk LIMIT n`），水位表增加 `watermark_pk`；`max_rows_per_run` 截断时只推进到“本批最后一条已提交行的水位”，同值分组必须整组提交；水位按数据库类型保留原值（datetime/number），不要统一转 str。
- 置信度：高（机制确定；漏数量取决于源端时间戳分布）

### DF-003 【P0】文件导入部分失败仍判成功：逐行自动提交、无整批事务，`status=imported` + 批次 `success`

- 位置：`services/data-front/backend/src/engine/file_importer.py:94`（逐行 `db.execute`）、`:99`（注释“单语句自带原子性，无需事务包裹”）、`:101`（单行异常只记 errors）、`:106`（`imported` 非零即 imported）、`:111`（batch success）、`:114`（rows_upserted=imported）
- 现象/触发条件：上传含 3 行的 CSV，其中第 3 行 `bah` 超长（40 字符 > VARCHAR(30)）。前 2 行已写入，第 3 行失败，接口仍返回 `status=imported`，`df_batch.status=success`，只有 `error_summary` 里有一条错误；`df_import_file.status=imported`。`errors >= 50` 时提前 break，剩余行根本不处理，也同样记 imported/success。
- 根因：把“部分成功”当成成功；没有整批事务或 staging 表；错误行数不参与状态判定；文件级 `status` 未定义 `partial`。
- 证据（真实请求）：
  ```bash
  POST /api/v1/df/imports/CMS_V_BRXX  (3 行，第 4 行 bah 40 字符)
  -> 200 {"status":"imported","imported":2,"total":3,
          "errors":["第 4 行: DataError: (1406, \"Data too long for column 'bah' at row 1\")"]}
  db: df_batch id=4 status=success rows_scanned=3 rows_upserted=2
      df_import_file id=4 status=imported error_msg=第 4 行: DataError...
  ```
- 修复建议：整文件一个事务（或先写 staging 再一次性 upsert+swap）；`errors>0` 时状态至少 `partial`、批次 `partial/failed`，并把错误行数/成功行数一起回执；错误超过阈值时整体回滚而不是“已处理前 50 个错误”。
- 置信度：高

### DF-004 【P1】`PUT /views/{id}` 是覆盖式更新：只传 remark 也会清空 source_object/uniq_field/relation_field/watermark_field 并把 sync_mode/status 重置

- 位置：`services/data-front/backend/src/api/v1/views.py:98`、`:101`、`:102`、`:106`、`services/data-front/backend/src/sql/views.py:36`
- 现象/触发条件：任何只更新部分字段的调用（脚本、后续 UI 改版、第三方集成）都会把未传字段变成 `None/""`，其中 `source_object` 被写成空串、`sync_mode` 回落 `incremental`、`status` 回落 `draft`，直接导致任务被调度器判定“视图未上线”而停跑。
- 根因：Pydantic 模型全部 Optional，但 SQL 是无条件 `SET`；未使用 `exclude_unset` 或 `COALESCE`。
- 证据（真实请求，已还原）：
  ```bash
  PUT /api/v1/df/views/23  {"remark":"audit-probe"}     -> 200
  GET /api/v1/df/views/23
  -> source_object:""  uniq_field:null  relation_field:null  watermark_field:null
     sync_mode:"incremental"(原 file_import)  status:"draft"
  ```
- 修复建议：改为 `UpdateModel(exclude_unset=True)` + 动态 SET，或每个字段 `COALESCE($n, 列)`；源对象/三键变更必须显式传值。
- 置信度：高

### DF-005 【P1】“试跑 preview-run”恒 500：`fetch_page(columns=["*"])` 触发非法标识符

- 位置：`services/data-front/backend/src/engine/sync_runner.py:246`、`services/data-front/backend/src/engine/source_adapter.py:101`
- 现象/触发条件：对任意已配置连接的视图点“试跑前 100 行”，请求 500；上线前唯一的安全校验手段不可用。
- 根因：`test_view_preview` 传 `["*"]`，`fetch_page` 对每个列做 `_assert_ident`，`*` 不匹配 `^[A-Za-z]...`，在建立连接前就抛 `AdapterError`；即使放开校验，`ORDER BY {cols.split(',')[0]}` 也会生成 `ORDER BY *`。
- 证据：
  ```python
  a.fetch_page(cfg, "CMS_V_X", ["*"], None, None, 0, 100)
  -> AdapterError 非法标识符: '*'
  # 真实请求（连接指向不可达 127.0.0.1:1，仍先命中该错误；SQL 生成前失败）
  POST /api/v1/df/views/1/preview-run?limit=10 -> 500 {"message":"服务器内部错误"}
  ```
- 修复建议：`columns=["*"]` 时走独立分支（`SELECT * FROM obj`，不加 ORDER BY 或用主键），或按 field_map 的目标列/源列显式投影；`AdapterError` 映射为 422/502 并回显原因。
- 置信度：高

### DF-006 【P1】全量（full）模式从不删除/撤销源端已消失的行；`is_revoked`/`rows_revoked` 全链路是死字段

- 位置：`services/data-front/backend/src/engine/sync_runner.py:137`（`_run_full` 仅 upsert）、`:225`/`:236`（`rows_revoked=0`）、`:159`（group_refresh 只对“当日 ods_ba 出现过的 relation”删除）、`services/data-front/backend/src/checker/__init__.py:38`（重复检查不看 `is_revoked`）
- 现象/触发条件：字典类视图（DICT_USER/DICT_DEPT/CMS_V_DRUG_DDD，sync_mode=full）在源端删除医师/科室/药品后，ODS 仍永久保留旧行；下游 bern-drg/quota/administration 继续消费失效字典。任何同步模式都不写 `is_revoked=1`，`df_batch.rows_revoked` 恒 0。
- 根因：“全量覆盖”被实现成“全量 upsert”；软删除字段只建表未落地。
- 证据：`_run_full` 循环内只有 `conn.execute(upsert_sql)`，函数内无 DELETE/UPDATE is_revoked；`grep -rn "is_revoked" src` 仅命中 DDL 文本与 checker 之外的 0 处赋值；`rows_revoked=0` 硬编码于 `sync_runner.py:225,236`、`file_importer.py:114,131`。
- 修复建议：full 模式用“同步批次影子列 + 批后 `UPDATE ... SET is_revoked=1 WHERE sync_batch_id<>本批`”或 staging+swap；统计真实 revoked 数；下游查询统一过滤 `is_revoked=0`。
- 置信度：高

### DF-007 【P1】cron 只校验“5 段”，非法表达式落库且静默不注册，接口仍返回成功/错误的任务数

- 位置：`services/data-front/backend/src/api/v1/tasks.py:25`（只 `len(parts)!=5`）、`:55`、`services/data-front/backend/src/scheduler/__init__.py:115`（CronTrigger 失败仅 warning）、`:123`（返回 `len(tasks)` 而非实际注册数）
- 现象/触发条件：保存 `aa bb cc dd ee` + `enabled=1`，接口 200 “调度器已重载（1 个启用任务）”，日志 `cron 非法: Invalid month name "dd"` + `已注册同步任务 1 个`，实际 job=0。任务从此永不执行，但 UI 显示已启用、上次状态为空。
- 根因：校验与注册都只看段数/任务条数，不一致；`reload_jobs` 吞掉异常不回报。
- 证据（真实请求，已还原）：
  ```bash
  PUT /api/v1/df/tasks/sync/1 {"cron_expr":"aa bb cc dd ee","enabled":1,...}
  -> 200 {"message":"同步任务已更新，调度器已重载（1 个启用任务）"}
  log: WARNING 任务 sync_cms_v_ba_index cron 非法: Invalid month name "dd"
       INFO 已注册同步任务 1 个            # 实际 add_job 0 次
  ```
- 修复建议：保存前 `CronTrigger.from_crontab(expr)` 校验并 422；`reload_jobs` 返回 `(registered, failed[])`，把失败任务写 `last_status=error/last_message` 并在 API 返回。
- 置信度：高

### DF-008 【P1】调度锁固定 TTL 1h、释放非原子、`overlap_policy=queue` 未实现 → 长任务重叠/并发重复同步

- 位置：`services/data-front/backend/src/scheduler/__init__.py:35`（`try_lock`）、`:50`（GET 后 DELETE）、`:75`（`ttl=3600` 写死）、`:76`（锁冲突只 log 直接 return）、`services/data-front/backend/src/api/v1/tasks.py:56`（接受 queue 但无人读取）
- 现象/触发条件：
  - 大于 1 小时的批次（大表全量/整组刷新常见）锁自动过期，下一个 cron 触发会与仍在运行的实例并行写同一张 ods 表；
  - `release_lock` 先 GET 再 DEL，若锁在两步之间过期并被他人获取，会误删他人锁；
  - UI 明确提供“排队”策略，代码从不读取 `overlap_policy`，queue 实际等同 skip，且被跳过的批次没有任何记录。
- 根因：TTL 与任务时长耦合、无续租/心跳；释放无 Lua CAS；策略字段未接线。
- 证据：`grep -rn overlap_policy src` 仅出现在 API 校验与 SQL 列，engine/scheduler 无读取；锁冲突分支仅 `logger.info` 后 return，不写 `df_batch`/`last_status=skipped`。
- 修复建议：锁带心跳续租（或按最长任务动态 TTL）、`EVAL` 比较 token 后删除；实现 queue（DB 队列/信号量）或删掉该选项；跳过时落 `skipped` 批次，便于监控。
- 置信度：高

### DF-009 【P1】文件导入在事件循环内同步 hash+解析整文件+逐行写，无并发/行数限制 → 阻塞整个服务

- 位置：`services/data-front/backend/src/engine/file_importer.py:50`（`hashlib.sha256(content)`）、`:70`（`_read_file`，openpyxl 全量 `list(iter_rows)`）、`:94`（逐行 await，单行往返）、`services/data-front/backend/src/api/v1/imports.py:55`（`await file.read()` 全量入内存后才判 50MB）
- 现象/触发条件：上传 50MB xlsx/百万行 CSV 时，`async def` 端点内执行同步 CPU/解析工作，事件循环被独占数十秒到数分钟，期间所有 API（含调度器回调）停顿；并发上传 N 份即 N×内存 + N×阻塞。行数无上限，OF 循环无 yield 点（`_read_file` 阶段完全没有）。
- 根因：CPU/解析工作未 `asyncio.to_thread`，文件未流式处理，大小校验位置晚于读入，缺少限流。
- 证据：代码如上；`_MAX_SIZE` 校验（`imports.py:56`）发生在 `content = await file.read()` 之后；`_read_file` 使用 `list(ws.iter_rows(values_only=True))`。
- 修复建议：`await asyncio.to_thread(_read_file, ...)` + 流式/分块解析；先按 `Content-Length` 拒绝；限制单文件行数；导入任务改为后台任务 + 批次轮询，并加并发信号量。
- 置信度：高

### DF-010 【P1】前端导入结果契约与后端不一致：成功导入也显示“导入失败”，行数显示 undefined

- 位置：`services/data-front/frontend/src/views/FileImport.vue:51`、`:55`、`:154`、`:156`、`services/data-front/frontend/src/api/imports.ts:18`、后端 `services/data-front/backend/src/engine/file_importer.py:122`
- 现象/触发条件：后端返回 `{status:"imported", imported, total, errors}`；前端判断 `status === 'success' / 'partial'`，读取 `total_rows/inserted/error_rows/batch_id`。因此任何成功导入都走 else 分支弹“导入失败”，结果卡片显示“总行数 undefined · 写入 undefined · 错误 undefined”；历史表 `imported/rejected` 也没有中文映射。
- 根因：前后端各自定义状态枚举与字段名，无契约测试。
- 证据：后端真实响应见 DF-003；`FileImport.vue:51` `:icon="lastResult.status === 'success' ? ...`、`:55` `lastResult.total_rows`、`api/imports.ts:18-25` 字段定义；`STATUS_NAMES` 仅含 `pending/success/partial/failed/duplicate`，不含后端 `parsing/imported/rejected`。
- 修复建议：统一枚举（`imported|partial|rejected`）与字段（`total/imported/errors`），或后端按前端契约输出；补一条 Playwright 上传断言。
- 置信度：高

### DF-011 【P1】外部源/DB 异常统一变成裸 500：AdapterError、FK 违约、负 limit、超长文件名全部无提示、无上下文日志

- 位置：`services/data-front/backend/src/core/exceptions.py:71`（兜底 handler 返回固定 500）、`services/data-front/backend/src/api/v1/views.py:135`（discover）、`:195`（preview）、`services/data-front/backend/src/api/v1/connections.py:98`、`services/data-front/backend/src/api/v1/batches.py:29`（`min(limit,500)` 允许负数）、`services/data-front/backend/src/engine/file_importer.py:59`（insert 在 try 之外）
- 现象/触发条件：
  - 源库连不上/驱动报错 → `/views/{id}/discover`、`/preview-run` 一律 500 “服务器内部错误”，用户无法区分配置错误与网络错误；
  - `PUT /views/2 {"source_conn_id":99999}` → FK 违约 500；
  - `GET /batches?limit=-1` → 500（日志 `... near '-1'`）；
  - 上传 300 字符文件名 → `DataError: Data too long for column 'file_name'` 500。
- 根因：业务异常层次只覆盖 AppException；第三方/DB 异常未映射；参数无下界校验；兜底 handler 只返回固定文案，不做 `logger.exception` 与请求关联。
- 证据：
  ```bash
  POST /api/v1/df/views/1/discover          -> 500 {"message":"服务器内部错误"}
  PUT  /api/v1/df/views/2 {"source_conn_id":99999} -> 500
  GET  /api/v1/df/batches?limit=-1          -> 500
  POST /api/v1/df/imports/CMS_V_BRXX (300字符文件名) -> 500
  log: pymysql.err.ProgrammingError (1064) "... near '-1'"
       pymysql.err.DataError (1406) "Data too long for column 'file_name'"
  ```
- 修复建议：`AdapterError → 422/502`、`IntegrityError/DataError → 422` 并附字段；`limit` 用 `Query(ge=1, le=500)`；文件名截断/校验；兜底日志写 `logger.exception` + request_id。
- 置信度：高

### DF-012 【P1】HIS 连接口令使用仓库内公开占位密钥/开发态零填充密钥加密，生产脚本只校验长度

- 位置：`env.conf:29`（`ENCRYPTION_KEY=your_32_byte_aes_key_here!!!`，28 字符，git 跟踪）、`packages/shared-python/ywjg_common/config.py:77`（`key.ljust(32,"0")` 开发兜底）、`start-prod.sh:50`（仅校验 `KEY_LEN >= 33`）、`services/data-front/backend/src/api/v1/connections.py:53`
- 现象/触发条件：当前运行日志明确打印 `CRITICAL ENCRYPTION_KEY missing/too short: using insecure padded key`。`df_connection.password_enc` 由 `your_32_byte_aes_key_here!!!0000` 加密；任何拿到 `env.conf`（仓库）与数据库备份/只读账号的人都能离线解出 HIS 账号口令。生产若把占位符替换成任意 ≥32 字符的弱值，长度校验同样放行。
- 根因：密钥以占位符入仓；开发兜底把短密钥补零而不是拒绝；生产校验只判长度。
- 证据：`env.conf:29`；启动日志 `.logs/dev/data-front-backend.log:169` CRITICAL；`start-prod.sh:50-54` 仅长度检查；`df_connection` 表名与用途见 `V1__mysql_baseline.sql:12-29`。
- 修复建议：所有环境强制 ≥32 随机密钥并拒绝已知占位符/补零；生产走 KMS/secret 挂载；提供密钥轮换（版本号 + 重加密）与启动自检；`env.conf` 移出仓库或改为 example。
- 置信度：高

### DF-013 【P1】ODS 预览脱敏按列名子串匹配：姓名/病案号/住址/患者 ID 全部明文，同时误伤大量业务字段

- 位置：`services/data-front/backend/src/sql/preview.py:4`（`SENSITIVE_PATTERNS=("sfzh","sfzjhm","dh","phone","lxdh","jtdh","dhhm","yb")`）、`:16`、`:21`、`services/data-front/backend/src/api/v1/preview.py:25`
- 现象/触发条件：只要拥有 `df:monitor:read` 即可翻页读取全量患者数据。实测 `ods_ba` 中 `xm`（姓名）、`bah`（病案号）、`dz`（地址）、`patient_id/visit_id` 明文；`sfzh/dh` 被掩码。反向误伤：任何含 `yb` 的列（`ybjg/yblx/ybzffs/rybf/cybf/yb1/yb2/yb3`…）都被掩码，含 `dh` 的 `dwdh` 也被掩码，破坏正常业务字段。
- 根因：敏感列判定用“列名包含子串”，没有字段字典/白名单；掩码函数对所有值 `str()` 并截断 120 字符，改变类型与内容。
- 证据（真实请求，测试行已删除）：
  ```
  insert ods_ba(xm,bah,sfzh,dh,dz,zyys,relation_field)
  GET /preview/ods_ba
  -> {"xm":"张三丰","bah":"BA0001","sfzh":"110****1234","dh":"138****8000",
      "dz":"北京市某区某路1号","zyys":"李医生","_id":"1"}
  ```
- 修复建议：改为显式敏感列清单（姓名/病案号/证件/电话/地址/患者ID），支持按角色分级；掩码保持类型（数字/日期不转字符串），不要用统一 120 字符截断（或仅对展示层做省略）；补脱敏单测覆盖 `ods_ba` 全部 217 列。
- 置信度：高

### DF-014 【P1】“元数据发现”覆盖式删除全部人工映射，且把源字段名直接当目标列，不校验目标表是否存在该列

- 位置：`services/data-front/backend/src/api/v1/views.py:137`（同名直通 rows）、`:141`（事务内 `replace_field_maps`）、`services/data-front/backend/src/sql/views.py:63`（先 DELETE 再逐条 INSERT）、`:79`（table_columns 仅用于同步期）
- 现象/触发条件：已人工配置好映射的视图，点一次“元数据发现”即清空原映射；若源字段与 ODS 列名不一致（如源 `BAH` → 目标 `bah` 尚可，但 `UPDATE_DATE`→`update_date` 之外的 `XM` vs `xm` 大小写、或中文列名），生成的目标列在 ODS 表不存在，直到首次同步才报 `目标列不存在于 ...`，任务全批失败。无备份/无 diff 确认。
- 根因：破坏性写 + 隐式“同名直通”假设 + 校验时机过晚。
- 证据：`replace_field_maps` 第一条语句 `DELETE FROM datafront.df_field_map WHERE view_def_id=$1`；`discover_fields` 的 rows 使用 `f["name"]` 作为 target_column（第 138 行），未与 `information_schema` 比对；`_load_task_context` 直到同步时才校验（`sync_runner.py:56-59`）。
- 修复建议：发现结果先返回 diff，人工确认后再替换；对目标列存在性/类型做预校验并高亮不可映射列；保留上一版映射（版本表）支持回滚。
- 置信度：高

### DF-015 【P2】导入幂等用 (view,file_hash) 拒绝所有重复内容，失败文件永远无法重试；并发上传有竞态 500

- 位置：`services/data-front/backend/src/engine/file_importer.py:51`（按 hash 查记录，不看 status）、`:55`（直接 rejected）、`:59`（插入 `df_import_file`）
- 现象/触发条件：首次因“未配置字段映射/GBK 编码/BadZip”失败后，修正配置再用同一文件上传，仍被拒：`文件已导入过（记录 #1，状态 rejected）`。两个并发相同文件上传会同时通过 SELECT，第二个 INSERT 撞 `UNIQUE(view_def_id,file_hash)` → 未捕获 → 500。
- 根因：幂等键覆盖“失败”记录；查重与插入非原子；未用 upsert/唯一冲突处理。
- 证据（真实请求）：
  ```
  1st: POST imports/CMS_V_BRXX -> {"status":"rejected","errors":["SyncError: 该接口未配置字段映射"]}
  2nd: 同一文件             -> {"status":"rejected","errors":["文件已导入过（记录 #1，状态 rejected）"]}
  ```
- 修复建议：仅对 `status in ('imported','partial')` 做幂等拒绝；失败记录允许重试（或在重试时复用记录）；用 `INSERT ... ON DUPLICATE KEY` + 行锁串行化。
- 置信度：高

### DF-016 【P2】声明支持 .xls 与 CSV，实际 .xls 必失败、GBK CSV 必失败

- 位置：`services/data-front/backend/src/api/v1/imports.py:14`（允许 `.xls`）、`services/data-front/backend/src/engine/file_importer.py:38`（openpyxl 只能读 xlsx）、`:33`（仅 `utf-8-sig`）
- 现象/触发条件：国内 HIS/绩效系统导出的 `.xls`（BIFF）或 GBK CSV 上传后：`BadZipFile: File is not a zip file` / `UnicodeDecodeError: 'utf-8' codec can't decode byte 0xcd...`，用户被引导到“格式不支持”但实际上传入口明确接受这些扩展名。
- 根因：解析器与扩展名/编码声明不匹配，无编码探测。
- 证据（真实请求）：
  ```
  filename=audit2.xls + CSV bytes -> BadZipFile: File is not a zip file
  filename=audit_gbk.csv          -> UnicodeDecodeError: 'utf-8' codec can't decode byte 0xcd
  ```
- 修复建议：`.xls` 用 `xlrd`/`pandas` 或直接不支持并从 accept/白名单移除；CSV 依次尝试 utf-8-sig/gb18030；错误提示明确“检测到 GBK，请另存为 UTF-8”或自动转码。
- 置信度：高

### DF-017 【P2】字段映射的 required_yn / pk_yn / value_map / transform_type(trim/upper/lower/dict) 全部未实现，且导入时静默丢弃目标列不存在的映射

- 位置：`services/data-front/backend/src/engine/sync_runner.py:70`（仅识别 `encrypt`）、`:83`（`_row_values` 直接取值）、`services/data-front/backend/src/engine/file_importer.py:77`（`maps = [m for m in maps if m["target_column"] in table_cols]`）
- 现象/触发条件：UI 可勾选必填、主键、选择裁剪/大写/小写/字典映射，但同步/导入完全不执行；必填字段为空也照写 NULL；`value_map_id` 无人读取；文件导入时映射列若不存在于目标表会被悄悄过滤，用户以为已导入全部列。
- 根因：映射元数据只存不用；导入路径用“过滤”代替“报错”。
- 证据：`grep -rn "required_yn\|pk_yn\|value_map_id\|transform_type" src` 仅在 DTO/SQL 出现；`transform_type` 唯一消费点是 `== "encrypt"`（`sync_runner.py:70,179`）。
- 修复建议：要么实现转换/校验（在 `_row_values` 前统一 transform pipeline），要么从 UI/模型中移除并返回 422；映射列不存在应直接拒绝导入，而不是静默跳过。
- 置信度：高

### DF-018 【P2】对账器口径错误：按 sync_batch_id 计数、失败批次恒通过、重复执行结果累积、不存在的批次返回 200

- 位置：`services/data-front/backend/src/checker/__init__.py:25`（`count(*) ... WHERE sync_batch_id=$1`）、`:30`（failed 时 `ok=True`）、`:38`（dup 全表）、`:67`（每次 INSERT）、`services/data-front/backend/src/api/v1/batches.py:66`（不校验批次存在）
- 现象/触发条件：
  - upsert 会把旧行的 `sync_batch_id` 覆盖为新批次，历史批次重跑对账时 actual 变 0 → 误报“不一致”；
  - 同批次内源端重复键被 upsert 合并时 actual < expect → 误报；
  - 失败批次 `row_count` 直接 passed=True（假绿）；
  - 重复点“执行对账”会在 `df_check_result` 追加同类型多条，UI 列表出现重复；
  - `POST /batches/999/check` 返回 200 “完成 0 项”，`GET /batches/999/checks` 也返回空数组而非 404。
- 根因：对账没有批次快照/键集合；状态判定与计数口径未区分 insert/update；结果表无唯一约束。
- 证据：
  ```bash
  POST /api/v1/df/batches/999/check -> 200 {"message":"完成 0 项对账检查","data":[]}
  POST /api/v1/df/batches/4/check   -> 200 {"data":[{"check":"row_count","passed":true},...]}
  GET  /api/v1/df/batches/4/checks  -> check_type/expect_value/actual_value（与 POST 返回字段名不同）
  ```
- 修复建议：对账改用“批次开始/结束时的键集合校验和”或 `df_batch_key` 快照表；失败批次标 N/A；`df_check_result` 加 `(batch_id,check_type)` 唯一键并 upsert；批次不存在返回 404。
- 置信度：高

### DF-019 【P2】数据预览每页执行 `SELECT *`（ods_ba 217 列）+ 全表 `COUNT(*)` + 深 OFFSET

- 位置：`services/data-front/backend/src/sql/preview.py:32`、`:39`、`services/data-front/backend/src/api/v1/preview.py:30`
- 现象/触发条件：每次翻页对 217 列宽表取 200 行并对全表 count；ODS 累积到千万行后，预览页响应时间随表大小线性增长，极端 `page=9999999999999` 仍会接受并做巨大 OFFSET（实测 200 返回空但 SQL 已执行）。
- 根因：无列投影、无 count 缓存/近似值、无 keyset 分页、page 无上界。
- 证据：`preview_rows` 固定 `SELECT * ... LIMIT $1 OFFSET $2`；`count_rows` 无 WHERE/缓存；`GET /preview/ods_dip_case?page=9999999999999 -> 200`。
- 修复建议：只投影白名单列（或按 `_id` 倒序 keyset），count 用缓存/近似值或仅在首页计算；限制 page 上限；大表加采样预览。
- 置信度：高

### DF-020 【P2】源库连接/测试无 connect/login/statement 超时，重复请求可耗尽 `to_thread` 线程池

- 位置：`services/data-front/backend/src/engine/source_adapter.py:28`（oracledb.connect 无 timeout）、`:37`（pymssql 无 login_timeout）、`:96`（每次 fetch 新建连接）、`services/data-front/backend/src/api/v1/connections.py:98`（`asyncio.to_thread`）
- 现象/触发条件：`df:connection:write` 用户把 host 指向黑洞 IP 或不可达网段后反复点“测试”，oracledb 默认无连接超时、pymssql 默认 60s；默认线程池（约 32）被占满后，所有 `to_thread` 调用（含同步任务分页）排队，表现为全服务卡死。
- 根因：驱动层未设置超时；无熔断/限流；同步任务每页都重新建连。
- 证据：`_connect_oracle`/`_connect_mssql` 参数中无 `tcp_connect_timeout`/`login_timeout`/`read_timeout`；`fetch_page` 在 `with _get_conn(cfg)` 内每次调用新建连接（第 121 行）。
- 修复建议：统一设置连接/登录/查询超时；连接池化（按 connection_id 复用）；测试连接加全局限流与熔断；把 host 限制在内网白名单（也缓解 SSRF）。
- 置信度：高

### DF-021 【P2】全链路 `org_id` 硬编码 1，预览/同步/对账均无组织隔离

- 位置：`services/data-front/backend/src/engine/sync_runner.py:88`（`vals.append(1)`）、`:186`/`:195`（group_refresh org_id=1）、`services/data-front/backend/src/engine/file_importer.py:96`、`services/data-front/backend/src/checker/__init__.py:38`/`:50`、`services/data-front/backend/src/sql/preview.py:34`
- 现象/触发条件：`public.sys_user` 有 `org_id` 字段、`CurrentUser.org_id` 已加载，但所有写入固定 1、所有查询不过滤 org。多机构/集团部署时（或同一实例接入第二家医院）会串数据；当前单机构部署下不显现。
- 根因：单机构假设未在架构上约束，也没有断言/开关。
- 证据：上述行号；`dependencies.py:66` 返回 `org_id=row["org_id"]`，但 src 内无任何 `user.org_id` 使用。
- 修复建议：org_id 从连接配置/用户上下文获取并写入，所有读取加 `org_id` 过滤；若确认单机构，增加启动断言/文档约束并删除未使用字段。
- 置信度：高（代码事实）/中（是否多机构部署）

### DF-022 【P2】文件导入批次 task_id=0：无法重跑却提示“已触发”，失败批次不关联 batch_id，产生孤儿批次

- 位置：`services/data-front/backend/src/engine/file_importer.py:66`（`task_id=0`）、`:107`（仅成功路径回填 batch_id）、`services/data-front/backend/src/api/v1/batches.py:82`（rerun 直接用 task_id）
- 现象/触发条件：对文件导入批次点“重跑”，接口 200 “已触发重跑”，实际 `_run_with_lock(0)` 取不到任务直接 return，不产生新批次（实测批次列表无新增）；导入失败时 `df_import_file.batch_id` 为 NULL，但 `df_batch` 已存在（`imports` 的 batch 创建在 try 之外），UI 无法从文件记录跳到失败批次；`list_batches` 的 task_code 为 null。
- 根因：导入复用 sync 批次但 task_id 用哨兵 0，重跑路径未按 task_type 分流；batch_id 回填只在成功分支。
- 证据：
  ```bash
  POST /api/v1/df/batches/4/rerun -> 200 {"message":"已触发重跑，请刷新批次列表查看"}
  # 2s 后批次列表仍无新记录；日志无同步任务执行
  # 失败上传后：df_import_file(id=3).batch_id=NULL，df_batch(id=3) 存在
  ```
- 修复建议：文件导入用 `task_type='import'` 并在 rerun 中按批次类型分流（重放文件需保存原文件或拒绝并提示）；所有路径都回填 batch_id；不存在可重跑对象时返回 409。
- 置信度：高

### DF-023 【P2】手动触发/重跑用 `create_task` 且不持引用、不落“排队/运行中”状态；禁用任务静默 skip

- 位置：`services/data-front/backend/src/api/v1/tasks.py:79`、`services/data-front/backend/src/api/v1/batches.py:82`、`services/data-front/backend/src/scheduler/__init__.py:82`（`not task["enabled"]` 直接 return）
- 现象/触发条件：接口总是先返回“已触发”；任务被禁用、视图未上线（后者有 skipped 记录）、或事件循环回收了未持有引用的 Task 时，用户永远看不到执行/失败；`asyncio.create_task` 的返回值随即丢失，异常仅进事件循环默认日志。
- 根因：异步任务未纳入任务表/未保存引用；返回语义为“已排入”而非“已执行”，但文案与前端当作已执行。
- 证据：两处 `asyncio.get_running_loop().create_task(_run_with_lock(...))` 均未存入集合/变量；`_run_with_lock` 在 `not task["enabled"]` 时仅 return（不写 last_status）。
- 修复建议：维护 `set[Task]` 全局引用并 add_done_callback 记录异常；先写 `df_batch(status='queued')` 再返回 batch_id（202）；禁用任务返回 409。
- 置信度：高

### DF-024 【P2】缺少“目标列不可重复 / uniq_field 必须被映射”的校验：运行期重复列报错或 ON DUPLICATE KEY 失效导致重复行

- 位置：`services/data-front/backend/src/api/v1/views.py:170`（只校验每列合法，不校验重复）、`services/data-front/backend/src/engine/sync_runner.py:69`（直接拼接全部映射列）、`:72`（uniq 未验证是否在映射内）、`services/data-front/backend/src/sql/views.py:63`
- 现象/触发条件：
  - 两条映射指向同一 target_column → `INSERT (... xm, xm ...)`，MySQL `Column 'xm' specified twice`，整个批次失败；
  - 唯一键列未出现在映射中（如 `RELATION_FIELD` 未映射）→ INSERT 中该列为 NULL，唯一索引对 NULL 不去重，每次同步都追加新行（看似成功、数据翻倍）。
- 根因：映射保存时只做正则校验，不做集合级一致性校验；`_load_task_context` 只校验列存在。
- 证据：`_build_upsert_sql` 用 `[m["target_column"] for m in maps]` 直接生成列清单；`replace_fields` 无 `len(set())` 校验；`_load_task_context`（`sync_runner.py:55-59`）不含 uniq 映射检查。
- 修复建议：保存映射时校验目标列唯一、uniq_field 必须映射且非空、必填列存在；同步前再次断言，失败信息指明具体列。
- 置信度：高

### DF-025 【P2】列表接口无 offset/分页，`limit` 无下界；批次/导入/视图一次全量返回

- 位置：`services/data-front/backend/src/api/v1/batches.py:23`、`:29`（`min(limit,500)`）、`services/data-front/backend/src/sql/batches.py:30`（仅 LIMIT）、`services/data-front/backend/src/api/v1/imports.py:23`（LIMIT 200 无 offset）、`services/data-front/backend/src/api/v1/views.py:65`、`services/data-front/backend/src/api/v1/tasks.py:42`
- 现象/触发条件：前端只能看最近 200/500 条，无法翻页查历史；传 `limit=-1` 直接 500（见 DF-011）；视图/任务列表随增长无分页。
- 根因：列表契约缺少 page/page_size/offset，limit 只做上限截断。
- 证据：`GET /batches?limit=-1 -> 500`；`list_batches` SQL 结尾 `LIMIT $3`，无 OFFSET；`list_imports` 硬编码 `LIMIT 200`。
- 修复建议：统一 `page/page_size`（`Query(ge=1,le=500)`）+ 总数；批次表加 `(started_at)`/`(view_def_id,started_at)` 索引。
- 置信度：高

### DF-026 【P2】整组刷新固定 `LIMIT 5000` 关系、0 关系也记 success、扫描/写入统计口径错误

- 位置：`services/data-front/backend/src/engine/sync_runner.py:162`（`LIMIT 5000` 无 ORDER BY）、`:170`（空清单 `return 0,0` → 批次 success）、`:201`（返回 `(len(rows), len(rel_list))`）
- 现象/触发条件：当日病案超过 5000 例时，超出的 relation 永远不刷新（无日志/无告警）；ods_ba 尚未同步时整组刷新返回 0 行却标记 success（监控绿灯但数据未更新）；`rows_scanned` 被填成关系数、`rows_upserted` 填成明细行数，与 UI“扫描行/写入行”语义不符。
- 根因：常量硬编码、空输入不区分“无需执行”和“执行成功”、统计字段复用错位。
- 证据：SQL `LIMIT 5000` 在 `_run_group_refresh` 第 166 行；`if not rel_list: return 0, 0` 由 `run_sync_task` 记为 success。
- 修复建议：流式分页处理全部 relation（或可配置上限并在超限时告警/失败）；0 关系返回 `skipped` 并写原因；统计改为 `relations`/`details` 两个独立字段。
- 置信度：高

### DF-027 【P2】前端运行监控/映射页与后端字段契约不符：对账结果字段名、trigger 枚举、elapsed_ms

- 位置：`services/data-front/frontend/src/views/BatchMonitor.vue:183`（只映射 `manual/schedule`，后端是 `cron`）、`:218`（把 POST check 的 `{check,passed}` 直接当 `check_type` 行）、`services/data-front/frontend/src/views/ViewMapping.vue:189`（`previewData.elapsed_ms`）
- 现象/触发条件：执行对账后弹窗“检查项”列全空，直到关闭重开才显示；同步批次“触发”列显示英文 `cron`；试跑弹窗显示“耗时 undefinedms”。
- 根因：同一资源的读/写响应字段不一致，前端未做归一化。
- 证据：后端 `POST /batches/{id}/check` 返回 `{"check":"row_count","passed":true}`，`GET .../checks` 返回 `{"check_type":...}`；`run_sync_task` 写 `trigger_type="cron"`；`test_view_preview` 返回 `rows/total/columns/null_rate`，无 `elapsed_ms`。
- 修复建议：统一响应 DTO（POST 直接返回与 GET 相同结构），trigger 枚举改为 `cron/manual` 并前端映射，试跑补 `elapsed_ms` 或前端移除。
- 置信度：高

### DF-028 【P2】Redis 关闭（默认配置）时 refresh 白名单为进程内存，跨服务 refresh 必然 401；多 worker 下调度锁也失效

- 位置：`services/data-front/backend/src/api/v1/auth.py:53`、`packages/shared-python/ywjg_common/redis_client.py:44`（内存降级）、`services/data-front/backend/src/scheduler/__init__.py:40`（RuntimeError 降级进程内锁）
- 现象/触发条件：`env.conf` 为 `REDIS_ENABLED=false`；门户在 8001 登录写入 8001 进程内存的 `rt:{jti}`，data-front 8007 的 `/auth/refresh` 在自己的内存里查不到 → 立即 401。实测刚登录拿到的 refresh_token 在 8007 刷新返回 `刷新令牌已失效`。访问令牌 30 分钟到期后所有子服务会话被强制踢回门户；生产脚本对 `REDIS_ENABLED!=true` 只 WARN 不阻断。
- 根因：RT 白名单存进程内存，跨进程不共享；部署校验过弱。
- 证据：
  ```bash
  login(8001) -> 200
  POST 8007 /api/v1/df/auth/refresh {该 refresh_token}
  -> 401 {"message":"刷新令牌已失效，请重新登录"}
  ```
- 修复建议：生产/多实例强制 `REDIS_ENABLED=true` 并启动失败；或把 RT 白名单落 MySQL（带 jti/epoch/过期索引）；单机开发模式在文档中明确“刷新不可用”。
- 置信度：高

### DF-029 【P2】Schema 约束缺失：连接名无唯一键、df_batch 无 FK/索引、导入 batch_id 无 FK、ods 子表无唯一键

- 位置：`services/data-front/backend/db/migration/V1__mysql_baseline.sql:12`（df_connection 只有 PK）、`:135`（df_batch 无 FK、无 started_at 索引）、`:178`（df_import_file.batch_id 无 FK）、`:463`（ods_diag 等仅 PK）、`:490` 起 ods_oper/ods_fee/ods_fee_yb/ods_fee_detail/ods_order/ods_icu/ods_blood_trans/ods_oper_ext 均无唯一键
- 现象/触发条件：可创建重名连接导致运维误选；`df_batch` 随批次增长，列表 `ORDER BY started_at DESC` 全表 filesort；删除视图/任务后批次成为孤儿；group_refresh 依赖“先 DELETE 再 INSERT”，一旦删除条件不匹配（如 relation 值类型变化）就会重复堆积（这些表没有唯一键兜底）。
- 根因：迁移以“可重复执行”为优先，唯一/FK/索引未补齐；ods 子表唯一键只建了非唯一索引 `idx_*_key`。
- 证据：
  ```sql
  show index from ods_diag;  -- PRIMARY(_id), idx_ods_diag_key(org_id,relation_field,diag_seq) NON_UNIQUE=1
  show index from df_batch;  -- PRIMARY(id) only
  ```
- 修复建议：df_connection 加 `UNIQUE(conn_name)`；df_batch 加 `(view_def_id,started_at)`/`(task_type,started_at)` 索引与 view FK（或定期归档）；ods 明细表补 `(org_id,relation_field,seq)` 唯一键；df_import_file.batch_id 加 FK。
- 置信度：高

### DF-030 【P2】连接删除为硬删除、凭据变更无审计；`last_test_msg` 把内部主机/驱动错误回显给只读角色

- 位置：`services/data-front/backend/src/sql/connections.py:53`（DELETE）、`services/data-front/backend/src/api/v1/connections.py:39`（列表返回 last_test_msg）、`:99`（持久化原始异常）、`db/migration/V2__mysql_routines.sql`（仅 public 域有审计触发器）
- 现象/触发条件：删除连接后无法追溯“谁在何时删了哪个 HIS 连接、原密码是什么版本”；改密码无历史，密钥轮换时无法回滚；只有 `df:monitor:read` 的用户能看到 `last_test_msg` 中的内网主机名、端口、驱动版本、SQL Server 实例名等资产信息。
- 根因：连接表无软删/审计触发器；错误消息未脱敏。
- 证据：`delete_connection` 直接 `DELETE FROM datafront.df_connection`；V1 中 df_* 表无 audit 触发器（V2 只 `USE public`）；`touch_test_result(... msg[:500])` 原样保存并随列表返回。
- 修复建议：改为 `is_deleted` 软删 + 审计触发器/操作日志；密码变更记录密钥版本与操作人；对外只返回“连接失败（错误码）”，详情写服务端日志。
- 置信度：高

### DF-031 【P3】异常兜底不记录上下文，崩溃遗留 `running` 批次无人回收；`df_sync_task.next_run_at` 永不更新

- 位置：`services/data-front/backend/src/core/exceptions.py:71`（无 `logger.exception`、无 request_id）、`services/data-front/backend/src/scheduler/__init__.py:94`（启动只 reload，不清理僵尸批次）、`services/data-front/backend/src/sql/tasks.py:60`（touch 不写 next_run_at）
- 现象/触发条件：进程被 kill/重启时，正在执行的批次永远停留 `running`，监控看板“今日批次”长期挂红；兜底 500 无法从响应关联日志（只有 uvicorn 原始 traceback）；`next_run_at` 字段/接口存在但从未计算，任何依赖它的外部监控都拿不到下次执行时间。
- 根因：缺少启动对账与可观测性字段维护。
- 证据：`grep -rn next_run_at src` 只有 SELECT/DDL，无 UPDATE；`main.py:56` 启动仅 `start_scheduler()`。
- 修复建议：启动时把 `started_at < now()-阈值 AND status='running'` 的批次置 `failed(interrupted)`；异常响应带 `trace_id` 并 `logger.exception`；用 APScheduler `job.next_run_time` 回写 `next_run_at`。
- 置信度：高

### DF-032 【P3】同步写路径性能：每条记录一次往返、每页重新登录源库、深 OFFSET 扫描

- 位置：`services/data-front/backend/src/engine/sync_runner.py:118`（每页事务内 for 循环逐条 `conn.execute`）、`services/data-front/backend/src/engine/source_adapter.py:121`（`fetch_page` 每次新建连接）、`:118`（OFFSET）
- 现象/触发条件：`batch_size=5000` 时单页 5000 次 SQL 往返；每次翻页重新建立 Oracle/MSSQL 连接（含认证握手）；第 N 页扫描并丢弃前 `(N-1)*5000` 行。大表同步耗时呈平方级增长，是 DF-002 漏数窗口的放大器。
- 根因：未用 `executemany`/多值 INSERT；连接未复用；分页用 OFFSET。
- 证据：`for r in rows: await conn.execute(sql, ...)`；`fetch_page` 内 `with _get_conn(cfg) as conn`。
- 修复建议：`executemany` 或每 500 行多值 INSERT；引擎内复用连接（上下文管理器包整个 run）；keyset 分页。
- 置信度：高

### DF-033 【P3】DDL 生成的唯一键与真实 ODS 表不一致，且 `df_ddl_history` 无查询接口/无去重

- 位置：`services/data-front/backend/src/api/v1/views.py:229`（仅按 `uniq_field` 生成唯一键）、`:240`（每次点击 INSERT 一条历史）、`:217`（`CREATE TABLE IF NOT EXISTS`）
- 现象/触发条件：`ods_dip_case` 的真实唯一键是 `(org_id,bah,jzh)`，生成的 DDL 只有 `(org_id,bah)`；`ods_dip_dept_index` 真实为 `(org_id,ksbm,stat_time)`，生成只有 `(org_id,stat_time)`；照此 DDL 建表会错误去重/丢病历。重复点击生成多条相同历史，且无 API 可查历史（只能查库）；目标表已存在时 `IF NOT EXISTS` 静默不生效但接口仍提示“已生成”。
- 根因：唯一键只取单一 `uniq_field`，未读取目标表真实索引；历史表无唯一约束/查询端点。
- 证据：`V1__mysql_baseline.sql:1079`、`:1116` 的复合唯一键；`generate_ddl` 第 233 行 `UNIQUE KEY (\`org_id\`, {key})`。
- 修复建议：DDL 生成从 `information_schema.statistics` 读取目标表真实唯一键（或按视图配置多列唯一键）；历史表加 `(view_def_id,ddl_hash)` 唯一键并补 `GET /views/{id}/ddl-history`；目标表已存在时返回 warning。
- 置信度：高

---

## 技术债/隐患（非缺陷，不计入上表）

- `df_field_map.required_yn/pk_yn/value_map_id` 字段有模型无逻辑（已在 DF-017 计缺陷），但 `df_value_map` 表全链路无 CRUD，属未完成功能。
- `df_view_def` 无创建接口，23 条接口靠迁移种子维护；新增数据源必须改 SQL，属交付方式限制。
- `checker` 的 `fee_three_way` 仅在“ods_ba_index 与 ods_fee_detail 都非空”时执行，且只取最新一例，不是真正的三方对账（与设计文档口径需确认，暂未列为缺陷）。
- 前端 `dist/` 已提交构建产物，与 `src/` 存在漂移风险（本次未比对构建产物）。
- `conftest`/`qa-tests` 未覆盖 data-front 的同步/导入路径，DF-001/003/005 这类缺陷无法被现有 44 条基线测试发现。
- `data-front` 无独立 `secrets/`，JWT 公钥依赖环境变量注入；容器内缺失时服务启动即失败，部署文档需明确。

## 复现与清理说明

- 所有写操作均在 `datafront` 测试库通过真实 API 完成，结束后已清理/还原：
  - `df_check_result`、`df_batch`、`df_import_file`、`df_field_map(view 22)`、`ods_dip_case`、`ods_ba` 探针行、`df_connection`；
  - `df_view_def#23` 按审计前快照恢复；`df_sync_task#1` 恢复 `cron=0 2 * * * / enabled=0`。
- 当前库状态核对：`df_batch=0`、`df_import_file=0`、`ods_dip_case=0`、`df_connection=0`、视图 23 条原值、任务 23 条原值。
- 未连接任何真实 HIS；同步链路证据来自真实函数调用（`_run_incremental`/`_run_group_refresh`）与 SQL 生成捕获，不依赖外部库。
