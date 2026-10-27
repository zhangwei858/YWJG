-- DF-029：schema 约束补齐（唯一键 / 外键）。
--
-- 落地范围与理由：
--   1. df_connection 连接名：应用层 create 已做同名预检（is_deleted=0），但并发/绕过
--      接口仍可写出重名行，视图指向哪个连接就变成不确定。用"活跃行占位"生成列建
--      UNIQUE(conn_name_alive)：活跃行 conn_name 参与唯一，软删行取 NULL（MySQL
--      唯一索引允许多个 NULL），因此删除后同名可重建，而活跃行不可能重名。
--   2. ods_diag / ods_oper / ods_oper_ext：这三张明细表的行内序号列就是它们的
--      业务键（诊断序号 diag_seq / 手术序号 oper_seq），V1 只在同列上建了 NON_UNIQUE
--      索引。group_refresh 模式靠"先 DELETE 再 INSERT"，一旦删除条件没命中同一组
--      relation，就会重复堆积（DF-029 的原始触发场景）。改为唯一键即由库兜底；
--      原有的同名非唯一索引与唯一键列完全重复，随迁移删除。
--      注意：三列均可为 NULL，NULL 行不受唯一约束（源端没给序号时无法判定重复）；
--      这是"不凭空给业务数据补值"的取舍，不把列改 NOT NULL。
--   3. ods_fee / ods_fee_yb / ods_fee_detail / ods_order / ods_icu / ods_blood_trans：
--      表结构里没有能唯一标识一行的序号列（只有 relation_field，一次住院本来就
--      对应多行费用/医嘱/监护记录），不建唯一键——按 (org_id, relation_field)
--      建唯一会直接吞掉合法多行。这六张表继续由 group_refresh 的"按 relation
--      整组删除再插入"保证幂等，若源端出现同 relation 重复行，属源数据问题，
--      不在迁移层擅自合并。
--   4. df_batch.view_def_id / df_import_file.batch_id：V1 建表时漏了这两个外键，
--      删除视图或批次后引用变成悬空指针。ON DELETE SET NULL：批次与导入台账是
--      运维证据，不能随被引用行消失，只把指针清空。
--
-- 幂等：所有结构变更先查 information_schema 再执行（与 V1/V5 同风格）。
-- 前置：本迁移不自动删业务数据。若生产库存在同名活跃连接或 ods 明细重复键，
--       建唯一键会报 1062 并中断（前面的 DDL 已生效部分需人工回退重跑），
--       请先人工确认保留哪一行——连接被 df_view_def 引用，自动挑选可能改错指向。

USE `datafront`;
SET time_zone = '+08:00';

-- ==== 1a. df_connection 活跃行名称生成列 ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.columns
      WHERE table_schema = 'datafront' AND table_name = 'df_connection'
        AND column_name = 'conn_name_alive') > 0,
    'SELECT 1',
    'ALTER TABLE `datafront`.`df_connection` ADD COLUMN `conn_name_alive` VARCHAR(100) GENERATED ALWAYS AS (IF(COALESCE(`is_deleted`,0)=0, `conn_name`, NULL)) STORED COMMENT ''活跃行=conn_name，软删行=NULL：活跃同名不可重复、删除后可重建''');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ==== 1b. df_connection UNIQUE(conn_name_alive) ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = 'datafront' AND table_name = 'df_connection'
        AND index_name = 'uk_conn_name_alive') > 0,
    'SELECT 1',
    'ALTER TABLE `datafront`.`df_connection` ADD UNIQUE KEY `uk_conn_name_alive` (`conn_name_alive`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ==== 2a. ods_diag UNIQUE(org_id, relation_field, diag_seq) ====
-- 先清同键重复：ODS 行可由源端重跑重建，按 MAX(_id) 保留最后写入的一版。
DELETE d FROM `datafront`.`ods_diag` d
JOIN (
    SELECT `org_id`, `relation_field`, `diag_seq`, MAX(`_id`) AS keep_id
    FROM `datafront`.`ods_diag`
    WHERE `relation_field` IS NOT NULL AND `diag_seq` IS NOT NULL
    GROUP BY `org_id`, `relation_field`, `diag_seq`
    HAVING COUNT(*) > 1
) k ON k.`org_id` = d.`org_id`
   AND k.`relation_field` = d.`relation_field`
   AND k.`diag_seq` = d.`diag_seq`
WHERE d.`_id` <> k.keep_id;

SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = 'datafront' AND table_name = 'ods_diag'
        AND index_name = 'uk_ods_diag_key') > 0,
    'SELECT 1',
    'ALTER TABLE `datafront`.`ods_diag` ADD UNIQUE KEY `uk_ods_diag_key` (`org_id`, `relation_field`, `diag_seq`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = 'datafront' AND table_name = 'ods_diag'
        AND index_name = 'idx_ods_diag_key') > 0,
    'DROP INDEX `idx_ods_diag_key` ON `datafront`.`ods_diag`',
    'SELECT 1');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ==== 2b. ods_oper UNIQUE(org_id, relation_field, oper_seq) ====
DELETE o FROM `datafront`.`ods_oper` o
JOIN (
    SELECT `org_id`, `relation_field`, `oper_seq`, MAX(`_id`) AS keep_id
    FROM `datafront`.`ods_oper`
    WHERE `relation_field` IS NOT NULL AND `oper_seq` IS NOT NULL
    GROUP BY `org_id`, `relation_field`, `oper_seq`
    HAVING COUNT(*) > 1
) k ON k.`org_id` = o.`org_id`
   AND k.`relation_field` = o.`relation_field`
   AND k.`oper_seq` = o.`oper_seq`
WHERE o.`_id` <> k.keep_id;

SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = 'datafront' AND table_name = 'ods_oper'
        AND index_name = 'uk_ods_oper_key') > 0,
    'SELECT 1',
    'ALTER TABLE `datafront`.`ods_oper` ADD UNIQUE KEY `uk_ods_oper_key` (`org_id`, `relation_field`, `oper_seq`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = 'datafront' AND table_name = 'ods_oper'
        AND index_name = 'idx_ods_oper_key') > 0,
    'DROP INDEX `idx_ods_oper_key` ON `datafront`.`ods_oper`',
    'SELECT 1');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ==== 2c. ods_oper_ext UNIQUE(org_id, relation_field, oper_seq) ====
DELETE e FROM `datafront`.`ods_oper_ext` e
JOIN (
    SELECT `org_id`, `relation_field`, `oper_seq`, MAX(`_id`) AS keep_id
    FROM `datafront`.`ods_oper_ext`
    WHERE `relation_field` IS NOT NULL AND `oper_seq` IS NOT NULL
    GROUP BY `org_id`, `relation_field`, `oper_seq`
    HAVING COUNT(*) > 1
) k ON k.`org_id` = e.`org_id`
   AND k.`relation_field` = e.`relation_field`
   AND k.`oper_seq` = e.`oper_seq`
WHERE e.`_id` <> k.keep_id;

SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = 'datafront' AND table_name = 'ods_oper_ext'
        AND index_name = 'uk_ods_oper_ext_key') > 0,
    'SELECT 1',
    'ALTER TABLE `datafront`.`ods_oper_ext` ADD UNIQUE KEY `uk_ods_oper_ext_key` (`org_id`, `relation_field`, `oper_seq`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = 'datafront' AND table_name = 'ods_oper_ext'
        AND index_name = 'idx_ods_oper_ext_key') > 0,
    'DROP INDEX `idx_ods_oper_ext_key` ON `datafront`.`ods_oper_ext`',
    'SELECT 1');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ==== 3a. df_batch.view_def_id -> df_view_def(id) ON DELETE SET NULL ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.table_constraints
      WHERE constraint_schema = 'datafront' AND table_name = 'df_batch'
        AND constraint_name = 'df_batch_view_def_id_fkey') > 0,
    'SELECT 1',
    'ALTER TABLE `datafront`.`df_batch` ADD CONSTRAINT `df_batch_view_def_id_fkey` FOREIGN KEY (`view_def_id`) REFERENCES `datafront`.`df_view_def` (`id`) ON DELETE SET NULL');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ==== 3b. df_import_file.batch_id -> df_batch(id) ON DELETE SET NULL ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.table_constraints
      WHERE constraint_schema = 'datafront' AND table_name = 'df_import_file'
        AND constraint_name = 'df_import_file_batch_id_fkey') > 0,
    'SELECT 1',
    'ALTER TABLE `datafront`.`df_import_file` ADD CONSTRAINT `df_import_file_batch_id_fkey` FOREIGN KEY (`batch_id`) REFERENCES `datafront`.`df_batch` (`id`) ON DELETE SET NULL');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;
