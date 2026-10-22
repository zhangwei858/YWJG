-- quota 指标域修复配套 DDL 尾迁移（B5 批，2026-10-22）
-- 目的（三处都是"代码已经按此语义读写、库里却没有对应结构"的错配）：
--   1. t_quota_metric.direction（QUOTA-014）：MetricCreate 一直是必填 direction、前端"导向"下拉可
--      三选一，但 PG 归档与 MySQL 基线都没有这一列 → 用户选的导向被静默丢弃，看板只能用
--      _get_direction() 从 metric_code 猜。猜不出来时"适中"分支永不可达（_eval_status 的第三条
--      判定路径是死代码）。补列后导向可落库，读侧对存量 NULL 仍保留编码推断兜底。
--   2. t_quota_metric_data.report_dept_id（QUOTA-006/007）：改 NOT NULL DEFAULT 0，0=全院，与
--      t_quota_qc_data.dept_id 既有哨兵口径一致。NULL 在唯一键里不参与去重，留着 NULL 就留着实
--      全院重复录入的洞。
--   3. t_quota_metric_data 唯一键 (metric_id, report_dept_id, report_period)（QUOTA-007）：同键重复
--      插入的唯一硬约束；有了它写路径才敢用 ON DUPLICATE KEY UPDATE 做幂等录入（同 quality_service）。
--
-- 约定：不修改任何已应用版本（校验和不可变），存量环境靠本文件补齐；语句全部幂等可重放。

USE `quota`;
SET time_zone = '+08:00';

-- ==== 1. t_quota_metric.direction ====
SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.columns
      WHERE table_schema = 'quota' AND table_name = 't_quota_metric' AND column_name = 'direction') > 0,
    'SELECT 1',
    'ALTER TABLE `quota`.`t_quota_metric` ADD COLUMN `direction` VARCHAR(16) NULL COMMENT ''导向：越高越好/越低越好/适中；NULL=按编码推断'' AFTER `unit`');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ==== 2. t_quota_metric_data.report_dept_id → 0=全院 哨兵 ====
-- 先把存量 NULL（旧版"全院"写法）折算成 0，再收紧为 NOT NULL——顺序不能反，
-- 否则非空约束一旦生效，旧客户端传 null 直接撞 1048。
UPDATE `quota`.`t_quota_metric_data`
   SET `report_dept_id` = 0
 WHERE `report_dept_id` IS NULL;

SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.columns
      WHERE table_schema = 'quota' AND table_name = 't_quota_metric_data'
        AND column_name = 'report_dept_id' AND is_nullable = 'NO') > 0,
    'SELECT 1',
    'ALTER TABLE `quota`.`t_quota_metric_data` MODIFY COLUMN `report_dept_id` BIGINT NOT NULL DEFAULT 0 COMMENT ''report_deptID；0=全院（唯一键含此列，NULL 不参与去重故用哨兵值）''');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;

-- ==== 3. t_quota_metric_data 唯一键 ====
-- 建键前的同键重复必须先去重，否则 ALTER 直接 1062 失败。留每组最大 id（最后录入的那条），
-- 其余物理删除——它们本来就是同一 (指标, 科室, 周期) 的重复填报。
DELETE t
  FROM `quota`.`t_quota_metric_data` t
  JOIN (
    SELECT metric_id, report_dept_id, report_period, MAX(id) AS keep_id
      FROM `quota`.`t_quota_metric_data`
     GROUP BY metric_id, report_dept_id, report_period
    HAVING COUNT(*) > 1
  ) d
    ON d.metric_id = t.metric_id
   AND d.report_dept_id <=> t.report_dept_id
   AND d.report_period = t.report_period
   AND t.id <> d.keep_id;

SET @ywjg_ddl = IF(
    (SELECT COUNT(*) FROM information_schema.statistics
      WHERE table_schema = 'quota' AND table_name = 't_quota_metric_data'
        AND index_name = 'uk_metric_data_metric_dept_period') > 0,
    'SELECT 1',
    'CREATE UNIQUE INDEX `uk_metric_data_metric_dept_period` ON `quota`.`t_quota_metric_data` (`metric_id`, `report_dept_id`, `report_period`)');
PREPARE ywjg_s FROM @ywjg_ddl;
EXECUTE ywjg_s;
DEALLOCATE PREPARE ywjg_s;
