# data-front 复核状态台账（2026-10-22 复核阶段）

> 复核方式：`services/data-front/**` git 工作区零改动（`git status` 复核，与审计时逐行一致，重点文件 views.py / sync_runner.py / source_adapter.py / file_importer.py / scheduler / checker 全文复读）；`packages/shared-python` 已修 SHR-005（redis_client 重写为同机共享文件降级存储）、SHR-014（AES 密钥字节计长+生产 fail-fast，dev 补零兜底保留）、SHR-006/009/013 等，涉及共享层的 DF-028/DF-012 按新行为重新判定。
> 环境事实：8007 运行中（`/health` ok, env=development）；`REDIS_ENABLED=false`、`ENCRYPTION_KEY=your_32_byte_aes_key_here!!!`（env.conf:29 占位符原样）。live 仅执行 GET/SELECT；POST/PUT/导入/同步类写路径按当前代码静态判定，未触发任何导入或同步任务。
> live/SELECT 佐证：GET `/df/views/2` → source_object=`CMS_V_BA_CHS`、uniq/relation=`RELATION_FIELD`（大写种子仍在，SELECT 复核 23/12/17/9 条大写 src/uniq/rel/wm）；GET `/df/batches?limit=-1` → 500；GET `/df/preview/ods_dip_case?page=9999999999999` → 200 空页；`SHOW INDEX df_batch` 已含 idx_df_batch_task/idx_df_batch_time（V1:1140/1145 落地，推翻审计"PRIMARY only"）；`df_watermark` 仅 watermark_value 无 pk 列；`df_connection` 仅 PRIMARY；`ods_diag` 组合键非唯一、`ods_dip_case` 真实唯一键 (org_id,bah,jzh)；GET `/df/tasks/sync` → next_run_at=null。

## 汇总

| 状态 | 计数 | 编号 |
|---|---|---|
| 未修 | 30 | 001–020、022–027、030–033（除 021/028/029） |
| 已修✅(共享层) | 1 | 028（刷新 401 主症状，SHR-005；调度锁多进程面残留见待修） |
| 未确认 | 0 | — |
| 延后-产品 | 1 | 021（org_id 隔离需产品定多机构口径） |
| 延后-迁移 | 1 | 029（唯一键/FK 补齐属迁移批；df_batch 索引部分已被证伪） |
| 延后-其他批 | 0 | —（DF-012 的 env.conf/start-prod.sh 部分在待修清单标注 infra 归属） |

## 逐条状态表

| 编号 | 级别 | 标题 | 状态 | 复核依据（文件:行 或证据，一两句）|
|---|---|---|---|---|
| DF-001 | P0 | 标识符白名单只认小写，大写种子无法保存、三模式同步必败 | 未修 | 本单元 `views.py:24/32-39`（PG_IDENT_RE `^[a-z_]…`）与 `views.py:101-105`（source/uniq/relation/wm 全部走小写白名单）、`sync_runner.py:34-37/72/161` 逐行原样；live GET /df/views/2 回显 `CMS_V_BA_CHS`/`RELATION_FIELD`，SELECT 复核 23/12/17 条大写 → PUT 回传种子值仍必 422（静态）。 |
| DF-002 | P0 | 增量水位 `>`+OFFSET+先推水位确定性漏数 | 未修 | `source_adapter.py:111-118`（`wm > :1`、ORDER BY 无 tie-breaker、OFFSET 翻页）、`sync_runner.py:127`（`str(v)>str(max_wm)` 字典序）、`:130-133`（max_rows 截断仍提交批内 max）原样；live SELECT `df_watermark` 仍仅 watermark_value 无 pk 列。 |
| DF-003 | P0 | 导入部分失败判 success：逐行自动提交、无整批事务 | 未修 | `file_importer.py:99`（逐行 `await db.execute`，注释"无需事务包裹"）、`:101-105`（单行错误只记 errors、≥50 中止）、`:106`（imported>0 即 imported）、`:113`（批次 success）原样；SHR-013 executemany 事务化未被此路径使用（静态）。 |
| DF-004 | P1 | PUT /views/{id} 覆盖式更新清空未传字段 | 未修 | `views.py:98-107`（未传 → `""/None`、sync_mode 回 `incremental`、status 回 `draft`）+ `sql/views.py:38-47` 无条件全列 SET，无 exclude_unset/COALESCE（写路径静态）。 |
| DF-005 | P1 | 试跑 preview-run 恒 500：columns=["*"] 触发非法标识符 | 未修 | `sync_runner.py:246` 仍传 `["*"]`，`source_adapter.py:101` 对每列 `_assert_ident`（`*` 不过），`:117` `ORDER BY cols[0]` 亦会生成 `ORDER BY *`（POST 路径静态）。 |
| DF-006 | P1 | full 模式从不撤销消失行，is_revoked/rows_revoked 死字段 | 未修 | `sync_runner.py:137-156` `_run_full` 仅 upsert；`:225/:236` `rows_revoked=0` 硬编码；grep `is_revoked` 仅命中 DDL 文本（views.py:223），无赋值点；`checker/__init__.py` 重复检查看不到 is_revoked。 |
| DF-007 | P1 | cron 只校验 5 段，非法表达式落库静默不注册仍返回成功 | 未修 | `tasks.py:25-28` 仍仅 `len(parts)!=5`；`scheduler/__init__.py:115-118` CronTrigger 失败只 warning+continue、`:124` 返回 `len(tasks)` 非注册数（PUT 写路径静态）。 |
| DF-008 | P1 | 调度锁 TTL 1h、释放非原子、overlap_policy=queue 未实现 | 未修 | `scheduler/__init__.py:75`（ttl=3600 写死）、`:50-58`（GET 后 DEL 非原子）、`:76-78`（锁冲突仅 log return 不落批次）；grep `overlap_policy` 仅 API/SQL 列，engine/scheduler 无消费。注：降级锁仍走 `.client` 裸接口（RuntimeError→进程内 `_mem_locks`），未被 SHR-005 文件存储覆盖。 |
| DF-009 | P1 | 导入在事件循环内同步 hash+解析+逐行写，阻塞全服务 | 未修 | `file_importer.py:50`（sha256 同步）、`:70/38-40`（openpyxl `list(iter_rows)` 全量）、`:94`（逐行 await 无 yield 批）；`imports.py:55-57` 50MB 校验发生在 `await file.read()` 全量入内存之后（静态）。 |
| DF-010 | P1 | 前端导入结果契约不符：成功也弹"导入失败"、行数 undefined | 未修 | `FileImport.vue:51/55/154-158` 判 `status==='success'/'partial'`、读 `total_rows/inserted/error_rows`；后端 `file_importer.py:122` 返回 `{status:"imported",imported,total,errors}`；STATUS_NAMES(:118-121) 仍无 `imported/rejected`。 |
| DF-011 | P1 | 外部源/DB 异常统一裸 500，无提示无上下文日志 | 未修 | `exceptions.py:72-74` 兜底固定文案、无 logger.exception/trace_id；`batches.py:29` `min(limit,500)` 允许负数——live GET /batches?limit=-1 → 500；FK 违约/超长文件名无映射（静态）。 |
| DF-012 | P1 | HIS 口令用仓库占位密钥/开发态补零密钥加密，生产脚本只校验长度 | 未修 | `env.conf:29` 占位密钥（28 字符）原样在库；`start-prod.sh:52-54` 仍仅 KEY_LEN≥33；共享层 `config.py aes_key_bytes`（SHR-014）已修字节计长/超长报错/生产 fail-fast，但 **dev <32B 补零兜底被有意保留**（当前仍 CRITICAL 告警路径）→ 核心暴露不变。 |
| DF-013 | P1 | 预览脱敏按列名子串匹配：患者姓名/病案号/住址明文、业务字段误伤 | 未修 | `sql/preview.py:4` 子串 patterns 原样、`:16-29` `mask_value` 仍全值 `str()`+120 截断；`xm/bah/dz/patient_id` 不在清单、含 `yb/dh` 列被误伤。ods_ba 现 0 行无法 live 复现（插探针属写路径，禁做），静态成立。 |
| DF-014 | P1 | 元数据发现覆盖删除人工映射且同名直通不校验目标列 | 未修 | `views.py:137-142` 仍 `f["name"]` 直通 target + 事务内 `replace_field_maps`；`sql/views.py:66` 首条 DELETE；目标列存在性仍延迟到 `sync_runner.py:56-59` 同步期（POST 静态）。 |
| DF-015 | P2 | 导入幂等按 hash 拒绝一切重复，失败文件永不可重试；并发竞态 500 | 未修 | `file_importer.py:51-57` 查重不看 status 直接 rejected、`:59` INSERT 与查重非原子；V1 `df_import_file` `UNIQUE(view_def_id,file_hash)` 仍在（SHOW 复核）→ 并发第二笔撞唯一键未捕获（静态）。 |
| DF-016 | P2 | 声明支持 .xls/GBK CSV 实际必失败 | 未修 | `imports.py:14` 白名单含 `.xls`；`file_importer.py:38` openpyxl 只能 xlsx、`:33` 仅 `utf-8-sig` 解码，无编码探测（上传写路径静态）。 |
| DF-017 | P2 | required/pk/value_map/transform(trim/upper/lower/dict) 全未实现，导入静默丢列 | 未修 | `sync_runner.py:70/179` transform 唯一消费点仍是 `=="encrypt"`；`file_importer.py:77` `maps=[m for m in maps if …]` 静默过滤不存在目标列（grep 复核，静态）。 |
| DF-018 | P2 | 对账口径错误：批计数、失败恒通过、结果累积、不存在批次 200 | 未修 | `checker/__init__.py:25-30`（`WHERE sync_batch_id=$1`、failed→ok=True）、`:67-72` 每次 INSERT 无唯一键、`batches.py:62-67` 不校验批次存在返回"完成 0 项"（POST 静态，代码原样）。 |
| DF-019 | P2 | 预览每页 SELECT *(217 列)+全表 COUNT+深 OFFSET | 未修 | `sql/preview.py:32-40` `SELECT * … LIMIT/OFFSET`、`count_rows` 无缓存；`preview.py:28` 仅校验 page≥1 无上界——live GET page=9999999999999 → 200 且深 OFFSET SQL 已执行。 |
| DF-020 | P2 | 源库连接无 connect/login/statement 超时，可耗尽 to_thread 线程池 | 未修 | `source_adapter.py:31-34/40-43` oracledb/pymssql 参数仍无任何 timeout；`:121` fetch_page 每页新建连接；SHR-006 池超时只覆盖本服务 MySQL 池，不覆盖源库驱动（静态）。 |
| DF-021 | P2 | org_id 全链路硬编码 1，无组织隔离 | 延后-产品 | `sync_runner.py:89/195`、`file_importer.py:96` 固定 1，`checker/preview` 无 org 过滤，原样；修复方向（多机构隔离 vs 单机构断言）依赖产品口径确认。归属：产品口径。 |
| DF-022 | P2 | 导入批次 task_id=0 假"已触发"重跑，失败批不回填 batch_id | 未修 | `file_importer.py:67` 仍 `task_id=0`、batch_id 回填仅成功分支（`:107-109`），异常分支 `:125-127` 不回填；`batches.py:82` rerun `_run_with_lock(0)` 取不到任务静默 return（POST 静态）。 |
| DF-023 | P2 | 手动触发/重跑 create_task 不持引用、不落 queued；禁用任务静默 skip | 未修 | `tasks.py:79`、`batches.py:82` `create_task` 返回值丢弃；`scheduler/__init__.py:82-83` `not enabled` 直接 return 不写状态（静态）。 |
| DF-024 | P2 | 目标列可重复、uniq_field 可不在映射内，运行期报错或重复堆积 | 未修 | `views.py:170-171` 仅逐列 `_safe_ident` 无集合校验；`sync_runner.py:69` 直接拼全部映射列、`:72` uniq 未验证在映射内；`_load_task_context:55-59` 无 uniq 断言（静态）。 |
| DF-025 | P2 | 列表接口无 offset/分页，limit 无下界 | 未修 | `batches.py:23-29` limit 仅上限截断（live ?limit=-1→500）；`sql/batches.py:44` 仅 LIMIT 无 OFFSET；`imports.py:30` 硬编码 LIMIT 200；views/tasks 列表无分页参数（静态+live）。 |
| DF-026 | P2 | group_refresh 固定 LIMIT 5000 无排序、0 关系记 success、统计错位 | 未修 | `sync_runner.py:162-171` `LIMIT 5000` 无 ORDER BY、空清单 `return 0,0` 被 `run_sync_task:223-226` 记 success；`:201` 返回 `(len(rows),len(rel_list))` scanned/upserted 语义错位原样（静态）。 |
| DF-027 | P2 | 前端监控/映射页契约不符：checks 字段名、cron 触发枚举、elapsed_ms | 未修 | `BatchMonitor.vue:184` 仍映射 `manual/schedule`（后端写 `cron`）、`:218-219` 把 POST check 的 `{check,passed}` 直接当 `check_type` 行；`ViewMapping.vue:189` 仍读 `previewData.elapsed_ms`，后端 `test_view_preview` 返回无该字段（静态）。 |
| DF-028 | P2 | Redis 关闭时 refresh 白名单进程内存，跨服务 refresh 必 401 | 已修✅(共享层) | `redis_client.py` 重写：REDIS 未启用降级为同机共享文件存储（get/set/delete/consume 跨进程可见），`auth.py:53` 走包装器即受益；SHR-005 实测 8001 登录→8007 刷新 200（原必 401）。残留：多 worker 调度锁走 `.client` 裸接口仍进程内互斥（计入 DF-008 待修面）；跨机部署仍需 Redis，prod 脚本仅 WARN。 |
| DF-029 | P2 | Schema 约束缺失：连接名无唯一键、batch/import 无 FK、ods 子表无唯一键 | 延后-迁移 | 部分证伪：live SHOW INDEX 复核 `df_batch` 已有 idx_df_batch_task/idx_df_batch_time（V1:1140/1145 已落地，审计"仅 PRIMARY"不成立）。仍缺：`df_connection` 仅 PRIMARY 无 UNIQUE(conn_name)；`ods_diag` 等组合键索引 NON_UNIQUE=1；`df_import_file.batch_id`、`df_batch.view_def_id` 无 FK。修复为补迁移 SQL，归属：迁移批。 |
| DF-030 | P2 | 连接硬删除、凭据变更无审计、last_test_msg 回显内部资产信息 | 未修 | `sql/connections.py:53-58` 仍物理 DELETE（有视图引用守卫但无软删）；`:61-68` 原始异常 msg[:500] 落库、`connections.py:39` 列表原样返回；V2 触发器仅 `public` 域，df_* 无审计（审计触发器部分归迁移）。 |
| DF-031 | P3 | 兜底 500 无上下文日志；崩溃遗留 running 批次无回收；next_run_at 永不更新 | 未修 | `exceptions.py:72-74` 仍无 logger.exception/trace_id；`main.py:56`/`scheduler:94-101` 启动仅 reload 不清理僵尸批次；grep `next_run_at` 仅 SELECT（tasks.py:12/88），live GET /tasks/sync `next_run_at=null`。 |
| DF-032 | P3 | 同步写路径逐条往返、每页重连源库、深 OFFSET | 未修 | `sync_runner.py:119-120/150-151` 事务内 for 循环逐条 `conn.execute`；`source_adapter.py:121` 每次 fetch 新建连接；`:118` OFFSET 分页——与 DF-002 同根，代码原样（静态）。 |
| DF-033 | P3 | DDL 唯一键与真实 ODS 表不一致，ddl_history 无查询/无去重 | 未修 | `views.py:229-233` 仍仅按单一 `uniq_field` 生成 UNIQUE；live SELECT 复核 `ods_dip_case` 真实唯一键 `(org_id,bah,jzh)` → 不一致仍成立；`:240-246` 每次点击 INSERT 历史无 hash 去重，无 GET 历史端点（POST 静态）。 |

## 待修清单（P0→P3，归属）

**P0（3）**
1. DF-001 大小写标识符双白名单（源端 `source_object/uniq/relation/watermark_field` 用 `^[A-Za-z][A-Za-z0-9_$#]{0,127}$`，目标列保持小写）+ 23 条视图回归 —— 归属：本单元（若按"种子统一小写"方案则联动迁移批）。
2. DF-002 增量水位 keyset 化：`df_watermark` 加 `watermark_pk` 列 —— 归属：**本单元 + 迁移**（表结构）；分页/推进逻辑归本单元。
3. DF-003 导入整批事务/staging + partial 状态口径 —— 归属：本单元（状态枚举终值需产品确认，见 DF-010）。

**P1（11）**
4. DF-004 PUT 改 exclude_unset 动态 SET —— 本单元。
5. DF-005 preview-run `*` 独立分支 + AdapterError→422/502 —— 本单元。
6. DF-006 full 模式撤销语义（影子批次/staging-swap、rows_revoked 真实统计、下游过滤 is_revoked=0）—— 本单元 + 迁移（影子列）+ 下游批。
7. DF-007 cron 保存前 CronTrigger 校验 422；reload 回报注册/失败数 —— 本单元。
8. DF-008 锁心跳续租 + Lua CAS 释放 + overlap_policy 接线或删选项；顺带把降级锁改用 redis_client 包装器（文件存储面）—— 本单元（依赖 DF-028 残留面）。
9. DF-009 导入 to_thread/流式 + Content-Length 预检 + 后台任务化 —— 本单元。
10. DF-010 前端导入契约对齐（含 partial/imported/rejected 枚举终值）—— 本单元 + 产品口径。
11. DF-011 AdapterError/IntegrityError 映射、limit Query(ge=1,le=500)、兜底 handler logger.exception+trace_id —— 本单元（handler 与 cooperation-main 的同构修复归其他批）。
12. DF-012 env.conf 占位密钥出库、start-prod.sh 拒已知占位符/弱密钥、密钥轮换 —— 归属：**infra/部署批**（共享层 SHR-014 已半改，dev 补零为兼容存量密文的有意保留）。
13. DF-013 敏感列显式清单 + 角色分级 + 类型保持掩码 —— 本单元 + 产品口径（清单需业务定）。
14. DF-014 元数据发现改 diff 预览确认制 + 目标列存在性预校验 —— 本单元。

**P2（15，除已修 DF-028）**
15. DF-015 幂等仅拦 imported/partial + INSERT 冲突捕获 —— 本单元。
16. DF-016 .xls 支持或移出白名单、CSV gb18030 探测 —— 本单元。
17. DF-017 transform/required/pk 实现或下线（422），导入禁静默丢列 —— 本单元 + 产品口径（value_map 功能去留）。
18. DF-018 对账键集合快照/校验和、failed 批标 N/A、df_check_result 唯一键、404 —— 本单元 + 迁移（唯一键）。
19. DF-019 预览列投影 + count 缓存 + page 上界 —— 本单元。
20. DF-020 源库驱动超时参数 + 连接池化 + 测试连接限流 —— 本单元。
21. DF-021 org_id 贯通或单机构断言 —— **产品口径**（延后）。
22. DF-022 导入 task_type='import' 分流 rerun、全路径回填 batch_id、不可重跑 409 —— 本单元。
23. DF-023 持引用+done_callback、queued 批次 202、禁用 409 —— 本单元。
24. DF-024 映射集合校验（目标列唯一、uniq 必映射）—— 本单元。
25. DF-025 列表统一 page/page_size + 总数 —— 本单元。
26. DF-026 group_refresh 全量流式 + 0 关系 skipped + 统计拆列 —— 本单元。
27. DF-027 前后端 DTO 归一（check 同构、trigger 枚举、elapsed_ms）—— 本单元。
28. DF-029 df_connection UNIQUE、ods 子表唯一键、batch_id/view FK —— **迁移批**（延后；df_batch 索引项已证伪不需修）。
29. DF-030 连接软删+审计触发器、last_test_msg 脱敏 —— 本单元 + 迁移批（触发器）。

**P3（3）**
30. DF-031 启动回收僵尸 running 批次、next_run_at 回写、兜底日志 trace_id —— 本单元。
31. DF-032 executemany/多值 INSERT、连接复用、keyset —— 本单元（SHR-013 已备事务化 executemany 底座；与 DF-002 同修）。
32. DF-033 DDL 读 information_schema 真实唯一键、历史 hash 去重 + GET 端点 —— 本单元。

**共享层残留/联动**：DF-028 主症状已修✅；跨机部署必须 Redis 的启动强约束（prod 脚本仅 WARN）归 infra 批；DF-008 调度锁未接文件存储面，本单元待修时一并处理。
