-- ADMIN-018：核心制度执行记录判重 TOCTOU。
--
-- 改前：core_system_service.create_execution 在事务外 SELECT 判重、事务内 INSERT，
-- 两个并发请求都能通过判重，写出同制度/同科室/同日期两条记录；表上只有主键，
-- 库层没有兜底。
--
-- 本迁移加唯一键，把"同制度+同科室+同日只允许一条活跃记录"变成库约束：
--   uk_core_exec_slot (system_config_id, exec_dept_id, exec_date, exec_slot_alive)
-- exec_slot_alive 为生成列：活跃行=1，软删行=NULL。MySQL 唯一索引允许多个 NULL，
-- 所以软删的历史记录可以堆任意多条，而活跃行不可能重复——这也让"软删后重建同一条"
-- 保持可用（与核心制度配置表 system_code 唯一键的口径一致）。
--
-- 存量重复的处理：**本迁移不自动删数据**。核心制度执行记录是业务台账，
-- 保留哪一条需要业务确认（这正是复核阶段把它登记为"清洗规则需产品定"的原因）。
-- 存在重复组时迁移以 45000 明确失败并列出组数，运维/产品清洗后可原样重跑。
-- 本机基线 t_admin_core_exec = 0 行，不存在重复组，迁移直接通过。

USE `admin`;
SET time_zone = '+08:00';

-- ==== 1. 存量重复组预检（有重复即中止，不删数据）====
DROP PROCEDURE IF EXISTS tmp_check_core_exec_dups;
DELIMITER $$
CREATE PROCEDURE tmp_check_core_exec_dups()
BEGIN
    DECLARE dup_groups INT DEFAULT 0;
    SELECT COUNT(*) INTO dup_groups FROM (
        SELECT 1
        FROM `t_admin_core_exec`
        WHERE COALESCE(`is_deleted`, 0) = 0
        GROUP BY `system_config_id`, `exec_dept_id`, `exec_date`
        HAVING COUNT(*) > 1
    ) d;
    IF dup_groups > 0 THEN
        SET @ywjg_msg = CONCAT(
            't_admin_core_exec 存在 ', dup_groups,
            ' 组同制度/同科室/同日期的活跃重复记录；请先人工清洗后再应用 V7（迁移不自动删业务台账）');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = @ywjg_msg;
    END IF;
END$$
DELIMITER ;
CALL tmp_check_core_exec_dups();
DROP PROCEDURE tmp_check_core_exec_dups;

-- ==== 2a. 活跃行生成列 ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.columns
      WHERE table_schema = 'admin' AND table_name = 't_admin_core_exec'
        AND column_name = 'exec_slot_alive') > 0,
    'SELECT 1',
    'ALTER TABLE `admin`.`t_admin_core_exec` ADD COLUMN `exec_slot_alive` TINYINT GENERATED ALWAYS AS (IF(COALESCE(`is_deleted`,0)=0, 1, NULL)) STORED COMMENT ''活跃行=1，软删行=NULL：配合唯一键允许多条历史软删行''');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ==== 2b. UNIQUE(system_config_id, exec_dept_id, exec_date, exec_slot_alive) ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = 'admin' AND table_name = 't_admin_core_exec'
        AND index_name = 'uk_core_exec_slot') > 0,
    'SELECT 1',
    'ALTER TABLE `admin`.`t_admin_core_exec` ADD UNIQUE KEY `uk_core_exec_slot` (`system_config_id`, `exec_dept_id`, `exec_date`, `exec_slot_alive`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;
