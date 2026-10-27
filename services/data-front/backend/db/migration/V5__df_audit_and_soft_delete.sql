-- data-front 配置/调度/监控修复配套 DDL 尾迁移（B7b 批，2026-10-23）
-- 目的（三条，均为"应用层已改、表结构必须跟上"的项）：
--   1. df_check_result UNIQUE(batch_id, check_type)（DF-018）：
--      改前 add_check_result 是裸 INSERT，POST /batches/{id}/check 点一次多一份结果，
--      同一检查项在页面上出现三行且新旧结论并存。先按 (batch_id, check_type) 合并历史
--      重复行（保留最新 id），再建唯一键，写侧改成 ON DUPLICATE KEY UPDATE 覆盖。
--   2. df_ddl_history.ddl_hash + UNIQUE(view_def_id, ddl_hash)（DF-033）：
--      改前每次 generate-ddl 都 INSERT 一行，同一份 DDL 点五次留五条"审计"。
--      先回填 SHA2(ddl_content,256)、合并同内容行，再建唯一键，写侧改 INSERT IGNORE。
--   3. df_connection.is_deleted / deleted_at（DF-030）：
--      连接里存的是院内 HIS 地址与账号，物理删除后既无法追溯"当时连的哪台库"，
--      也让历史批次的连接指向悬空；改软删。口径按《研发团队技术规范-Wiki》第 243 行：
--      is_deleted 用于快速过滤，deleted_at（BIGINT 毫秒时间戳）留给后续唯一键复用。
--
-- 不在本文件（归属说明）：
--   - df_connection UNIQUE(conn_name)：DF-029，软删行占位问题需业务确认，仍归延后迁移批；
--   - df_* 审计触发器 trg_audit_*：DF-030 的"凭据变更无审计"这一批先在 API 层显式调用
--     public.sp_audit_log 留痕（见 api/v1/connections.py::_audit_change），触发器建在
--     datafront 域属跨域动作，需按约定另行评审。
--
-- 约定：不修改任何已应用版本（校验和不可变），存量环境靠本文件补齐；语句全部幂等可重放。

USE `datafront`;
SET time_zone = '+08:00';

-- ==== 1a. 合并 df_check_result 历史重复行（每组保留最大 id）====
DELETE c FROM datafront.df_check_result c
JOIN (
    SELECT batch_id, check_type, MAX(id) AS keep_id
    FROM datafront.df_check_result
    GROUP BY batch_id, check_type
    HAVING COUNT(*) > 1
) d ON d.batch_id = c.batch_id AND d.check_type = c.check_type AND c.id <> d.keep_id;

-- ==== 1b. df_check_result UNIQUE(batch_id, check_type) ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = 'datafront' AND table_name = 'df_check_result'
        AND index_name = 'uk_check_batch_type') > 0,
    'SELECT 1',
    'ALTER TABLE `datafront`.`df_check_result` ADD UNIQUE KEY `uk_check_batch_type` (`batch_id`, `check_type`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ==== 2a. df_ddl_history.ddl_hash ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.columns
      WHERE table_schema = 'datafront' AND table_name = 'df_ddl_history'
        AND column_name = 'ddl_hash') > 0,
    'SELECT 1',
    'ALTER TABLE `datafront`.`df_ddl_history` ADD COLUMN `ddl_hash` CHAR(64) NULL COMMENT ''DDL 正文 SHA-256（十六进制），与 view_def_id 组成去重键''');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ==== 2b. 回填存量行的 ddl_hash（与 Python hashlib.sha256 同口径）====
UPDATE datafront.df_ddl_history
SET ddl_hash = SHA2(ddl_content, 256)
WHERE ddl_hash IS NULL OR ddl_hash = '';

-- ==== 2c. 合并同视图同内容的重复登记（每组保留最大 id）====
DELETE h FROM datafront.df_ddl_history h
JOIN (
    SELECT view_def_id, ddl_hash, MAX(id) AS keep_id
    FROM datafront.df_ddl_history
    WHERE ddl_hash IS NOT NULL
    GROUP BY view_def_id, ddl_hash
    HAVING COUNT(*) > 1
) d ON d.view_def_id = h.view_def_id AND d.ddl_hash = h.ddl_hash AND h.id <> d.keep_id;

-- ==== 2d. df_ddl_history UNIQUE(view_def_id, ddl_hash) ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = 'datafront' AND table_name = 'df_ddl_history'
        AND index_name = 'uk_ddl_view_hash') > 0,
    'SELECT 1',
    'ALTER TABLE `datafront`.`df_ddl_history` ADD UNIQUE KEY `uk_ddl_view_hash` (`view_def_id`, `ddl_hash`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ==== 3a. df_connection.is_deleted ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.columns
      WHERE table_schema = 'datafront' AND table_name = 'df_connection'
        AND column_name = 'is_deleted') > 0,
    'SELECT 1',
    'ALTER TABLE `datafront`.`df_connection` ADD COLUMN `is_deleted` SMALLINT NULL DEFAULT 0 COMMENT ''软删除：0正常 1删除''');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ==== 3b. df_connection.deleted_at ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.columns
      WHERE table_schema = 'datafront' AND table_name = 'df_connection'
        AND column_name = 'deleted_at') > 0,
    'SELECT 1',
    'ALTER TABLE `datafront`.`df_connection` ADD COLUMN `deleted_at` BIGINT NULL COMMENT ''删除时刻（Unix 毫秒）；未删为 NULL，供后续唯一键 (conn_name, deleted_at) 复用''');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ==== 3c. 存量行补齐 is_deleted=0（列带 DEFAULT 但历史行不保证非空）====
UPDATE datafront.df_connection SET is_deleted = 0 WHERE is_deleted IS NULL;

-- ==== 3d. 列表/取单条都带 WHERE is_deleted = 0，补一个过滤索引 ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = 'datafront' AND table_name = 'df_connection'
        AND index_name = 'ix_conn_alive') > 0,
    'SELECT 1',
    'ALTER TABLE `datafront`.`df_connection` ADD KEY `ix_conn_alive` (`is_deleted`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;
